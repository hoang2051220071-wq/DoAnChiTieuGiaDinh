from django.db import models
from django.conf import settings
from django.utils import timezone
from .vector_field import PortableVectorField


# Create your models here.from django.db import models


class KhoanChi(models.Model):
    danh_muc_rieng = models.ForeignKey("DanhMucRieng", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    ai_nhan_de_xuat = models.CharField(max_length=80, blank=True, default="")
    ai_confidence = models.FloatField(null=True, blank=True)
    nguon_phan_loai = models.CharField(max_length=12, default="manual", choices=[("manual","Người dùng"),("ml","AI"),("rule","Đã học")])

    @property
    def ten_danh_muc(self):
        return self.danh_muc_rieng.ten if self.danh_muc_rieng_id else self.get_danh_muc_display()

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
    danh_muc_rieng = models.ForeignKey("DanhMucRieng", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    ai_nhan_de_xuat = models.CharField(max_length=80, blank=True, default="")
    ai_confidence = models.FloatField(null=True, blank=True)
    nguon_phan_loai = models.CharField(max_length=12, default="manual", choices=[("manual","Người dùng"),("ml","AI"),("rule","Đã học")])

    @property
    def ten_danh_muc(self):
        return self.danh_muc_rieng.ten if self.danh_muc_rieng_id else self.get_danh_muc_display()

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

class DanhMucRieng(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.CASCADE)
    ten = models.CharField(max_length=80)
    ten_chuan = models.CharField(max_length=80, editable=False)
    loai = models.CharField(max_length=3, choices=[("chi", "Chi"), ("thu", "Thu")])
    class Meta:
        constraints = [models.UniqueConstraint(fields=["vi", "loai", "ten_chuan"], name="v4_category_unique")]
    def __str__(self):
        return self.ten

class NganSachDanhMuc(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.CASCADE)
    ma = models.CharField(max_length=40)
    danh_muc_rieng = models.ForeignKey(DanhMucRieng, null=True, blank=True, on_delete=models.PROTECT)
    nam = models.PositiveIntegerField()
    thang = models.PositiveSmallIntegerField()
    han_muc = models.PositiveBigIntegerField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["vi","ma","nam","thang"], name="v4_budget_category_unique"),
                       models.CheckConstraint(condition=models.Q(han_muc__gt=0,thang__gte=1,thang__lte=12),name="v4_budget_valid")]

class MucTieuTietKiem(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.CASCADE)
    ten = models.CharField(max_length=100)
    so_tien_muc_tieu = models.PositiveBigIntegerField()
    ngay_du_kien = models.DateField()
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(so_tien_muc_tieu__gt=0),name="v4_goal_positive")]

class DongGopTietKiem(models.Model):
    muc_tieu = models.ForeignKey(MucTieuTietKiem, on_delete=models.CASCADE, related_name="dong_gop")
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    so_tien = models.PositiveBigIntegerField()
    ngay = models.DateField(default=timezone.localdate)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(so_tien__gt=0),name="v4_contribution_positive")]

class PhienChat(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    tieu_de = models.CharField(max_length=100, default="Trò chuyện mới")
    tao_luc = models.DateTimeField(auto_now_add=True)

class TinNhanChat(models.Model):
    phien = models.ForeignKey(PhienChat, on_delete=models.CASCADE, related_name="tin_nhan")
    vai_tro = models.CharField(max_length=12, choices=[("user","Người dùng"),("assistant","Trợ lý")])
    noi_dung = models.TextField()
    nguon = models.CharField(max_length=30, blank=True)
    tao_luc = models.DateTimeField(auto_now_add=True)

class TaiLieuRAG(models.Model):
    tieu_de = models.CharField(max_length=180)
    nguon = models.CharField(max_length=500)
    noi_dung = models.TextField()
    duyet = models.BooleanField(default=False)
    def __str__(self):
        return self.tieu_de

class DoanTaiLieu(models.Model):
    embedding = PortableVectorField(dimensions=1536, null=True, blank=True, editable=False)
    embedding_model = models.CharField(max_length=80, blank=True, default="", editable=False)
    tai_lieu = models.ForeignKey(TaiLieuRAG, on_delete=models.CASCADE, related_name="doan")
    thu_tu = models.PositiveIntegerField()
    noi_dung = models.TextField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["tai_lieu","thu_tu"],name="v4_rag_chunk_unique")]

class QuyTacDanhMuc(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.CASCADE)
    mo_ta_chuan = models.CharField(max_length=200)
    ma = models.CharField(max_length=40)
    danh_muc_rieng = models.ForeignKey(DanhMucRieng, on_delete=models.CASCADE, null=True, blank=True)
    nguoi_xac_nhan = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["vi","mo_ta_chuan"],name="v4_learning_unique")]

class NhatKyAI(models.Model):
    vi = models.ForeignKey(ViGiaDinh, on_delete=models.SET_NULL, null=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    loai = models.CharField(max_length=25)
    thoi_gian_ms = models.PositiveIntegerField()
    trang_thai = models.CharField(max_length=20)
    tao_luc = models.DateTimeField(auto_now_add=True)

class LoNhapGiaoDich(models.Model):
    vi = models.ForeignKey(ViGiaDinh,on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    rows = models.JSONField(default=list)
    trang_thai = models.CharField(max_length=16,default="queued",choices=[("queued","Đang chờ"),("ready","Chờ xác nhận"),("saved","Đã lưu"),("failed","Lỗi")])
    tao_luc = models.DateTimeField(auto_now_add=True)

class LoiMoiVi(models.Model):
    vi = models.ForeignKey(ViGiaDinh,on_delete=models.CASCADE,related_name="loi_moi")
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True)
    code_hash = models.CharField(max_length=64,unique=True,editable=False)
    tao_luc = models.DateTimeField(default=timezone.now)
    het_han = models.DateTimeField()
    thu_hoi_luc = models.DateTimeField(null=True,blank=True)
