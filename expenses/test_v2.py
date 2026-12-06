from datetime import date
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.core import signing
from django.utils import timezone
from .models import ViGiaDinh, KhoanChi, NganSachThang
from .assistant import execute, answer
from .wallets import invite_hash

class WalletBudgetTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.a=User.objects.create_user(username="alice")
        self.b=User.objects.create_user(username="bob")
        self.wallet=ViGiaDinh.objects.create(ten="Gia dinh", chu_vi=self.a)
        self.wallet.thanh_vien.add(self.a)
        self.personal=ViGiaDinh.objects.create(ten="Rieng", chu_vi=self.b)
        self.personal.thanh_vien.add(self.b)
        self.client.force_login(self.a)

    def test_invite_join_switch_and_isolation(self):
        self.assertEqual(self.client.post("/vi/ma-moi/").status_code,302)
        token=self.client.session["invite"]
        self.client.force_login(self.b)
        self.assertEqual(self.client.post("/vi/chon/",{"wallet_id":self.wallet.pk}).status_code,404)
        self.client.post("/vi/tham-gia/",{"ma":"forged"})
        self.assertFalse(self.wallet.thanh_vien.filter(pk=self.b.pk).exists())
        self.client.post("/vi/tham-gia/",{"ma":token})
        self.assertTrue(self.wallet.thanh_vien.filter(pk=self.b.pk).exists())
        self.assertEqual(self.client.session["wallet_id"],self.wallet.pk)
        today=timezone.localdate()
        self.client.post("/vi/",{"mo_ta":"Mua rau","so_tien":80000,"ngay_chi":today,"danh_muc":"an_uong","du_lieu_qr":"demo QR"})
        self.assertEqual(KhoanChi.objects.get().du_lieu_qr,"demo QR")
        self.client.post("/vi/chon/",{"wallet_id":self.personal.pk})
        self.assertNotContains(self.client.get("/vi/"),"Mua rau")
        self.client.force_login(self.a)
        self.client.post("/vi/chon/",{"wallet_id":self.wallet.pk})
        self.assertContains(self.client.get("/vi/"),"Mua rau")
        self.client.post("/vi/",{"loai_form":"ngan_sach","han_muc":100000})
        response=self.client.get("/vi/")
        self.assertEqual(response.context["percent"],80)
        self.assertContains(response,"ít nhất 80%")
        self.assertEqual(response.context["con_lai"],20000)
        self.assertEqual(response.context["thong_ke"][0]["tong"],80000)

    def test_nonmembers_and_invalid_amount(self):
        self.assertEqual(self.client.post("/vi/chon/",{"wallet_id":self.personal.pk}).status_code,404)
        resp=self.client.post("/vi/",{"mo_ta":"zero","so_tien":0,"ngay_chi":timezone.localdate(),"danh_muc":"khac"})
        self.assertTrue(resp.context["form"].errors)
        self.assertFalse(KhoanChi.objects.exists())
        self.client.post("/vi/tao/",{"ten":"Ví mới"})
        self.assertTrue(ViGiaDinh.objects.filter(ten="Ví mới",thanh_vien=self.a).exists())

    def test_pwa_and_private_cache(self):
        self.assertContains(self.client.get("/vi/"),"manifest.webmanifest")
        self.assertIn("no-store",self.client.get("/vi/")["Cache-Control"])
        self.assertContains(self.client.get("/service-worker.js"),"không lưu")
        self.assertEqual(self.client.get("/service-worker.js")["Service-Worker-Allowed"],"/")
        
    def test_llm_plan_not_raw_sql(self):
        names=dict(KhoanChi._meta.get_field("danh_muc").choices)
        with self.assertRaises(ValueError):
            execute(self.wallet,{"op":"DROP TABLE","category":"all","start":"2026-12-01","end":"2026-12-31"},names)
        with self.assertRaises(ValueError):
            execute(self.wallet,{"op":"sum","category":"all","start":"2026-12-01","end":"2026-12-31","wallet":self.personal.pk},names)
        with patch("expenses.assistant.llm_enabled",return_value=True), patch("expenses.assistant.llm_plan",return_value={"op":"sum","category":"all","start":"2026-12-01","end":"2026-12-31"}):
            result,mode=answer(self.wallet,"Chi tháng này bao nhiêu?",date(2026,12,6),names,True)
            self.assertEqual(mode,"llm")
            self.assertIn("0 đồng",result)
