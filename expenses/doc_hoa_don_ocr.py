
import io
import re
import shutil
import subprocess
import unicodedata
from datetime import date
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST


def crop(a):
    h, w = a.shape[:2]
    thumb = cv2.resize(a, (min(w, 720), max(1, round(h * min(w, 720) / w))))
    hsv = cv2.cvtColor(thumb, cv2.COLOR_RGB2HSV)
    mask = cv2.inRange(hsv, (0, 0, 130), (179, 38, 255))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours, key=cv2.contourArea, reverse=True):
        if cv2.contourArea(c) < 0.18 * mask.size:
            break
        x, y, bw, bh = cv2.boundingRect(c)
        if bw > 0.96 * mask.shape[1] or cv2.contourArea(c) < 0.83 * bw * bh:
            continue
        hull = cv2.convexHull(c)
        for eps in (0.015, 0.025, 0.04):
            poly = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
            if len(poly) != 4:
                continue
            pts = poly.reshape(4, 2).astype(np.float32) * w / thumb.shape[1]
            pts = pts[np.argsort(pts[:, 1])]
            tl, tr = sorted(pts[:2], key=lambda p: p[0])
            bl, br = sorted(pts[2:], key=lambda p: p[0])
            width = round(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
            height = round(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
            if min(width, height) < 60:
                continue
            m = cv2.getPerspectiveTransform(
                np.float32([tl, tr, br, bl]),
                np.float32(
                    [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]]
                ),
            )
            return cv2.warpPerspective(
                a, m, (width, height), borderMode=cv2.BORDER_REPLICATE
            )
    return a


def prep(im):
    g = ImageOps.exif_transpose(im).convert("L")
    g.thumbnail((2800, 3400))
    factor = min(4, 2400 / g.width, 4200 / g.height)
    g = g.resize(
        (round(g.width * factor), round(g.height * factor)), Image.Resampling.LANCZOS
    )
    bg = (
        g.resize((max(1, g.width // 24), max(1, g.height // 24)))
        .filter(ImageFilter.GaussianBlur(2))
        .resize(g.size, Image.Resampling.BILINEAR)
    )
    a = np.asarray(g, dtype=np.float32)
    norm = Image.fromarray(
        np.clip(245 * a / np.maximum(np.asarray(bg), 1), 0, 255).astype("uint8")
    )
    return ImageOps.autocontrast(norm, cutoff=(0.3, 0)).filter(
        ImageFilter.UnsharpMask(1, 100, 2)
    )


def fold(text):
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def money_candidates(text):
    """Chỉ lấy số cuối dòng mang nhãn tổng. Bỏ giá đơn vị, thuế và mã."""
    result = {}
    labels = (
        (
            0,
            r"tong cong tien thanh toan|tong tien thanh toan|tong thanh toan|tong tien|tong con lai",
        ),
        (1, r"tong\s*\(?tam tinh\)?|tong cong|cong tien hang"),
    )
    lines = [line.strip() for line in fold(text).splitlines() if line.strip()]
    for index, line in enumerate(lines):
        # OCR có thể tách số tiền xuống dòng ngay sau nhãn tổng.
        if index + 1 < len(lines) and re.fullmatch(r"[0-9][0-9., ]*(?:d|vnd|dong)?", lines[index + 1]):
            if any(re.search(r"\b(?:" + label + r")\s*[:|,]*$", line) for _, label in labels):
                line += " " + lines[index + 1]
        for rank, label in labels:
            match = re.search(
                r"\b(?:" + label + r")\s*[:|,]*\s*"
                r"([1-9]\d{0,2}(?:[.,]\d{3})+|[1-9]\d*|0)"
                r"\s*(?:vnd|d|dong)?\s*[:.|]*\s*$",
                line,
            )
            if match:
                number = int(re.sub(r"[.,]", "", match[1]))
                # Full amount due takes priority over a subtotal on the same bill.
                result.setdefault(rank, set()).add(number)
                break
    return result


def invoice_date(text):
    patterns = (
        r"\bngay\s*:?\s*(\d{1,2})\s+(?:thang|thg|thig)\s+(\d{1,2}|[0o][1l\]])\s*[, ]*\s*(?:nam\s+)?(\d{4})\b",
        r"(?:\bngay|thoi gian in)\s*:?\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b",
    )
    dates = set()
    for pattern in patterns:
        for day, month, year in re.findall(pattern, fold(text)):
            if not month.isdigit():
                month = "01"
            try:
                dates.add(date(int(year), int(month), int(day)).isoformat())
            except ValueError:
                continue
    return dates


def item_name(text):
    for line in text.splitlines():
        # Dừng ở cột đơn vị, số lượng hoặc đơn giá.
        row = re.match(
            r"^\s*1\s*[|¡/]*\s*(?:[x×]\s+)?([^\W\d_].+?)"
            r"(?:\s+[|¡l]?\s*(?:Tháng|Cái|Chiếc|Suất|Phần)\b|"
            r"\s+(?:[TtLl]?\d+\s+|[Ll]\s+)?\d{1,3}[.,]\d{3}\b)",
            line,
            re.I,
        )
        if row:
            return row[1].strip(" |/-")[:200]
    return ""


def clean_text(text):
    text = text.replace("⁄", "/")
    # Chỉ bỏ nhiễu trước nhãn; giữ nguyên tên riêng và số nhà.
    label = (
        r"(?:Đơn vị bán hàng|Tên đơn vị|Địa ch[ỉĩ]|Mã số thuế|Họ tên người mua hàng)"
    )
    text = re.sub(
        r"^[^\w\n]*(?:[ýỳỹÿỵèíặŸ]\s*[|:]*\s*)?(?=" + label + r")",
        "",
        text,
        flags=re.I | re.M,
    )
    text = re.sub(r"^Địa chĩ(?=\s*:)", "Địa chỉ", text, flags=re.I | re.M)
    return "\n".join(
        line.rstrip()
        for line in text.splitlines()
        if not line.strip() or re.search(r"\w", line)
    ).strip()


def extract(first, second, plain):
    reads = [money_candidates(t) for t in (plain, first, second)]
    finals = set().union(*(r.get(0, set()) for r in reads))
    subtotals = set().union(*(r.get(1, set()) for r in reads))
    amounts = finals or subtotals
    # Một lượt đọc nhận cả tạm tính và tổng cuối giống nhau,
    # đồng thời có lượt đọc độc lập cũng thấy số đó ở dòng tổng cuối.
    supported = set()
    for i, read in enumerate(reads):
        total = read.get(0, set())
        if len(total) == 1 and total == read.get(1) and any(
            total & other.get(0, set()) for j, other in enumerate(reads) if j != i
        ):
            supported.update(total)
    if len(supported) == 1:
        amounts = supported
    elif subtotals and finals and any("tong con lai" in fold(t) for t in (first, second, plain)):
        if len(subtotals | finals) > 1:
            amounts = subtotals | finals
    display = plain if supported else first
    dates = invoice_date(first) | invoice_date(second) | invoice_date(plain)
    note = []
    if len(amounts) > 1:
        note.append("Kết quả đọc tổng tiền chưa thống nhất. Hãy đối chiếu ảnh.")
    if len(dates) > 1:
        note.append("Có nhiều ngày khác nhau. Hãy chọn ngày trên hóa đơn.")
    return {
        "noi_dung": "\n\n".join(note + [clean_text(display or first or second)]),
        "so_tien": next(iter(amounts)) if len(amounts) == 1 else None,
        "ngay_chi": next(iter(dates)) if len(dates) == 1 else None,
        "mo_ta": item_name(first) or item_name(second),
    }


def decode_qr(image):
    gray = np.asarray(image.convert("L"))
    detector = cv2.QRCodeDetector()
    for zoom in (1, 2):
        scale = min(zoom, 2200 / max(gray.shape))
        frame = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        try:
            value, _, _ = detector.detectAndDecode(frame)
        except (cv2.error, UnicodeDecodeError):
            continue
        if value and len(value) <= 4096 and "\x00" not in value:
            return value
    return ""


def run_ocr(image, executable, mode):
    data = io.BytesIO()
    image.save(data, "PNG")
    proc = subprocess.run(
        [executable, "stdin", "stdout", "-l", "vie", "--psm", str(mode)],
        input=data.getvalue(),
        capture_output=True,
        timeout=30,
        check=True,
    )
    return proc.stdout.decode("utf-8", errors="replace").strip()


@login_required
@require_POST
def doc_hoa_don(request):
    upload = request.FILES.get("anh")
    if not upload or upload.size > 8 * 1024 * 1024:
        return JsonResponse({"loi": "Chọn tệp ảnh tối đa 8 MB."}, status=400)
    try:
        with Image.open(upload) as source:
            if source.width * source.height > 32_000_000:
                return JsonResponse(
                    {"loi": "Ảnh quá lớn. Hãy cắt sát tờ hóa đơn."}, status=400
                )
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((3200, 3600))
            paper = Image.fromarray(crop(np.asarray(image)))
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        ValueError,
        cv2.error,
    ):
        return JsonResponse(
            {"loi": "Không mở được ảnh. Hãy chọn JPG, PNG hoặc WebP rõ nét."},
            status=400,
        )

    qr = decode_qr(image)
    gray = paper.convert("L")
    scale = min(2, 4200 / max(gray.size))
    gray = gray.resize(
        (max(1, round(gray.width * scale)), max(1, round(gray.height * scale))),
        Image.Resampling.LANCZOS,
    )
    local_exe = Path.home() / "Downloads" / "tesseract.exe"
    executable = str(local_exe) if local_exe.is_file() else shutil.which("tesseract")
    def qr_only(message):
        return JsonResponse({"noi_dung": message, "qr": qr, "so_tien": None,
                             "ngay_chi": None, "mo_ta": ""})

    if not executable:
        if qr:
            return qr_only("Đã đọc QR. Chưa tìm thấy Tesseract để đọc chữ.")
        return JsonResponse({"loi": "Chưa tìm thấy Tesseract."}, status=500)
    try:
        plain = run_ocr(gray, executable, 6)
        first = run_ocr(gray, executable, 4)
        second = run_ocr(prep(paper), executable, 6)
    except subprocess.TimeoutExpired:
        if qr:
            return qr_only("Đã đọc QR. OCR quá thời gian, bạn kiểm tra và điền thông tin.")
        return JsonResponse(
            {"loi": "OCR quá thời gian. Hãy cắt sát trang rồi thử lại."}, status=408
        )
    except (OSError, subprocess.CalledProcessError):
        if qr:
            return qr_only("Đã đọc QR. OCR chưa đọc được phần chữ trên ảnh.")
        return JsonResponse(
            {
                "loi": "Không chạy được OCR. Kiểm tra tesseract.exe và gói tiếng Việt vie."
            },
            status=422,
        )
    if not (plain or first or second or qr):
        return JsonResponse(
            {"loi": "Ảnh chưa đọc được chữ. Hãy chụp gần hơn."}, status=422
        )
    result = extract(first, second, plain)
    result["qr"] = qr
    return JsonResponse(result)
