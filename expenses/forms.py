from django import forms
from .models import KhoanChi, NganSachThang, KhoanThu, DanhMucRieng


class WalletCategoryForm(forms.ModelForm):
    def __init__(self, *args, wallet=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.wallet = wallet
        kind = "chi" if self._meta.model is KhoanChi else "thu"
        self.fields["danh_muc_rieng"].queryset = DanhMucRieng.objects.filter(vi=wallet, loai=kind) if wallet else DanhMucRieng.objects.none()
        self.fields["danh_muc_rieng"].required = False
        self.fields["danh_muc_rieng"].label = "Danh mục riêng (nếu chọn sẽ thay danh mục mặc định)"

    def clean(self):
        cleaned=super().clean()
        if cleaned.get("danh_muc_rieng"):
            cleaned["danh_muc"]="khac"
        return cleaned

class KhoanChiForm(WalletCategoryForm):
    so_tien = forms.IntegerField(label="Số tiền (đồng)", min_value=1, max_value=10**15)
    class Meta:
        model = KhoanChi
        fields = ["mo_ta", "so_tien", "danh_muc", "danh_muc_rieng", "ngay_chi", "gio_chi"]     
        labels = {
            "danh_muc": "Danh mục",
            "mo_ta": "Mô tả khoản chi",
            "so_tien": "Số tiền (đồng)",
            "ngay_chi": "Ngày chi",
            "gio_chi": "Giờ chi thực tế (nếu biết)",
        }
        widgets = {
            "ngay_chi": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "gio_chi": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        }
class NganSachThangForm(forms.ModelForm):
    han_muc = forms.IntegerField(label="Ngân sách tháng này (đồng)", min_value=1, max_value=10**15)
    class Meta:
        model = NganSachThang
        fields = ["han_muc"]
        labels = {"han_muc": "Ngân sách tháng này (đồng)"}
    

class KhoanThuForm(WalletCategoryForm):
    so_tien = forms.IntegerField(label="Số tiền (đồng)", min_value=1, max_value=10**15)

    class Meta:
        model = KhoanThu
        fields = ["mo_ta", "so_tien", "danh_muc", "danh_muc_rieng", "ngay_thu"]
        labels = {"mo_ta": "Mô tả khoản thu", "danh_muc": "Nguồn thu", "ngay_thu": "Ngày thu"}
        widgets = {"ngay_thu": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}
