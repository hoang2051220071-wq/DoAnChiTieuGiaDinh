from django.db import models
from django.conf import settings
from django.utils import timezone


# Create your models here.from django.db import models


class KhoanChi(models.Model):
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="khoan_chi_da_tao")
    du_lieu_qr = models.TextField(blank=True, default="", editable=False)
    vi = models.ForeignKey(
        "ViGiaDinh",
        on_delete=models.PROTECT,
        related_name="khoan_chi",
        null=True,
        blank=True,
    )
    mo_ta = models.CharField(max_length=200)
    so_tien = models.PositiveBigIntegerField()
    ngay_chi = models.DateField()
    gio_chi = models.TimeField(null=True, blank=True)
    luu_luc = models.DateTimeField(null=True, blank=True, editable=False)
    danh_muc = models.CharField(
        max_length=30,
        choices=[
            ("an_uong", "Ăn uống"),
            ("di_chuyen", "Di chuyển"),
            ("nha_o", "Nhà ở"),
            ("dien_nuoc", "Điện nước"),
            ("suc_khoe", "Sức khỏe"),
            ("giao_duc", "Giáo dục"),
            ("mua_sam", "Mua sắm"),
            ("giai_tri", "Giải trí"),
            ("qua_tang", "Quà tặng"),
            ("khac", "Khác"),
        ],
        default="khac",
    )
    def save(self, *args, **kwargs):
        if self._state.adding and self.luu_luc is None:
            self.luu_luc = timezone.now()
        super().save(*args, **kwargs)
class NganSachThang(models.Model):
    vi = models.ForeignKey(
        "ViGiaDinh",
        on_delete=models.PROTECT,
        related_name="ngan_sach_thang",
        null=True,
        blank=True,
    )
    nam = models.PositiveIntegerField()
    thang = models.PositiveSmallIntegerField()
    han_muc = models.PositiveBigIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
        fields=["vi", "nam", "thang"],                
        name="ngan_sach_duy_nhat_theo_thang",
            )
        ]
class ViGiaDinh(models.Model):
    chu_vi = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="vi_so_huu")
    ma_moi_hash = models.CharField(max_length=64, null=True, blank=True, unique=True, editable=False)
    ma_moi_han = models.DateTimeField(null=True, blank=True, editable=False)
    ten = models.CharField(max_length=100)
    thanh_vien = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="vi_gia_dinh",
    )

    def __str__(self):
        return self.ten

class KhoanThu(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.PROTECT, related_name="khoan_thu")
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="khoan_thu_da_tao")
    mo_ta = models.CharField(max_length=200)
    so_tien = models.PositiveBigIntegerField()
    ngay_thu = models.DateField()
    luu_luc = models.DateTimeField(default=timezone.now, editable=False)
    danh_muc = models.CharField(max_length=30, choices=[
        ("luong", "Lương"), ("thuong", "Thưởng"),
        ("kinh_doanh", "Kinh doanh"), ("qua_tang", "Quà tặng"),
        ("hoan_tien", "Hoàn tiền"), ("khac", "Khác"),
    ], default="khac")
