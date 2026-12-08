from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .doc_sms import lay_so_tien_chi, lay_mo_ta_chi, lay_ngay_chi
from .forms import KhoanChiForm, NganSachThangForm, KhoanThuForm
from .models import KhoanChi, NganSachThang, ViGiaDinh, KhoanThu
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django import forms
from .v4_ai import apply_feedback, chat_answer, add_chat_pair, log
from .models import PhienChat, TinNhanChat, NhatKyAI
from datetime import timedelta
from time import perf_counter
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.db import transaction
from django.views.decorators.cache import never_cache
from .wallets import current_wallet, new_wallet
from .assistant import answer, llm_enabled



def tien_viet(so_tien):
    return f"{so_tien:,}".replace(",", ".") + " đồng"

@login_required
@never_cache
@transaction.atomic
def home(request):
    vi = current_wallet(request)
    if vi is None:
        if request.method == "POST":
            raise PermissionDenied("Bạn không còn quyền truy cập ví này.")
        vi = new_wallet(request.user, f"Ví của {request.user.username}"[:100])
    if request.method == "POST":
        vi = ViGiaDinh.objects.select_for_update().get(pk=vi.pk)
        if not vi.thanh_vien.filter(pk=request.user.pk).exists():
            raise PermissionDenied()
    is_owner = vi.chu_vi_id == request.user.pk
    hom_nay = timezone.localdate()
    ngan_sach = NganSachThang.objects.filter(
        vi=vi, nam=hom_nay.year, thang=hom_nay.month
    ).first()
    form = KhoanChiForm(wallet=vi, initial={"ngay_chi": hom_nay})
    form_ngan_sach = NganSachThangForm(instance=ngan_sach)
    form_thu = KhoanThuForm(wallet=vi, prefix="thu", initial={"ngay_thu": hom_nay})
    if request.method == "POST" and request.POST.get("loai_form") != "tro_ly":
        if request.POST.get("wallet_id") and request.POST.get("wallet_id") != str(vi.pk):
            messages.error(request, "Ví đang sử dụng đã thay đổi. Hãy kiểm tra lại trước khi lưu.")
            return redirect("home")
        if request.POST.get("loai_form") == "ngan_sach":
            if not is_owner:
                raise PermissionDenied("Chỉ chủ ví được chỉnh ngân sách.")
            form_ngan_sach = NganSachThangForm(request.POST)
            if form_ngan_sach.is_valid():
                NganSachThang.objects.update_or_create(
                    vi=vi, nam=hom_nay.year, thang=hom_nay.month,
                    defaults={"han_muc": form_ngan_sach.cleaned_data["han_muc"]},
                )
                return redirect("home")
        elif request.POST.get("loai_form") == "thu":
            form_thu = KhoanThuForm(request.POST, wallet=vi, prefix="thu")
            if form_thu.is_valid():
                khoan = form_thu.save(commit=False)
                khoan.vi = vi
                khoan.nguoi_tao = request.user
                khoan.save()
                messages.success(request, f"Đã lưu khoản thu {tien_viet(khoan.so_tien)}.")
                return redirect("home")
        else:
            form = KhoanChiForm(request.POST, wallet=vi)
            if form.is_valid():
                khoan = form.save(commit=False)
                khoan.vi = vi
                khoan.nguoi_tao = request.user
                khoan.du_lieu_qr = request.POST.get("du_lieu_qr", "")[:4096]
                apply_feedback(request,vi,khoan)
                khoan.save()
                messages.success(request, f"Đã lưu khoản chi {tien_viet(khoan.so_tien)} ngày {khoan.ngay_chi:%d/%m/%Y}.")
                return redirect("home")
    giao_dich = []
    for qs, kind, date_field in [(vi.khoan_chi, "chi", "ngay_chi"), (vi.khoan_thu, "thu", "ngay_thu")]:
        kind_filter=request.GET.get("loai","")
        if kind_filter in ("thu","chi") and kind_filter!=kind: continue
        keyword=request.GET.get("q","").strip()[:100]
        if keyword: qs=qs.filter(mo_ta__icontains=keyword)
        for row in qs.select_related("nguoi_tao","danh_muc_rieng").order_by("-" + date_field, "-id")[:50]:
            giao_dich.append({"row": row, "loai": kind, "ngay": getattr(row, date_field)})
    giao_dich.sort(key=lambda item: (item["ngay"], item["row"].luu_luc.timestamp() if item["row"].luu_luc else float("-inf")), reverse=True)
    giao_dich = giao_dich[:50]
    chi_trong_thang = vi.khoan_chi.filter(ngay_chi__year=hom_nay.year, ngay_chi__month=hom_nay.month)
    tong_thang = chi_trong_thang.aggregate(tong=Sum("so_tien", default=0))["tong"]
    thu_trong_thang = vi.khoan_thu.filter(ngay_thu__year=hom_nay.year, ngay_thu__month=hom_nay.month)
    tong_thu = thu_trong_thang.aggregate(tong=Sum("so_tien", default=0))["tong"]
    members = list(vi.thanh_vien.order_by("username"))
    stats = {m.pk: {"ten": m.username, "thu": 0, "chi": 0, "status": "Thành viên"} for m in members}
    for qs, kind in [(chi_trong_thang, "chi"), (thu_trong_thang, "thu")]:
        for item in qs.values("nguoi_tao_id", "nguoi_tao__username").annotate(tong=Sum("so_tien")):
            uid = item["nguoi_tao_id"]
            entry = stats.setdefault(uid, {"ten": item["nguoi_tao__username"] or "Chưa xác định", "thu": 0, "chi": 0, "status": "Đã rời ví" if uid else "Dữ liệu cũ"})
            entry[kind] = item["tong"]
    for uid, entry in stats.items():
        if uid == vi.chu_vi_id and uid is not None:
            entry["status"] = "Chủ ví"
        entry["chenh_lech"] = entry["thu"] - entry["chi"]
    thong_ke = list(chi_trong_thang.values("danh_muc","danh_muc_rieng__ten").annotate(tong=Sum("so_tien")).order_by("-tong", "danh_muc"))
    ten_danh_muc = dict(KhoanChi._meta.get_field("danh_muc").choices)
    for muc in thong_ke:
        muc["ten"] = muc["danh_muc_rieng__ten"] or ten_danh_muc.get(muc["danh_muc"],"Khác")
    questions = request.POST if request.method == "POST" and request.POST.get("loai_form") == "tro_ly" else request.GET
    cau_hoi = questions.get("cau_hoi", "").strip()[:200]
    percent = (100 * tong_thang // ngan_sach.han_muc) if ngan_sach and ngan_sach.han_muc else 0
    savings = "Đặt ngân sách để theo dõi hạn mức chi." if not ngan_sach else (
        "Đã đạt hoặc vượt hạn mức. Hãy rà soát các khoản không thiết yếu." if percent >= 100 else
        "Đã sử dụng ít nhất 80% ngân sách. Cân nhắc hoãn các khoản chưa cần thiết." if percent >= 80 else
        "Bạn vẫn trong hạn mức. Duy trì ghi chép và dành khoản còn lại cho nhu cầu thiết yếu.")
    if thong_ke:
        savings += f" Danh mục chi nhiều nhất: {thong_ke[0]['ten']} ({tien_viet(thong_ke[0]['tong'])})."
    tra_loi, mode = "", ""
    if cau_hoi:
        if request.method == "POST":
            if questions.get("wallet_id") and questions["wallet_id"]!=str(vi.pk): raise PermissionDenied
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if NhatKyAI.objects.filter(user=request.user,loai="chat",tao_luc__gte=timezone.now()-timedelta(hours=24)).count()>=50:
            return HttpResponse("Đã hết 50 câu hỏi trong 24 giờ.",status=429)
        began=perf_counter()
        tra_loi,mode=chat_answer(vi,cau_hoi,allow_llm=request.method=="POST" and questions.get("llm")=="1")
        if request.method=="POST":
            phien=PhienChat.objects.create(vi=vi,user=request.user,tieu_de=cau_hoi[:100])
            add_chat_pair(phien,cau_hoi,tra_loi,mode)
        log(vi,request.user,"chat",began,"ok")
    invite = request.session.pop("invite", "")
    if request.session.pop("invite_wallet", None) != vi.pk or not is_owner:
        invite = ""
    return render(request, "expenses/home.html", {
        "form": form, "giao_dich": giao_dich, "tong_thang": tong_thang,
        "thong_ke": thong_ke, "form_ngan_sach": form_ngan_sach,
        "ngan_sach": ngan_sach, "con_lai": ngan_sach.han_muc - tong_thang if ngan_sach else None,
        "cau_hoi": cau_hoi,
        "tra_loi": tra_loi, "mode": mode, "llm_enabled": llm_enabled(),
        "vi": vi, "wallets": ViGiaDinh.objects.filter(thanh_vien=request.user).order_by("pk"),
        "members": members, "is_owner": is_owner, "member_stats": list(stats.values()),
        "form_thu": form_thu, "tong_thu": tong_thu, "chenh_lech": tong_thu-tong_thang,
        "invite": invite, "percent": percent, "bar_percent": min(100, percent), "savings": savings,
    })


@login_required
@require_POST
def doc_sms_chi(request):
    noi_dung = request.POST.get("noi_dung", "").strip()
    if len(noi_dung) > 5000:
        return JsonResponse({"loi": "Tin nhắn quá dài."}, status=400)
    so_tien = lay_so_tien_chi(noi_dung)
    if so_tien is None:
        return JsonResponse({"loi": "Chưa tìm thấy khoản chi trong tin nhắn."}, status=400)
    return JsonResponse({"so_tien": so_tien, "mo_ta": lay_mo_ta_chi(noi_dung), "ngay_chi": lay_ngay_chi(noi_dung)})


class RegistrationForm(UserCreationForm):
    email=forms.EmailField(label="Email khôi phục mật khẩu", required=False)
    def clean_email(self):
        email=self.cleaned_data.get("email","").strip().lower()
        if email and get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email này đã được sử dụng.")
        return email
    def save(self,commit=True):
        user=super().save(commit=False);user.email=self.cleaned_data.get("email","")
        if commit: user.save()
        return user

def dang_ky(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = RegistrationForm(
        data=request.POST if request.method == "POST" else None
    )
    form.fields["username"].label = "Tên đăng nhập"
    form.fields["password1"].label = "Mật khẩu"
    form.fields["password2"].label = "Nhập lại mật khẩu"

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            nguoi_dung = form.save()
            vi = ViGiaDinh.objects.create(
                ten=f"Ví của {nguoi_dung.get_username()}"[:100], chu_vi=nguoi_dung
            )
            vi.thanh_vien.add(nguoi_dung)

        login(request, nguoi_dung)
        return redirect("home")

    return render(request, "expenses/tai_khoan.html", {
        "form": form,              
        "la_dang_ky": True,
    })