from django import forms
from .models import KhoanChi, NganSachThang, KhoanThu


class KhoanChiForm(forms.ModelForm):
    so_tien = forms.IntegerField(label="Số tiền (đồng)", min_value=1, max_value=10**15)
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
            "ngay_chi": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "gio_chi": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        }
class NganSachThangForm(forms.ModelForm):
    han_muc = forms.IntegerField(label="Ngân sách tháng này (đồng)", min_value=1, max_value=10**15)
    class Meta:
        model = NganSachThang
        fields = ["han_muc"]
        labels = {"han_muc": "Ngân sách tháng này (đồng)"}
    

class KhoanThuForm(forms.ModelForm):
    so_tien = forms.IntegerField(label="Số tiền (đồng)", min_value=1, max_value=10**15)

    class Meta:
        model = KhoanThu
        fields = ["mo_ta", "so_tien", "danh_muc", "ngay_thu"]
        labels = {"mo_ta": "Mô tả khoản thu", "danh_muc": "Nguồn thu", "ngay_thu": "Ngày thu"}
        widgets = {"ngay_thu": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}
