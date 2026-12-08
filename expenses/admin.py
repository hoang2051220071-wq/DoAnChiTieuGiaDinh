from datetime import date

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.urls import path, reverse
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from .admin_ai import trang_danh_gia_ai
from .models import KhoanChi, KhoanThu, NganSachThang, ViGiaDinh

User = get_user_model()


def quan_tri_vien(request):
    return request.user.is_active and request.user.is_staff and request.user.is_superuser


def thang_lui(ngay, so_thang):
    chi_so = ngay.year * 12 + ngay.month - 1 - so_thang
    nam, thang = divmod(chi_so, 12)
    return date(nam, thang + 1, 1)


def tong_theo_thang(model, truong_ngay, bat_dau, ket_thuc):
    rows = (
        model.objects.filter(**{
            f"{truong_ngay}__gte": bat_dau,
            f"{truong_ngay}__lt": ket_thuc,
        })
        .annotate(thang=TruncMonth(truong_ngay))
        .values("thang")
        .annotate(tong=Sum("so_tien"))
        .order_by("thang")
    )
    return {(row["thang"].year, row["thang"].month): row["tong"] for row in rows}


def so_tien_vnd(value):
    return f"{value:,}".replace(",", ".") + " ₫"


class SoNhaAdminSite(admin.AdminSite):
    site_header = "Sổ Nhà — Quản trị hệ thống"
    site_title = "Quản trị Sổ Nhà"
    index_title = "Tổng quan hệ thống"
    index_template = "admin/sonha_index.html"

    def has_permission(self, request):
        return quan_tri_vien(request)

    def get_urls(self):
        custom_urls = [
            path("danh-gia-ai/", self.admin_view(self.danh_gia_ai), name="danh_gia_ai"),
            path("hieu-nang-v4/",self.admin_view(self.hieu_nang),name="hieu_nang_v4"),
        ]
        return custom_urls + super().get_urls()

    def danh_gia_ai(self, request):
        return trang_danh_gia_ai(request, self)

    def hieu_nang(self,request):
        import json
        from math import ceil
        from statistics import median
        from django.conf import settings
        from django.template.response import TemplateResponse
        rows=[]
        for kind in ("classify","chat"):
            queryset=NhatKyAI.objects.filter(loai=kind).order_by("-pk")[:1000]
            logs=list(queryset)
            values=sorted(x.thoi_gian_ms for x in logs)
            rows.append({"kind":kind,"n":len(values),"p50":median(values) if values else None,"p95":values[ceil(.95*len(values))-1] if values else None,"errors":sum(x.trang_thai=="error" for x in logs)})
        path=settings.BASE_DIR/"kiem_thu/ket_qua_phan_loai_v4.json"
        metrics=json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
        return TemplateResponse(request,"admin/v4_metrics.html",{**self.each_context(request),"title":"Hiệu năng và đánh giá V4","rows":rows,"metrics":metrics})

    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        ten_ung_dung = {"auth": "Tài khoản và phân quyền", "expenses": "Quản lý thu chi"}
        ten_model = {
            "User": "Người dùng", "Group": "Nhóm quyền",
            "ViGiaDinh": "Ví gia đình", "KhoanThu": "Khoản thu",
            "KhoanChi": "Khoản chi", "NganSachThang": "Ngân sách",
        }
        thu_tu = {name: index for index, name in enumerate(ten_model)}
        for app in app_list:
            app["name"] = ten_ung_dung.get(app["app_label"], app["name"])
            for model in app["models"]:
                model["name"] = ten_model.get(model["object_name"], model["name"])
            app["models"].sort(key=lambda model: thu_tu.get(model["object_name"], 99))
        if app_label is None and self.has_permission(request):
            ai_url = reverse("admin:danh_gia_ai")
            app_list.append({
                "name": "Trí tuệ nhân tạo",
                "app_label": "sonha_ai",
                "app_url": ai_url,
                "has_module_perms": True,
                "models": [{
                    "name": "Đánh giá AI",
                    "object_name": "DanhGiaAI",
                    "admin_url": ai_url,
                    "add_url": None,
                    "view_only": True,
                    "perms": {"view": True},
                }],
            })
        return app_list

    def index(self, request, extra_context=None):
        if not self.has_permission(request):
            # AdminSite.admin_view normally intercepts this before index().
            raise PermissionDenied

        hom_nay = timezone.localdate()
        thang_hien_tai = thang_lui(hom_nay, 0)
        bat_dau = thang_lui(hom_nay, 5)
        ket_thuc = thang_lui(hom_nay, -1)
        thu = tong_theo_thang(KhoanThu, "ngay_thu", bat_dau, ket_thuc)
        chi = tong_theo_thang(KhoanChi, "ngay_chi", bat_dau, ket_thuc)
        cac_thang = []
        for i in range(5, -1, -1):
            thang = thang_lui(hom_nay, i)
            key = (thang.year, thang.month)
            cac_thang.append({
                "nhan": f"{thang.month:02d}/{thang.year}",
                "thu": thu.get(key, 0),
                "chi": chi.get(key, 0),
            })
        max_tien = max([1] + [max(row["thu"], row["chi"]) for row in cac_thang])
        for row in cac_thang:
            row["thu_text"] = so_tien_vnd(row["thu"])
            row["chi_text"] = so_tien_vnd(row["chi"])

        active = User.objects.filter(is_active=True).count()
        accounts = User.objects.count()
        cards = [
            ("Người dùng", accounts, f"{active} đang hoạt động", "admin:auth_user_changelist"),
            ("Ví gia đình", ViGiaDinh.objects.count(), "Tất cả ví", "admin:expenses_vigiadinh_changelist"),
            ("Khoản thu", KhoanThu.objects.count(), "Tất cả khoản thu", "admin:expenses_khoanthu_changelist"),
            ("Khoản chi", KhoanChi.objects.count(), "Tất cả khoản chi", "admin:expenses_khoanchi_changelist"),
        ]
        thang_nay = cac_thang[-1]
        context = {
            "cards": [
                {"label": label, "count": count, "note": note, "url": reverse(route)}
                for label, count, note, route in cards
            ],
            "cac_thang": cac_thang,
            "chart_max": max_tien,
            "thang_nay": thang_hien_tai.strftime("%m/%Y"),
            "tong_thu": thang_nay["thu_text"],
            "tong_chi": thang_nay["chi_text"],
            "chenh_lech": so_tien_vnd(thang_nay["thu"] - thang_nay["chi"]),
            "ngan_sach_count": NganSachThang.objects.filter(
                nam=hom_nay.year, thang=hom_nay.month
            ).count(),
            "nguoi_dung_gan_day": User.objects.order_by("-date_joined", "-pk")[:6],
        }
        return super().index(request, {**(extra_context or {}), **context})


so_nha_admin = SoNhaAdminSite(name="admin")


class AccountAdmin(UserAdmin):
    """Khóa tài khoản bằng is_active để giữ lịch sử giao dịch."""

    list_display = ("username", "email", "is_active", "is_staff", "date_joined")
    list_filter = ("is_active", "is_staff", "is_superuser")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("-date_joined",)

    def has_delete_permission(self, request, obj=None):
        return False


class FinanceAdmin(admin.ModelAdmin):
    """Quản trị viên xem dữ liệu tài chính ở chế độ chỉ đọc."""

    def has_module_permission(self, request):
        return quan_tri_vien(request)

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ViGiaDinh, site=so_nha_admin)
class WalletAdmin(FinanceAdmin):
    list_display = ("id", "ten", "chu_vi", "so_thanh_vien")
    search_fields = ("ten", "chu_vi__username", "thanh_vien__username")
    fields = ("ten", "chu_vi", "danh_sach_thanh_vien", "ma_moi_han")
    readonly_fields = fields
    list_select_related = ("chu_vi",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(so_tv=Count("thanh_vien", distinct=True))

    @admin.display(description="Số thành viên", ordering="so_tv")
    def so_thanh_vien(self, obj):
        return obj.so_tv

    @admin.display(description="Thành viên")
    def danh_sach_thanh_vien(self, obj):
        return ", ".join(obj.thanh_vien.order_by("username").values_list("username", flat=True))


@admin.register(KhoanChi, site=so_nha_admin)
class ExpenseAdmin(FinanceAdmin):
    list_display = ("id", "ngay_chi", "mo_ta", "danh_muc", "tien_hien_thi", "vi", "nguoi_tao")
    list_filter = ("danh_muc", "ngay_chi")
    list_select_related = ("vi", "nguoi_tao")
    search_fields = ("mo_ta", "vi__ten", "nguoi_tao__username")
    fields = ("vi", "nguoi_tao", "mo_ta", "so_tien", "danh_muc", "ngay_chi", "gio_chi", "luu_luc")
    readonly_fields = fields
    ordering = ("-ngay_chi", "-id")

    @admin.display(description="Số tiền", ordering="so_tien")
    def tien_hien_thi(self, obj):
        return so_tien_vnd(obj.so_tien)


@admin.register(KhoanThu, site=so_nha_admin)
class IncomeAdmin(FinanceAdmin):
    list_display = ("id", "ngay_thu", "mo_ta", "danh_muc", "tien_hien_thi", "vi", "nguoi_tao")
    list_filter = ("danh_muc", "ngay_thu")
    list_select_related = ("vi", "nguoi_tao")
    search_fields = ("mo_ta", "vi__ten", "nguoi_tao__username")
    fields = ("vi", "nguoi_tao", "mo_ta", "so_tien", "danh_muc", "ngay_thu", "luu_luc")
    readonly_fields = fields
    ordering = ("-ngay_thu", "-id")

    @admin.display(description="Số tiền", ordering="so_tien")
    def tien_hien_thi(self, obj):
        return so_tien_vnd(obj.so_tien)


@admin.register(NganSachThang, site=so_nha_admin)
class BudgetAdmin(FinanceAdmin):
    list_display = ("id", "vi", "nam", "thang", "han_muc_hien_thi")
    list_filter = ("nam", "thang")
    list_select_related = ("vi",)
    search_fields = ("vi__ten",)
    fields = ("vi", "nam", "thang", "han_muc")
    readonly_fields = fields
    ordering = ("-nam", "-thang", "-id")

    @admin.display(description="Hạn mức", ordering="han_muc")
    def han_muc_hien_thi(self, obj):
        return so_tien_vnd(obj.han_muc)


so_nha_admin.register(User, AccountAdmin)
so_nha_admin.register(Group, GroupAdmin)

from .models import DanhMucRieng, NganSachDanhMuc, MucTieuTietKiem, DongGopTietKiem, TaiLieuRAG, DoanTaiLieu, NhatKyAI
from .v4_ai import index_document
from django import forms

class RAGForm(forms.ModelForm):
    noi_dung=forms.CharField(widget=forms.Textarea,max_length=100000)
    class Meta:
        model=TaiLieuRAG
        fields="__all__"

@admin.register(TaiLieuRAG,site=so_nha_admin)
class RagAdmin(admin.ModelAdmin):
    form=RAGForm
    list_display=("tieu_de","nguon","duyet")
    list_filter=("duyet",)
    search_fields=("tieu_de","nguon")
    def save_model(self,request,obj,form,change):
        super().save_model(request,obj,form,change)
        index_document(obj)

@admin.register(NhatKyAI,site=so_nha_admin)
class LogAdmin(FinanceAdmin):
    list_display=("loai","thoi_gian_ms","trang_thai","tao_luc")
    list_filter=("loai","trang_thai")
    fields=("loai","thoi_gian_ms","trang_thai","tao_luc")
    readonly_fields=fields

for model in (DanhMucRieng,NganSachDanhMuc,MucTieuTietKiem,DongGopTietKiem):
    so_nha_admin.register(model,FinanceAdmin)

from .models import LoiMoiVi, LoNhapGiaoDich
@admin.register(LoiMoiVi, site=so_nha_admin)
class InviteHistoryAdmin(FinanceAdmin):
    list_display=("vi","nguoi_tao","tao_luc","het_han","thu_hoi_luc")
    fields=list_display
    readonly_fields=fields

@admin.register(LoNhapGiaoDich, site=so_nha_admin)
class ImportHistoryAdmin(FinanceAdmin):
    list_display=("vi","user","trang_thai","tao_luc")
    fields=list_display
    readonly_fields=fields
