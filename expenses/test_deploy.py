"""Kiểm thử luồng cơ bản trên SQLite và PostgreSQL."""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import KhoanChi, NganSachThang, ViGiaDinh

class DeployFlowTests(TestCase):
    def test_register_save_budget_ai_sms_and_separation(self):
        payload = {"username": "demo_test", "password1": "Demo-test!2030xy", "password2": "Demo-test!2030xy"}
        self.assertRedirects(self.client.post("/dang-ky/", payload), "/vi/")
        self.assertEqual(ViGiaDinh.objects.filter(thanh_vien__username="demo_test").count(), 1)
        today = timezone.localdate()
        self.assertRedirects(self.client.post("/vi/", {
            "mo_ta": "Đổ xăng", "so_tien": 50000, "ngay_chi": today.isoformat(),
            "danh_muc": "di_chuyen",
        }), "/vi/")
        self.assertEqual(KhoanChi.objects.get().so_tien, 50000)
        self.assertRedirects(self.client.post("/vi/", {
            "loai_form": "ngan_sach", "han_muc": 4000000,
        }), "/vi/")
        self.assertEqual(NganSachThang.objects.get().han_muc, 4000000)
        ai = self.client.post("/goi-y-danh-muc/", {"mo_ta": "đổ xăng"})
        self.assertEqual(ai.json()["danh_muc"], "di_chuyen")
        sms = self.client.post("/doc-sms-chi/", {"noi_dung": "GD -50.000 VND tai cay xang."})
        self.assertEqual(sms.json()["so_tien"], 50000)
        other = get_user_model().objects.create_user(username="other_test")
        wallet = ViGiaDinh.objects.create(ten="Ví khác")
        wallet.thanh_vien.add(other)
        KhoanChi.objects.create(vi=wallet, mo_ta="Khoản riêng", so_tien=99000, ngay_chi=today, danh_muc="di_chuyen")
        resp = self.client.get("/vi/", {"cau_hoi": "Tháng này chi đi lại bao nhiêu?"})
        self.assertIn("50.000 đồng", resp.context["tra_loi"])
        self.assertNotContains(resp, "Khoản riêng")
        self.client.force_login(other)
        self.assertNotContains(self.client.get("/vi/"), "Đổ xăng")
