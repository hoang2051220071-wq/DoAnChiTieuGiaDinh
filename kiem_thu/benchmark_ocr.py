"""Chạy OCR qua HTTP endpoint Django, ảnh hóa đơn mô phỏng tạo bằng Pillow."""
import os
import sys
from pathlib import Path
from io import BytesIO
from datetime import date
import shutil
import subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"
os.environ["DJANGO_DEBUG"]="1"
os.environ.pop("DATABASE_URL",None)
import django
django.setup()
from django.test import Client
from django.test.utils import setup_databases, teardown_databases
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from benchmark import report

def main():
    exe=shutil.which("tesseract") or (str(Path.home()/"Downloads"/"tesseract.exe") if (Path.home()/"Downloads"/"tesseract.exe").is_file() else None)
    if not exe: raise SystemExit("Cần cài Tesseract.")
    langs=subprocess.check_output([exe,"--list-langs"],text=True).splitlines()
    os.environ.setdefault("TESSERACT_LANG","vie+eng" if "vie" in langs else "eng")
    print("Ngôn ngữ OCR:",os.environ["TESSERACT_LANG"],flush=True)
    data=ROOT/"kiem_thu"/"hoa_don_mau";data.mkdir(exist_ok=True)
    cases=[
        ("TOTAL",55000),("AMOUNT DUE",127000),("GRAND TOTAL",450000),("TONG TIEN",75000),
        ("TONG THANH TOAN",145000),("TONG CONG",490000),("KHACH PHAI TRA",183000),
        ("CAN THANH TOAN",63000),("THANH TOAN",210000),("TOTAL DUE",98000),
        ("TỔNG TIỀN",115000),("TỔNG THANH TOÁN",280000),("TỔNG CỘNG",325000),
        ("KHÁCH PHẢI TRẢ",73500),("CẦN THANH TOÁN",91500),
        ("TOTAL",85000),("AMOUNT DUE",195000),("TONG TIEN",150000),
        ("TONG CONG TIEN THANH TOAN",390000),("TONG THANH TOAN",640000),
    ]
    config=setup_databases(verbosity=0,interactive=False)
    try:
        u=get_user_model().objects.create_user(username="ocr_test");client=Client(HTTP_HOST="localhost");client.force_login(u)
        rows=[]
        font_path=next((str(p) for p in [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),Path("C:/Windows/Fonts/arial.ttf")] if p.is_file()),"DejaVuSans.ttf")
        for i,(label,amount) in enumerate(cases,1):
            im=Image.new("RGB",(940,650),"#ffffff" if i%3 else "#f1f1eb")
            draw=ImageDraw.Draw(im)
            font=ImageFont.truetype(font_path,30)
            header=ImageFont.truetype(font_path,39)
            draw.text((45,30),"SO NHA - HOA DON MAU",fill="#222222",font=header)
            draw.text((45,94),"Ngay: 06/12/2026",fill="#222222",font=font)
            draw.line((45,150,890,150),fill="#444444",width=2)
            draw.text((45,180),"MAT HANG       SL       DON GIA",font=font,fill="#222222")
            draw.text((45,240),f"Tra sua         1         {amount//2:,}",font=font,fill="#222222")
            draw.text((45,290),f"Banh mi         1         {amount-amount//2:,}",font=font,fill="#222222")
            draw.line((45,350,890,350),fill="#444444",width=2)
            formatted=f"{amount:,}" if i%2 else f"{amount:,}".replace(",",".")
            if i%4==0:
                draw.text((45,390),label+":",font=font,fill="#111111")
                draw.text((45,445),formatted+" VND",font=font,fill="#111111")
            else:
                draw.text((45,390),label+": "+formatted+" VND",font=font,fill="#111111")
            draw.text((45,540),"CAM ON QUY KHACH",font=font,fill="#222222")
            if i%4==1: im=im.rotate(1.2,resample=Image.Resampling.BICUBIC,expand=True,fillcolor="white")
            if i%4==2: im=im.filter(ImageFilter.GaussianBlur(.65))
            file=data/f"hoa_don_{i:02}.png";im.save(file)
            response=client.post("/doc-hoa-don/",{"anh":SimpleUploadedFile(file.name,file.read_bytes(),content_type="image/png")})
            got=response.json().get("so_tien")
            rows.append([file.name,label,amount,got,int(got==amount)])
            print(i,amount,got,flush=True)
        report("ocr_20.csv",rows,["anh_mo_phong","nhan_tong","so_tien_dung","so_tien_doc","dung"])
    finally: teardown_databases(config,verbosity=0)
if __name__=="__main__":main()
