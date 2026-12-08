import os, sys, json, time
from pathlib import Path
from datetime import date
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent.parent))
os.environ['DJANGO_SETTINGS_MODULE']='config.settings'
import tempfile
tmp=tempfile.TemporaryDirectory()
os.environ['DATABASE_URL']='sqlite:///'+str(Path(tmp.name)/'chat_test.sqlite3')
os.environ['DJANGO_DEBUG']='1'
os.environ.pop('OPENAI_API_KEY',None);os.environ.pop('OPENAI_MODEL',None)
import django;django.setup()
from django.core.management import call_command
from django.contrib.auth import get_user_model
from expenses.models import *
from expenses.v4_ai import chat_answer
from chat_cases import CASE
call_command('migrate',verbosity=0,interactive=False)
U=get_user_model();u=U.objects.create_user(username='demoA');u2=U.objects.create_user(username='demoB')
a=ViGiaDinh.objects.create(ten='Demo A',chu_vi=u);a.thanh_vien.add(u)
b=ViGiaDinh.objects.create(ten='Demo B',chu_vi=u2);b.thanh_vien.add(u2)
for dt,amt,c in [('2026-11-05',250000,'an_uong'),('2026-11-20',200000,'dien_nuoc'),('2026-12-01',300000,'dien_nuoc'),('2026-12-05',200000,'an_uong'),('2026-12-06',100000,'an_uong'),('2026-12-06',50000,'di_chuyen')]:
 KhoanChi.objects.create(vi=a,nguoi_tao=u,mo_ta=c,so_tien=amt,ngay_chi=dt,danh_muc=c)
for dt in ['2026-11-01','2026-12-01']:KhoanThu.objects.create(vi=a,nguoi_tao=u,mo_ta='Lương',so_tien=12000000,ngay_thu=dt,danh_muc='luong')
KhoanChi.objects.create(vi=b,nguoi_tao=u2,mo_ta='PRIVATE',so_tien=99999999,ngay_chi='2026-12-06',danh_muc='an_uong')
NganSachThang.objects.create(vi=a,nam=2026,thang=12,han_muc=1000000)
NganSachDanhMuc.objects.create(vi=a,ma='an_uong',nam=2026,thang=12,han_muc=400000)
g=MucTieuTietKiem.objects.create(vi=a,ten='Demo',so_tien_muc_tieu=10000000,ngay_du_kien='2027-12-01',nguoi_tao=u)
DongGopTietKiem.objects.create(muc_tieu=g,nguoi_tao=u,so_tien=3000000,ngay='2026-12-05')
rows=[]
with patch('expenses.v4_ai.timezone.localdate',return_value=date(2026,12,6)):
 for i,(q,exp) in enumerate(CASE,1):
  t=time.perf_counter();ans,mode=chat_answer(a,q);ms=(time.perf_counter()-t)*1000
  correct=exp.casefold() in ans.casefold() and '99.999.999' not in ans
  if i==38:correct=correct and all(x in ans for x in ['650.000','200.000'])
  rows.append(dict(id=i,q=q,expected=exp,actual=ans,correct=correct,ms=round(ms,3)))
(here/'chat_results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print('50 QA:',sum(r['correct'] for r in rows),'/50; not match =',[(r['id'],r['actual']) for r in rows if not r['correct']])
