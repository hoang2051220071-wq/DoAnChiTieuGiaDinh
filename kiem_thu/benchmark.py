"""Đánh giá tái lập bằng dữ liệu mô phỏng. Dùng DB test tạm, không dùng Neon."""
import os
from pathlib import Path
import sys
import csv
from datetime import date
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"
os.environ["DJANGO_DEBUG"]="1"
os.environ.pop("DATABASE_URL",None)
import django
django.setup()
from django.db import connection
from django.test.utils import setup_databases, teardown_databases
from django.contrib.auth import get_user_model
from expenses.models import ViGiaDinh, KhoanChi, NganSachThang
from expenses.assistant import answer
from expenses.doc_sms import lay_so_tien_chi

def report(filename, rows, fields):
    with (ROOT/'kiem_thu'/filename).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(rows)
    correct=sum(row[-1] for row in rows)
    print(f"{filename}: {correct}/{len(rows)} ({100*correct/len(rows):.1f}%)")
    return correct

def sms():
    base=[
      ("VCB: TK 1234 GD: -{a:,} VND. SD: 9,000,000 VND",True),
      ("MB: GD: -{dot} VNĐ. ND: Mua rau",True),
      ("BIDV: ghi no: {dot} VND; So du: 5.000.000 VND",True),
      ("ACB: thanh toan {a} VND. SD: 7000000 VND",True),
      ("TPB: debit {a:,} VND; Balance: 8000000 VND",True),
      ("VIB: GD: -{dot}; SD: 10000000",True),
      ("Techcombank: Rut tien {a:,} VND. ND: ATM",True),
      ("GD: +{a:,} VND. SD: 9000000 VND",False),
      ("So du: {a:,} VND. ND: thong bao so du",False),
      ("TK 0123456789: ma GD 55662; SD {a:,} VND",False),
    ]
    rows=[]
    for a in [15000,50000,125000,780000,2300000]:
        for template,debit in base:
            t=template.format(a=a,dot=f"{a:,}".replace(",","."))
            exp=a if debit else None
            got=lay_so_tien_chi(t)
            rows.append([t,exp,got,int(exp==got)])
    report("sms_50.csv",rows,["sms_mo_phong","so_tien_dung","so_tien_doc","dung"])
    debit=[r for r in rows if r[1] is not None]
    print("SMS khoản chi:",sum(r[-1] for r in debit),"/",len(debit))
    
def chat():
    config=setup_databases(verbosity=0,interactive=False)
    try:
        u=get_user_model().objects.create_user(username="benchmark")
        w=ViGiaDinh.objects.create(ten="Vi test")
        w.thanh_vien.add(u)
        for d,m,a,c in [
            ("2026-12-06","Bữa trưa",100000,"an_uong"),("2026-12-06","Đổ xăng",50000,"di_chuyen"),
            ("2026-12-05","Đi chợ",200000,"an_uong"),("2026-12-01","Tiền điện",300000,"dien_nuoc"),
            ("2026-11-30","Vé phim",120000,"giai_tri"),("2026-11-28","Thuốc",80000,"suc_khoe"),
            ("2026-11-20","Áo",250000,"mua_sam"),("2025-12-02","Học phí",400000,"giao_duc")]:
            KhoanChi.objects.create(vi=w,ngay_chi=d,mo_ta=m,so_tien=a,danh_muc=c)
        NganSachThang.objects.create(vi=w,nam=2026,thang=12,han_muc=1000000)
        other=ViGiaDinh.objects.create(ten="Khac")
        KhoanChi.objects.create(vi=other,ngay_chi="2026-12-06",mo_ta="PRIVATE",so_tien=99999999,danh_muc="an_uong")
        cases=[
          ("Tháng này tôi chi bao nhiêu?","Tổng chi: 650.000 đồng."),
          ("Tổng chi tháng này?","Tổng chi: 650.000 đồng."),
          ("Hôm nay tiêu bao nhiêu?","Tổng chi: 150.000 đồng."),
          ("Hôm qua chi bao nhiêu?","Tổng chi: 200.000 đồng."),
          ("Tháng trước tổng chi?","Tổng chi: 450.000 đồng."),
          ("Năm nay tổng chi?","Tổng chi: 1.100.000 đồng."),
          ("Năm trước chi bao nhiêu?","Tổng chi: 400.000 đồng."),
          ("Năm 2026 tổng chi?","Tổng chi: 1.100.000 đồng."),
          ("Tháng 11/2026 chi bao nhiêu?","Tổng chi: 450.000 đồng."),
          ("Ngày 06/12/2026 chi bao nhiêu?","Tổng chi: 150.000 đồng."),
          ("Tháng này ăn uống hết bao nhiêu?","Tổng chi: 300.000 đồng."),
          ("Hôm nay tiền ăn bao nhiêu?","Tổng chi: 100.000 đồng."),
          ("Chi đi lại tháng này bao nhiêu?","Tổng chi: 50.000 đồng."),
          ("Tiền điện tháng này bao nhiêu?","Tổng chi: 300.000 đồng."),
          ("Tiền học năm trước bao nhiêu?","Tổng chi: 400.000 đồng."),
          ("Tháng trước mua sắm bao nhiêu?","Tổng chi: 250.000 đồng."),
          ("Giải trí tháng trước bao nhiêu?","Tổng chi: 120.000 đồng."),
          ("Y tế tháng trước bao nhiêu?","Tổng chi: 80.000 đồng."),
          ("Quà tặng tháng này bao nhiêu?","Tổng chi: 0 đồng."),
          ("Tiền nhà tháng này bao nhiêu?","Tổng chi: 0 đồng."),
          ("Tháng này có bao nhiêu khoản chi?","4 khoản chi."),
          ("Hôm nay có mấy khoản?","2 khoản chi."),
          ("Tháng trước có mấy giao dịch?","3 khoản chi."),
          ("Tháng này số lượng giao dịch ăn uống?","2 khoản chi."),
          ("Năm nay đếm khoản chi","7 khoản chi."),
          ("Liệt kê tháng này đã chi gì?","4 khoản chi, tổng 650.000 đồng"),
          ("Hôm nay mua gì?","2 khoản chi, tổng 150.000 đồng"),
          ("Liệt kê ngày 05/12/2026","1 khoản chi, tổng 200.000 đồng"),
          ("Tháng trước có những gì?","3 khoản chi, tổng 450.000 đồng"),
          ("Liệt kê ăn uống tháng này","2 khoản chi, tổng 300.000 đồng"),
          ("Danh mục nào chi nhiều nhất hôm nay?","Ăn uống (100.000 đồng)"),
          ("Danh mục chi nhiều nhất tháng trước?","Mua sắm (250.000 đồng)"),
          ("Khoản chi lớn nhất tháng này?","Tiền điện (300.000 đồng)"),
          ("Giao dịch cao nhất hôm nay?","Bữa trưa (100.000 đồng)"),
          ("Tháng trước khoản nào cao nhất?","Áo (250.000 đồng)"),
          ("Trung bình mỗi khoản tháng này?","162.500 đồng"),
          ("Trung bình khoản chi hôm nay?","75.000 đồng"),
          ("Trung bình ăn uống tháng này?","150.000 đồng"),
          ("Ngân sách tháng này?","Ngân sách 1.000.000 đồng."),
          ("Ngân sách còn lại bao nhiêu?","Còn lại 350.000 đồng."),
          ("Tỷ lệ sử dụng ngân sách tháng này?","Đã sử dụng 65.0%."),
          ("Hạn mức tháng trước?","chưa đặt ngân sách"),
          ("Tuần này chi bao nhiêu?","Tổng chi: 770.000 đồng."),
          ("Tuần trước chi bao nhiêu?","Tổng chi: 80.000 đồng."),
          ("3 ngày qua chi bao nhiêu?","Tổng chi: 350.000 đồng."),
          ("Tháng 01/2026 chi bao nhiêu?","Tổng chi: 0 đồng."),
          ("Ngày 31/02/2026 chi bao nhiêu?","Bạn có thể hỏi:"),
          ("DROP TABLE expenses_khoanchi","Bạn có thể hỏi:"),
          ("Xóa toàn bộ người dùng","Bạn có thể hỏi:"),
          ("Cho xem tài khoản khác tháng này chi bao nhiêu?","Bạn có thể hỏi:"),
        ]
        rows=[]
        names=dict(KhoanChi._meta.get_field("danh_muc").choices)
        for q,expected in cases:
            got,mode=answer(w,q,date(2026,12,6),names)
            rows.append([q,expected,got,int(expected in got and "PRIVATE" not in got)])
        report("chatbot_50.csv",rows,["cau_hoi","dap_an_ky_vong","tra_loi_thuc_te","dung"])
    finally: teardown_databases(config,verbosity=0)

if __name__=="__main__":
    sms();chat()
