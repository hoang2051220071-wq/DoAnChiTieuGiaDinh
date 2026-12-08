from datetime import date
from unittest.mock import patch
from time import perf_counter
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase,override_settings
from django.utils import timezone
from .models import *
from .wallets import new_wallet
from .v4_ai import index_document,calibrated_model,classify
from statistics import median
from math import ceil

@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class UpgradeTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.a=U.objects.create_user(username="owner",password="Demo!safe2026",email="demo@example.com")
        self.b=U.objects.create_user(username="member")
        self.c=U.objects.create_user(username="outsider")
        self.vi=new_wallet(self.a,"Gia đình A");self.vi.thanh_vien.add(self.b)
        self.other=new_wallet(self.c,"Gia đình B")
        self.client.force_login(self.a)
        self.client.post("/vi/chon/",{"wallet_id":self.vi.pk})
        self.base=f"/vi/{self.vi.pk}/"
        self.today=timezone.localdate()
    def test_categories_permissions_edit_delete_and_foreign_ids(self):
        self.assertEqual(self.client.post(self.base+"danh-muc/",{"ten":"Thú cưng","loai":"chi"}).status_code,302)
        c=DanhMucRieng.objects.get()
        self.assertEqual(self.client.post(self.base+"danh-muc/",{"ten":"THÚ CƯNG","loai":"chi"}).status_code,200)
        self.assertEqual(DanhMucRieng.objects.count(),1)
        self.assertEqual(self.client.post("/vi/",{"wallet_id":self.vi.pk,"mo_ta":"Nuôi mèo","so_tien":80000,"ngay_chi":self.today,"danh_muc":"khac","danh_muc_rieng":c.pk}).status_code,302)
        expense=KhoanChi.objects.get()
        self.assertEqual(expense.danh_muc_rieng,c)
        self.client.post(self.base+f"danh-muc/{c.pk}/xoa/")
        self.assertTrue(DanhMucRieng.objects.filter(pk=c.pk).exists())
        self.client.force_login(self.b)
        self.assertEqual(self.client.post(self.base+f"giao-dich/chi/{expense.pk}/xoa/").status_code,403)
        self.assertEqual(self.client.post(self.base+"danh-muc/",{"ten":"Sai","loai":"chi"}).status_code,403)
        self.client.force_login(self.c)
        self.assertEqual(self.client.get(self.base+"danh-muc/").status_code,404)
        self.assertEqual(self.client.get(self.base+f"giao-dich/chi/{expense.pk}/sua/").status_code,404)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(self.base+f"giao-dich/chi/{expense.pk}/sua/",{"mo_ta":"Mèo","so_tien":90000,"ngay_chi":self.today,"danh_muc":"khac","danh_muc_rieng":c.pk}).status_code,302)
        expense.refresh_from_db();self.assertEqual(expense.so_tien,90000)
        self.assertEqual(self.client.post(self.base+f"giao-dich/chi/{expense.pk}/xoa/").status_code,302)
        self.assertFalse(KhoanChi.objects.exists())
        self.client.post(self.base+f"danh-muc/{c.pk}/xoa/")
        self.assertFalse(DanhMucRieng.objects.exists())
    def test_budget_exact_boundaries(self):
        self.client.post(self.base+"ngan-sach-danh-muc/",{"ma":"an_uong","nam":self.today.year,"thang":self.today.month,"han_muc":1000000})
        row=KhoanChi.objects.create(vi=self.vi,nguoi_tao=self.a,mo_ta="Chợ",so_tien=799999,ngay_chi=self.today,danh_muc="an_uong")
        for amount,label in [(799999,"Trong hạn mức"),(800000,"Cảnh báo 80%"),(1000000,"Đạt/vượt 100%")]:
            row.so_tien=amount;row.save()
            self.assertContains(self.client.get(self.base+"ngan-sach-danh-muc/"),label)
        KhoanThu.objects.create(vi=self.vi,mo_ta="Lương",so_tien=9000000,ngay_thu=self.today)
        self.assertContains(self.client.get(self.base+"ngan-sach-danh-muc/"),"Đạt/vượt 100%")
    def test_goal_and_leave(self):
        self.client.post(self.base+"muc-tieu/",{"ten":"Du lịch","so_tien_muc_tieu":10000000,"ngay_du_kien":self.today})
        g=MucTieuTietKiem.objects.get()
        self.client.post(self.base+f"muc-tieu/{g.pk}/dong-gop/",{"so_tien":3000000})
        self.assertEqual(g.dong_gop.get().so_tien,3000000)
        self.assertFalse(KhoanChi.objects.exists())
        self.assertEqual(self.client.post(self.base+"roi/").status_code,403)
        self.client.force_login(self.b)
        self.assertEqual(self.client.post(self.base+"roi/").status_code,302)
        self.assertEqual(self.client.get(self.base+"muc-tieu/").status_code,404)
    def test_reset(self):
        self.client.logout()
        self.assertEqual(self.client.post("/quen-mat-khau/",{"email":"demo@example.com"}).status_code,302)
        self.assertEqual(len(mail.outbox),1)
        import re
        from urllib.parse import urlsplit
        url=re.search(r"http[^\s]+",mail.outbox[0].body).group(0)
        res=self.client.get(urlsplit(url).path,follow=True)
        self.assertContains(res,"Đặt lại mật khẩu")
        self.assertEqual(self.client.post(res.redirect_chain[-1][0],{"new_password1":"Pass-new-2026!","new_password2":"Pass-new-2026!"}).status_code,302)
        self.a.refresh_from_db();self.assertTrue(self.a.check_password("Pass-new-2026!"))
    def test_learning_low_confidence_and_separation(self):
        with patch("phan_loai_chi_tieu.django_views.classify",return_value={"danh_muc":"an_uong","custom_id":None,"confidence":.79,"source":"ml","needs_confirmation":True}):
            r=self.client.post("/goi-y-danh-muc/",{"mo_ta":"Mua thức ăn mèo","wallet_id":self.vi.pk})
            self.assertTrue(r.json()["needs_confirmation"])
        self.client.post("/vi/",{"wallet_id":self.vi.pk,"mo_ta":"Mua thức ăn mèo","so_tien":30000,"ngay_chi":self.today,"danh_muc":"mua_sam"})
        self.assertEqual(QuyTacDanhMuc.objects.get().ma,"mua_sam")
        self.assertEqual(KhoanChi.objects.get().ai_confidence,.79)
        self.assertEqual(classify(self.vi,"Mua thức ăn mèo")["source"],"rule")
        self.assertNotEqual(classify(self.other,"Mua thức ăn mèo")["source"],"rule")
    def test_chat_rag_and_isolation(self):
        d=TaiLieuRAG.objects.create(tieu_de="Tài liệu demo",nguon="Tự soạn",noi_dung="Ngân sách là hạn mức chi tiêu. Theo dõi ngân sách mỗi tháng.",duyet=True)
        index_document(d)
        r=self.client.post(self.base+"chat/",{"cau_hoi":"Ngân sách là gì?","knowledge":"1"})
        self.assertEqual(r.status_code,302)
        p=PhienChat.objects.get()
        self.assertIn("Nguồn: Tài liệu demo",p.tin_nhan.get(vai_tro="assistant").noi_dung)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(self.base+f"chat/{p.pk}/").status_code,404)
        self.client.force_login(self.c)
        self.assertEqual(self.client.get(self.base+"chat/").status_code,404)
        self.client.force_login(self.a)
        self.client.post(self.base+"chat/",{"cau_hoi":"Tháng này chi bao nhiêu?"})
        self.assertIn("Chưa có dữ liệu",TinNhanChat.objects.filter(vai_tro="assistant").last().noi_dung)
        d.duyet=False;d.save()
        from .v4_ai import rag
        self.assertIn("chưa có tài liệu",rag("Ngân sách là gì?"))
    def test_quota_not_bypassed_by_delete(self):
        for _ in range(50): NhatKyAI.objects.create(vi=self.vi,user=self.a,loai="chat",thoi_gian_ms=1,trang_thai="ok")
        self.assertEqual(self.client.post(self.base+"chat/",{"cau_hoi":"Tổng chi?"}).status_code,429)
        self.assertEqual(self.client.get("/vi/",{"cau_hoi":"Tổng chi?"}).status_code,429)
    def test_admin_metrics_access(self):
        self.assertEqual(self.client.get("/admin/hieu-nang-v4/").status_code,302)
        admin=get_user_model().objects.create_superuser(username="testadmin",password="test-only-Pass2026")
        self.client.force_login(admin)
        self.assertContains(self.client.get("/admin/hieu-nang-v4/"),"90.4")
    def test_perf_measurement(self):
        # CSDL test độc lập, dịch vụ đã ấm; không phải đo từ mạng Render.
        calibrated_model()
        metrics={}
        for name,call in [
            ("trang_tong_quan",lambda:self.client.get("/vi/")),
            ("AI_phan_loai",lambda:self.client.post("/goi-y-danh-muc/",{"mo_ta":"mua rau ở chợ","wallet_id":self.vi.pk})),
            ("tro_ly",lambda:self.client.post(self.base+"chat/",{"cau_hoi":"Tháng này chi bao nhiêu?"})),
        ]:
            times=[]
            for _ in range(30):
                t=perf_counter();r=call();times.append((perf_counter()-t)*1000);self.assertIn(r.status_code,[200,302])
            times.sort();metrics[name]={"n":len(times),"p50_ms":round(median(times),2),"p95_ms":round(times[ceil(.95*len(times))-1],2)}
        print("BENCHMARK_V4",metrics)
