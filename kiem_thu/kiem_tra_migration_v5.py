import os,sys,tempfile
sys.path.insert(0,os.getcwd())
temp=tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"]="sqlite:///"+temp.name+"/upgrade.sqlite3"
os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"
import django;django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone
from datetime import timedelta
ex=MigrationExecutor(connection)
target=[("expenses","0010_tailieurag_khoanchi_ai_confidence_and_more")]
ex.migrate(target)
state=ex.loader.project_state(target)
U=state.apps.get_model("auth","User");W=state.apps.get_model("expenses","ViGiaDinh");K=state.apps.get_model("expenses","KhoanChi")
u=U.objects.create(username="upgrade-test");w=W.objects.create(ten="Test",chu_vi=u,ma_moi_hash="a"*64,ma_moi_han=timezone.now()+timedelta(hours=12));w.thanh_vien.add(u)
k=K.objects.create(vi=w,nguoi_tao=u,mo_ta="old",so_tien=100000,ngay_chi="2026-12-08")
ex=MigrationExecutor(connection);ex.migrate(ex.loader.graph.leaf_nodes())
from expenses.models import KhoanChi,LoiMoiVi,ViGiaDinh
assert KhoanChi.objects.get(pk=k.pk).so_tien==100000
assert ViGiaDinh.objects.get(pk=w.pk).thanh_vien.filter(pk=u.pk).exists()
assert LoiMoiVi.objects.get(vi_id=w.pk).code_hash=="a"*64
print("Migration 0010 → 0013: preserves old transaction, wallet membership and invitation hash.")
