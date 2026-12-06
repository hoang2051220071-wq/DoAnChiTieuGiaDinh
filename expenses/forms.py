from django import forms
from .models import KhoanChi, NganSachThang


class KhoanChiForm(forms.ModelForm):
    class Meta:
        model = KhoanChi
        fields = ["mo_ta", "so_tien", "danh_muc", "ngay_chi", "gio_chi"]     
        labels = {
            "danh_muc": "Danh mục",
            "mo_ta": "Mô tả khoản chi",
            "so_tien": "Số tiền (đồng)",
            "ngay_chi": "Ngày chi",
            "gio_chi": "Giờ chi thực tế (nếu biết)",
        }
        widgets = {
            "ngay_chi": forms.DateInput(attrs={"type": "date"}),
            "gio_chi": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        }
class NganSachThangForm(forms.ModelForm):
    class Meta:
        model = NganSachThang
        fields = ["han_muc"]
        labels = {"han_muc": "Ngân sách tháng này (đồng)"}