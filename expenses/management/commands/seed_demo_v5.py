import os
from datetime import date
from django.core.management.base import BaseCommand,CommandError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.conf import settings
from expenses.models import *
from expenses.wallets import new_wallet

class Command(BaseCommand):
    help="Tạo dữ liệu giả 2 ví, 6 tài khoản, 120 giao dịch; chỉ DEV, không ghi đè."
    def handle(self,*args,**kwargs):
        if not settings.DEBUG: raise CommandError("Chỉ chạy với DJANGO_DEBUG=1 trên DB demo.")
        password=os.getenv("DEMO_PASSWORD")
        if not password or len(password)<10: raise CommandError("Đặt DEMO_PASSWORD ít nhất 10 ký tự.")
        U=get_user_model()
        names=[f"demo_{w}{n}" for w in ("a","b") for n in range(1,4)]
        if U.objects.filter(username__in=names).exists(): raise CommandError("Tài khoản demo đã tồn tại; không ghi đè.")
        with transaction.atomic():
            for wi,w in enumerate(("a","b")):
                users=[U.objects.create_user(username=f"demo_{w}{n}",password=password) for n in range(1,4)]
                vi=new_wallet(users[0],f"Gia đình demo {w.upper()}")
                vi.thanh_vien.add(*users[1:])
                for kind in ("chi","thu"):
                    for k in range(2):
                        title=f"Mẫu {kind} {k+1}"
                        DanhMucRieng.objects.create(vi=vi,loai=kind,ten=title,ten_chuan=title.lower().replace("ẫ","a"))
                for month in (10,11,12):
                    NganSachThang.objects.create(vi=vi,nam=2026,thang=month,han_muc=10_000_000)
                    NganSachDanhMuc.objects.create(vi=vi,nam=2026,thang=month,ma="an_uong",han_muc=3_000_000)
                    ex=list(KhoanChi._meta.get_field("danh_muc").choices)
                    inc=list(KhoanThu._meta.get_field("danh_muc").choices)
                    for k in range(15):
                        code,label=ex[k%len(ex)];KhoanChi.objects.create(vi=vi,nguoi_tao=users[k%3],mo_ta=f"{label} mẫu {k+1}",so_tien=(k+1+wi)*30_000,ngay_chi=date(2026,month,k+1),danh_muc=code)
                    for k in range(5):
                        code,label=inc[k];KhoanThu.objects.create(vi=vi,nguoi_tao=users[k%3],mo_ta=f"{label} mẫu",so_tien=(k+1+wi)*500_000,ngay_thu=date(2026,month,k+1),danh_muc=code)
                for k in range(2):
                    g=MucTieuTietKiem.objects.create(vi=vi,nguoi_tao=users[0],ten=f"Mục tiêu mẫu {k+1}",so_tien_muc_tieu=10_000_000,ngay_du_kien=date(2027,12,31))
                    DongGopTietKiem.objects.create(muc_tieu=g,nguoi_tao=users[0],so_tien=(k+1)*1_000_000)
        self.stdout.write("Đã tạo 6 tài khoản, 2 ví, 90 khoản chi, 30 khoản thu, 8 danh mục riêng, 4 mục tiêu.")
