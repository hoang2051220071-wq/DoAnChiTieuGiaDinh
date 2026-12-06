import re
import subprocess
import unicodedata
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .doc_sms import lay_so_tien_chi, lay_mo_ta_chi, lay_ngay_chi
from .forms import KhoanChiForm, NganSachThangForm
from .models import KhoanChi, NganSachThang, ViGiaDinh
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction



def khong_dau(chuoi):
    chuoi = unicodedata.normalize("NFD", chuoi.casefold().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(
        c for c in chuoi if not unicodedata.combining(c)
    )).strip()


def khoang_ngay(ky, hom_nay):
    if ky.startswith("tuan"):
        dau = hom_nay - timedelta(days=hom_nay.weekday())
        if ky == "tuan truoc":
            dau -= timedelta(days=7)
        return dau, dau + timedelta(days=6)
    dau = hom_nay.replace(day=1)
    if ky == "thang truoc":
        cuoi = dau - timedelta(days=1)
        return cuoi.replace(day=1), cuoi
    return dau, dau.replace(day=monthrange(dau.year, dau.month)[1])


def tien_viet(so_tien):
    return f"{so_tien:,}".replace(",", ".") + " đồng"


def hoi_ve_vi(vi, cau_hoi, hom_nay, cac_ten):
    from calendar import monthrange
    from datetime import date, timedelta

    huong_dan = (
        "Bạn thử hỏi “Tuần trước đã ăn những gì?”, "
        "“Liệt kê ngày 26/11/2026 tiêu những gì” "
        "hoặc “Tháng 11/2026 chi đi lại bao nhiêu?”."
    )

    # Đọc ngày trước khi bỏ dấu câu, vì khong_dau() cũng xóa dấu "/".
    chuoi_goc = cau_hoi.strip().casefold()
    mau_ngay = (
        r"(?<![\d/])(?:ngày\s+|ngay\s+)?"
        r"(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})(?!\d)"
    )
    mau_thang = r"\b(?:tháng|thang)\s+(\d{1,2})\s*/\s*(\d{4})(?!\d)"
    mau_nam = r"\b(?:năm|nam)\s+(\d{4})(?!\d)"
    mau_ky = (
        r"\b(?:(?:ngay )?hom (?:nay|qua)|"
        r"(?:tuan|thang|nam) (?:nay|truoc))\b"
    )

    ngay = re.search(mau_ngay, chuoi_goc)
    thang = re.search(mau_thang, chuoi_goc)
    nam = re.search(mau_nam, chuoi_goc)

    try:
        if ngay:
            d, m, n = map(int, ngay.groups())
            dau = cuoi = date(n, m, d)
            y = khong_dau(chuoi_goc[:ngay.start()] + " " + chuoi_goc[ngay.end():])
        elif thang:
            m, n = map(int, thang.groups())
            dau = date(n, m, 1)
            cuoi = date(n, m, monthrange(n, m)[1])
            y = khong_dau(chuoi_goc[:thang.start()] + " " + chuoi_goc[thang.end():])
        elif nam:
            n = int(nam.group(1))
            dau, cuoi = date(n, 1, 1), date(n, 12, 31)
            y = khong_dau(chuoi_goc[:nam.start()] + " " + chuoi_goc[nam.end():])
        else:
            chuoi = khong_dau(chuoi_goc)
            cac_ky = re.findall(mau_ky, chuoi)
            if len(cac_ky) != 1:
                return huong_dan

            ky = cac_ky[0].removeprefix("ngay ")
            if ky == "hom nay":
                dau = cuoi = hom_nay
            elif ky == "hom qua":
                dau = cuoi = hom_nay - timedelta(days=1)
            elif ky in ("nam nay", "nam truoc"):
                n = hom_nay.year - (1 if ky == "nam truoc" else 0)
                dau, cuoi = date(n, 1, 1), date(n, 12, 31)
            else:
                dau, cuoi = khoang_ngay(ky, hom_nay)

            y = re.sub(mau_ky, " ", chuoi)
    except ValueError:
        return "Ngày hoặc tháng chưa hợp lệ. Bạn thử nhập theo dạng 26/11/2026 nhé."

    y = " ".join(y.split())
    khoang = (
        f"Ngày {dau:%d/%m/%Y}" if dau == cuoi
        else f"Từ {dau:%d/%m/%Y} đến {cuoi:%d/%m/%Y}"
    )
    giao_dich = vi.khoan_chi.filter(ngay_chi__range=(dau, cuoi))

    # Giữ chức năng hỏi danh mục chi nhiều nhất.
    if "nhieu nhat" in y:
        if not re.fullmatch(
            r"(?:(?:nha minh |minh )?(?:da )?(?:chi|tieu) nhieu nhat "
            r"(?:vao dau|vao (?:danh muc|nhom) nao)|"
            r"(?:danh muc|nhom) nao (?:chi|ton|tieu) nhieu nhat)",
            y,
        ):
            return huong_dan

        bang = list(
            giao_dich.values("danh_muc")
            .annotate(tong=Sum("so_tien"))
            .order_by("-tong", "danh_muc")
        )
        if not bang:
            return f"{khoang}, ví chưa ghi nhận khoản chi."

        cao_nhat = bang[0]["tong"]
        ten = [
            cac_ten.get(muc["danh_muc"], muc["danh_muc"])
            for muc in bang if muc["tong"] == cao_nhat
        ]
        return f"{khoang}, chi nhiều nhất cho {', '.join(ten)}: {tien_viet(cao_nhat)} mỗi danh mục."

    # Tên chính thức lấy từ model. Các bí danh giúp hiểu cách hỏi thường dùng.
    bi_danh = {
        "an_uong": ["ăn", "tiền ăn", "ăn uống"],
        "di_chuyen": ["đi lại", "di chuyển"],
        "nha_o": ["nhà ở", "tiền nhà"],
        "dien_nuoc": ["điện nước", "tiền điện nước"],
        "suc_khoe": ["sức khỏe", "y tế"],
        "giao_duc": ["giáo dục", "học tập"],
        "mua_sam": ["mua sắm"],
        "giai_tri": ["giải trí"],
        "qua_tang": ["quà tặng", "tặng quà"],
        "khac": ["khác"],
    }
    ten_sang_ma = {}
    for ma, ten in cac_ten.items():
        for cach_goi in [ten, *bi_danh.get(ma, [])]:
            ten_sang_ma[khong_dau(cach_goi)] = ma

    # Khớp cụm dài trước để “tiền ăn” được đọc trọn cụm.
    mau_ten = "|".join(
        re.escape(ten) for ten in sorted(ten_sang_ma, key=len, reverse=True)
    )
    ten_tim_duoc = re.findall(rf"\b(?:{mau_ten})\b", y) if mau_ten else []
    cac_ma = {ten_sang_ma[ten] for ten in ten_tim_duoc}
    if len(cac_ma) > 1:
        return "Bạn hỏi từng danh mục một để mình tra đúng số tiền nhé."

    nhan = "khoản chi"
    if cac_ma:
        ma = cac_ma.pop()
        giao_dich = giao_dich.filter(danh_muc=ma)
        nhan = f"khoản {cac_ten[ma].lower()}"

    hoi_tong = bool(re.search(r"\b(?:bao nhieu|tong chi|tong tien)\b", y))
    hoi_liet_ke = bool(re.search(
        r"\b(?:liet ke|(?:nhung |cac )?(?:gi|khoan nao|mon nao))\b", y
    ))

    if hoi_liet_ke:
        cac_khoan = list(
            giao_dich.order_by("ngay_chi", "id")
            .values_list("ngay_chi", "mo_ta", "so_tien")
        )
        if not cac_khoan:
            return f"{khoang}, ví chưa ghi nhận {nhan} nào."

        tong = sum(tien for _, _, tien in cac_khoan)
        chi_tiet = "; ".join(
            f"{ngay_chi:%d/%m}: {mo_ta} ({tien_viet(tien)})"
            for ngay_chi, mo_ta, tien in cac_khoan
        )
        return f"{khoang}, có {len(cac_khoan)} {nhan}, tổng {tien_viet(tong)}. {chi_tiet}."

    if hoi_tong:
        tong = giao_dich.aggregate(tong=Sum("so_tien", default=0))["tong"]
        return f"{khoang}, tổng {nhan}: {tien_viet(tong)}."

    return huong_dan


@login_required
def home(request):
    vi = ViGiaDinh.objects.filter(thanh_vien=request.user).order_by("pk").first()
    if vi is None:
        raise PermissionDenied("Tài khoản này chưa được thêm vào ví gia đình.")
    hom_nay = timezone.localdate()
    ngan_sach = NganSachThang.objects.filter(
        vi=vi, nam=hom_nay.year, thang=hom_nay.month
    ).first()
    form = KhoanChiForm()
    form_ngan_sach = NganSachThangForm(instance=ngan_sach)
    if request.method == "POST":
        if request.POST.get("loai_form") == "ngan_sach":
            form_ngan_sach = NganSachThangForm(request.POST)
            if form_ngan_sach.is_valid():
                NganSachThang.objects.update_or_create(
                    vi=vi, nam=hom_nay.year, thang=hom_nay.month,
                    defaults={"han_muc": form_ngan_sach.cleaned_data["han_muc"]},
                )
                return redirect("home")
        else:
            form = KhoanChiForm(request.POST)
            if form.is_valid():
                khoan = form.save(commit=False)
                khoan.vi = vi
                khoan.save()
                messages.success(request, f"Đã lưu khoản chi {tien_viet(khoan.so_tien)} ngày {khoan.ngay_chi:%d/%m/%Y}.")
                return redirect("home")
    giao_dich = vi.khoan_chi.order_by("-id")[:10]
    chi_trong_thang = vi.khoan_chi.filter(ngay_chi__year=hom_nay.year, ngay_chi__month=hom_nay.month)
    tong_thang = chi_trong_thang.aggregate(tong=Sum("so_tien", default=0))["tong"]
    thong_ke = list(chi_trong_thang.values("danh_muc").annotate(tong=Sum("so_tien")).order_by("-tong", "danh_muc"))
    ten_danh_muc = dict(KhoanChi._meta.get_field("danh_muc").choices)
    for muc in thong_ke:
        muc["ten"] = ten_danh_muc[muc["danh_muc"]]
    cau_hoi = request.GET.get("cau_hoi", "").strip()
    return render(request, "expenses/home.html", {
        "form": form, "giao_dich": giao_dich, "tong_thang": tong_thang,
        "thong_ke": thong_ke, "form_ngan_sach": form_ngan_sach,
        "ngan_sach": ngan_sach, "con_lai": ngan_sach.han_muc - tong_thang if ngan_sach else None,
        "cau_hoi": cau_hoi,
        "tra_loi": hoi_ve_vi(vi, cau_hoi, hom_nay, ten_danh_muc) if cau_hoi else "",
    })


@login_required
@require_POST
def doc_sms_chi(request):
    noi_dung = request.POST.get("noi_dung", "").strip()
    so_tien = lay_so_tien_chi(noi_dung)
    if so_tien is None:
        return JsonResponse({"loi": "Chưa tìm thấy khoản chi trong tin nhắn."}, status=400)
    return JsonResponse({"so_tien": so_tien, "mo_ta": lay_mo_ta_chi(noi_dung), "ngay_chi": lay_ngay_chi(noi_dung)})


@login_required
@require_POST
def doc_hoa_don(request):
    anh = request.FILES.get("anh")
    if not anh:
        return JsonResponse({"loi": "Bạn chọn ảnh hóa đơn trước nhé."}, status=400)
    if anh.size > 8 * 1024 * 1024:
        return JsonResponse({"loi": "Bạn chọn ảnh tối đa 8 MB nhé."}, status=400)
    tesseract = Path.home() / "Downloads" / "tesseract.exe"
    try:
        ket_qua = subprocess.run([str(tesseract), "stdin", "stdout", "-l", "vie"],
                                 input=anh.read(), capture_output=True, timeout=30)
    except FileNotFoundError:
        return JsonResponse({"loi": "Chưa tìm thấy tesseract.exe."}, status=500)
    except subprocess.TimeoutExpired:
        return JsonResponse({"loi": "Đọc ảnh quá lâu. Bạn thử cắt sát hóa đơn."}, status=408)
    if ket_qua.returncode != 0:
        return JsonResponse({"loi": "Tesseract chưa đọc được ảnh này."}, status=422)
    noi_dung = ket_qua.stdout.decode("utf-8", errors="replace").strip()
    van_ban = noi_dung.replace("\r\n", "\n")
    noi_dung_hien_thi = re.sub(
        r"^[ \t]*(?:[ýỳỹỷỵy|]+[ \t]*)+(?=(?:đơn vị bán hàng|địa chỉ|tên đơn vị)\b)",
        "",
        van_ban,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    tong = re.search(
        r"^\s*(?:tổng cộng tiền thanh toán|tổng tiền thanh toán|tổng cộng)"
        r"[ \t]*[:：]?[ \t]*(\d{1,3}(?:[.,]\d{3})+|\d+)"
        r"[ \t]*(?:VNĐ|VND|đồng|đ)?[ \t]*$",
        van_ban, flags=re.IGNORECASE | re.MULTILINE,
    )
    so_tien = int(tong[1].replace(".", "").replace(",", "")) if tong else None
    ngay_chi = None
    khop_ngay = re.search(
        r"\bngày\s+(\d{1,2})\s+tháng\s+([0O]\s*\]|\d{1,2})\s+năm\s+(\d{4})\b",
        noi_dung, flags=re.IGNORECASE,
    )
    if khop_ngay:
        ngay, thang, nam = khop_ngay.groups()
        if "]" in thang:
            thang = "01"
        try:
            ngay_chi = date(int(nam), int(thang), int(ngay)).isoformat()
        except ValueError:
            pass
    dong_hang = re.search(
        r"^\s*\d+[ \t]*[|][ \t]*(.+?)[ \t]+"
        r"(?:ã[ \t]+)?\d{1,3}(?:[.,]\d{3})+[ \t]*$",
        van_ban, flags=re.MULTILINE,
    )
    mo_ta = dong_hang[1].strip()[:200] if dong_hang else ""
    return JsonResponse({"noi_dung": noi_dung, "so_tien": so_tien, "ngay_chi": ngay_chi, "mo_ta": mo_ta})

def dang_ky(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = UserCreationForm(
        data=request.POST if request.method == "POST" else None
    )
    form.fields["username"].label = "Tên đăng nhập"
    form.fields["password1"].label = "Mật khẩu"
    form.fields["password2"].label = "Nhập lại mật khẩu"

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            nguoi_dung = form.save()
            vi = ViGiaDinh.objects.create(
                ten=f"Ví của {nguoi_dung.get_username()}"[:100]
            )
            vi.thanh_vien.add(nguoi_dung)

        login(request, nguoi_dung)
        return redirect("home")

    return render(request, "expenses/tai_khoan.html", {
        "form": form,              
        "la_dang_ky": True,
    })