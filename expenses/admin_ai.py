"""Đọc kết quả kiểm thử có sẵn, không truy cập dữ liệu giao dịch của người dùng."""
import csv
import re
import unicodedata
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.template.response import TemplateResponse


DANH_MUC = {
    "an_uong": "Ăn uống", "di_chuyen": "Di chuyển", "nha_o": "Nhà ở",
    "dien_nuoc": "Điện nước", "suc_khoe": "Sức khỏe", "giao_duc": "Giáo dục",
    "mua_sam": "Mua sắm", "giai_tri": "Giải trí", "qua_tang": "Quà tặng",
    "khac": "Khác",
}
BO_TEST = (
    ("phan_loai", "AI phân loại", "phan_loai_chi_tieu/ket_qua_500.csv", 90, 500),
    ("ocr", "OCR hóa đơn", "kiem_thu/ocr_20.csv", 85, None),
    ("sms", "Phân tích SMS", "kiem_thu/sms_50.csv", 85, None),
    ("chatbot", "Chatbot chi tiêu", "kiem_thu/chatbot_50.csv", 85, 50),
)


def chuan_hoa(value):
    value = unicodedata.normalize("NFD", str(value).casefold().replace("đ", "d"))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def khoa(value):
    return chuan_hoa(value).replace(" ", "_")


def doc_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError("Tệp CSV chưa có tên cột.")
        headers = [khoa(col) for col in reader.fieldnames]
        if len(set(headers)) != len(headers):
            raise ValueError("Tên cột CSV bị trùng.")
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Có dòng CSV không đúng số cột.")
            rows.append({khoa(key): value.strip() for key, value in row.items()})
        if not rows:
            raise ValueError("Tệp CSV chưa có mẫu kiểm thử.")
        return headers, rows


def cot(headers, options):
    return next((name for name in options if name in headers), None)


def trang_thai(value):
    value = khoa(value)
    if value in {"1", "true", "yes", "dung", "dat", "pass", "passed", "ok", "correct"}:
        return True
    if value in {"0", "false", "no", "sai", "khong_dat", "fail", "failed", "incorrect"}:
        return False
    raise ValueError("Cột kết quả có giá trị chưa xác định (cần 1/0, Đúng/Sai hoặc Pass/Fail).")


def tien(value):
    """Chỉ chấp nhận số tiền nguyên VND, không đoán số thập phân."""
    value = value.strip().casefold().replace("₫", "").replace("đ", "").replace("vnd", "").strip()
    if re.fullmatch(r"[+\-]?\d+", value):
        return int(value)
    if re.fullmatch(r"[+\-]?\d{1,3}(?:[., ]\d{3})+", value):
        return int(re.sub(r"[., ]", "", value))
    return None


def danh_gia_phan_loai(headers, rows, base_dir):
    if not {"mo_ta", "nhan_dung", "du_doan"}.issubset(headers):
        raise ValueError("Cần các cột mo_ta, nhan_dung, du_doan.")
    nhan = Counter()
    dung = Counter()
    mo_ta = set()
    for row in rows:
        key = chuan_hoa(row["mo_ta"])
        if not key or key in mo_ta:
            raise ValueError("Có mô tả trống hoặc lặp trong bộ kết quả.")
        mo_ta.add(key)
        expected = khoa(row["nhan_dung"])
        predicted = khoa(row["du_doan"])
        if expected not in DANH_MUC:
            raise ValueError("Có nhãn chuẩn ngoài 10 danh mục.")
        nhan[expected] += 1
        if expected == predicted:
            dung[expected] += 1
    details = [
        {"name": label, "total": nhan[key], "correct": dung[key],
         "accuracy": round(100 * dung[key] / nhan[key], 1) if nhan[key] else None}
        for key, label in DANH_MUC.items()
    ]
    notes = [f"{len(nhan)}/10 danh mục có mẫu."]
    du_dieu_kien = len(nhan) == 10 and len(rows) >= 500
    # Đối chiếu với dữ liệu huấn luyện và tập test gốc nếu có.
    root = Path(base_dir) / "phan_loai_chi_tieu"
    try:
        _, train = doc_csv(root / "huan_luyen.csv")
        _, test = doc_csv(root / "giao_dich_kiem_thu_500.csv")
        train_keys = {chuan_hoa(r["mo_ta"]) for r in train}
        test_pairs = Counter((chuan_hoa(r["mo_ta"]), khoa(r["danh_muc"])) for r in test)
        result_pairs = Counter((chuan_hoa(r["mo_ta"]), khoa(r["nhan_dung"])) for r in rows)
        independent = not (train_keys & mo_ta) and test_pairs == result_pairs
        notes.append(f"{len(train)} mẫu huấn luyện. " + (
            "Tập kết quả khớp bộ test và không trùng mô tả huấn luyện."
            if independent else "Cảnh báo: tập kết quả không khớp bộ test hoặc trùng dữ liệu huấn luyện."
        ))
        du_dieu_kien = du_dieu_kien and independent
    except (OSError, ValueError, KeyError, csv.Error):
        notes.append("Chưa xác minh được tính độc lập của tập huấn luyện và kiểm thử.")
        du_dieu_kien = False
    return len(rows), sum(dung.values()), details, " ".join(notes), du_dieu_kien


def danh_gia_khac(kind, headers, rows):
    flag = cot(headers, ("dung_so_tien", "amount_correct", "amount_ok", "dung_tien")) if kind in {"ocr", "sms"} else None
    expected = cot(headers, ("so_tien_mong_doi", "so_tien_thuc", "so_tien_chuan", "so_tien_ky_vong",
                             "expected_amount", "amount_expected", "expected_vnd", "expected_so_tien", "so_tien_dung", "nhan_dung",
                             "expected", "mong_doi", "ky_vong"))
    actual = cot(headers, ("so_tien_doc", "so_tien_doc_duoc", "so_tien_nhan_dien", "so_tien_du_doan",
                           "actual_amount", "predicted_amount", "detected_amount", "actual_vnd", "actual_so_tien", "so_tien_thuc_te",
                           "actual", "du_doan", "ket_qua", "thuc_te"))
    generic_flag = cot(headers, ("dung", "correct", "pass", "passed", "ok", "dat", "is_correct", "ket_qua_dung", "success", "match", "dat_yeu_cau"))
    # Nếu có giá trị tiền chuẩn, chỉ tính các mẫu có số tiền dương về độ đúng số tiền.
    if kind in {"ocr", "sms"} and expected and actual:
        amounts = [(tien(row[expected]), tien(row[actual])) for row in rows]
        amount_samples = [(a, b) for a, b in amounts if a is not None and a != 0]
        if amount_samples:
            note = (f"Độ đúng số tiền trên {len(amount_samples)} mẫu có số tiền chuẩn khác 0. "
                    f"{len(rows) - len(amount_samples)} mẫu còn lại không tính vào chỉ số này.")
            valid_scope = kind == "sms" or len(amount_samples) == len(rows)
            return len(amount_samples), sum(a == b for a, b in amount_samples), [], note, valid_scope
    if flag:
        return len(rows), sum(trang_thai(row[flag]) for row in rows), [], (
            "Tỷ lệ theo cột đánh giá số tiền. Chưa tách riêng SMS không phải khoản chi nếu có."
        ), kind == "ocr"
    if generic_flag:
        note = ("Tỷ lệ ca kiểm thử đúng theo báo cáo gốc. "
                "Chưa xác minh riêng độ chính xác số tiền." if kind != "chatbot" else
                "Tỷ lệ ca kiểm thử đúng theo báo cáo gốc; không mặc định đây là kết quả LLM trực tuyến.")
        return len(rows), sum(trang_thai(row[generic_flag]) for row in rows), [], note, kind == "chatbot"
    raise ValueError("Không nhận diện được cột kết quả đúng/sai hoặc số tiền chuẩn và thực tế.")


def bao_cao(base_dir, spec):
    kind, title, relative, threshold, minimum = spec
    report = {"kind": kind, "title": title, "file": relative, "threshold": threshold,
              "minimum": minimum, "available": False, "status": "Chưa có dữ liệu", "style": "pending"}
    path = Path(base_dir) / relative
    try:
        headers, rows = doc_csv(path)
        if kind == "phan_loai":
            total, correct, details, note, scope_ok = danh_gia_phan_loai(headers, rows, base_dir)
        else:
            total, correct, details, note, scope_ok = danh_gia_khac(kind, headers, rows)
        accuracy = 100 * correct / total
        du_dieu_kien = scope_ok and (minimum is None or total >= minimum)
        if not du_dieu_kien:
            status, style = "Cần xác minh thêm", "pending"
        elif accuracy >= threshold:
            status, style = "Đạt ngưỡng bộ test", "pass"
        else:
            status, style = "Chưa đạt ngưỡng", "fail"
        report.update(available=True, total=total, correct=correct, wrong=total-correct,
                      accuracy=round(accuracy, 2), details=details, note=note,
                      status=status, style=style, headers=", ".join(headers),
                      file_mtime=path.stat().st_mtime)
    except FileNotFoundError:
        report["note"] = "Không tìm thấy tệp kết quả tại đường dẫn trên."
    except (OSError, UnicodeError, ValueError, KeyError, csv.Error) as exc:
        report.update(status="Chưa đọc được báo cáo", note=str(exc))
        if "headers" in locals():
            report["headers"] = ", ".join(headers)
    return report


def trang_danh_gia_ai(request, admin_site):
    if not admin_site.has_permission(request):
        raise PermissionDenied
    reports = [bao_cao(settings.BASE_DIR, spec) for spec in BO_TEST]
    context = {
        **admin_site.each_context(request),
        "title": "Đánh giá AI",
        "reports": reports,
        "classification": reports[0],
        "available_count": sum(r["available"] for r in reports),
        "passed_count": sum(r["style"] == "pass" for r in reports),
    }
    request.current_app = admin_site.name
    return TemplateResponse(request, "admin/sonha_ai.html", context)
