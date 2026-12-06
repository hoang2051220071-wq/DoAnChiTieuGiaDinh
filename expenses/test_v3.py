from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.utils import timezone
from .models import ViGiaDinh, KhoanChi, KhoanThu, NganSachThang
from .wallets import new_wallet, invite_hash

class FamilyIncomeTests(TestCase):
    def setUp(self):
        self.users = [get_user_model().objects.create_user(username=f"nguoi{i}") for i in range(4)]
        self.personal = [new_wallet(u, f"Vi rieng {i}") for i, u in enumerate(self.users)]
        self.wallet = new_wallet(self.users[0], "Gia dinh V3")
        self.clients = [Client() for u in self.users]
        for client, user in zip(self.clients, self.users):
            client.force_login(user)
        self.owner = self.clients[0]
        self.owner.post("/vi/chon/", {"wallet_id": self.wallet.pk})
        self.owner.post("/vi/ma-moi/", {"wallet_id": self.wallet.pk})
        self.code = self.owner.session["invite"]
        self.today = timezone.localdate()
        for client in self.clients[1:]:
            client.post("/vi/tham-gia/", {"ma": self.code.lower()})

    def expense(self, i, amount, wallet=None):
        return self.clients[i].post("/vi/", {"wallet_id": wallet or self.wallet.pk,
            "mo_ta": f"Chi {i}", "so_tien": amount, "danh_muc": "an_uong", "ngay_chi": self.today,
            "nguoi_tao": self.users[0].pk})

    def income(self, i, amount):
        return self.clients[i].post("/vi/", {"wallet_id": self.wallet.pk, "loai_form": "thu",
            "thu-mo_ta": f"Thu {i}", "thu-so_tien": amount, "thu-danh_muc": "luong",
            "thu-ngay_thu": self.today, "nguoi_tao": self.users[0].pk})

    def test_four_people_shared_totals_and_author(self):
        self.assertEqual(self.wallet.thanh_vien.count(), 4)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.ma_moi_hash, invite_hash(self.code))
        for i in range(4):
            self.assertEqual(self.expense(i, 10000*(i+1)).status_code,302)
            self.assertEqual(self.income(i, 100000*(i+1)).status_code,302)
        for i in range(4):
            self.assertEqual(KhoanChi.objects.get(mo_ta=f"Chi {i}").nguoi_tao, self.users[i])
            self.assertEqual(KhoanThu.objects.get(mo_ta=f"Thu {i}").nguoi_tao, self.users[i])
        r = self.clients[3].get("/vi/")
        self.assertEqual(r.context["tong_thang"],100000)
        self.assertEqual(r.context["tong_thu"],1000000)
        self.assertEqual(r.context["chenh_lech"],900000)
        stats = {m["ten"]: m for m in r.context["member_stats"]}
        self.assertEqual(stats["nguoi3"]["chi"],40000)
        self.assertEqual(stats["nguoi3"]["thu"],400000)
        self.assertContains(r,"Thu 0")
        self.assertContains(r,"Chi 2")
        for question, result in [("Tháng này thu nhập bao nhiêu?","1.000.000 đồng"),("Chênh lệch thu chi tháng này?","900.000 đồng")]:
            self.assertContains(self.owner.post("/vi/", {"loai_form":"tro_ly", "cau_hoi":question}),result)

    def test_permissions_remove_history_and_revoke_invite(self):
        member = self.clients[1]
        self.assertEqual(member.post("/vi/ma-moi/").status_code,403)
        self.assertEqual(member.post("/vi/xoa-thanh-vien/",{"member_id":self.users[2].pk}).status_code,403)
        self.assertEqual(member.post("/vi/",{"loai_form":"ngan_sach","han_muc":1000000}).status_code,403)
        self.assertEqual(self.expense(1,10000).status_code,302)
        self.assertEqual(self.income(1,100000).status_code,302)
        self.owner.post("/vi/",{"loai_form":"ngan_sach","han_muc":80000})
        self.assertEqual(NganSachThang.objects.get(vi=self.wallet).han_muc,80000)
        self.owner.post("/vi/xoa-thanh-vien/",{"member_id":self.users[0].pk})
        self.assertTrue(self.wallet.thanh_vien.filter(pk=self.users[0].pk).exists())
        self.owner.post("/vi/xoa-thanh-vien/",{"member_id":self.users[1].pk})
        self.assertFalse(self.wallet.thanh_vien.filter(pk=self.users[1].pk).exists())
        self.assertEqual(member.post("/vi/chon/",{"wallet_id":self.wallet.pk}).status_code,404)
        self.assertNotContains(member.get("/vi/"),"Chi 1")
        self.expense(1,100000) # stale wallet id must not write into fallback wallet
        self.assertEqual(KhoanChi.objects.count(),1)
        self.assertEqual(KhoanThu.objects.count(),1)
        member.post("/vi/tham-gia/",{"ma":self.code})
        self.assertFalse(self.wallet.thanh_vien.filter(pk=self.users[1].pk).exists())
        self.assertContains(self.owner.get("/vi/"),"Đã rời ví")
        self.assertContains(self.owner.get("/vi/"),"Chi 1")

    def test_invalid_income_and_expired_invite(self):
        self.assertTrue(self.income(2,0).context["form_thu"].errors)
        self.assertFalse(KhoanThu.objects.exists())
        outsider=get_user_model().objects.create_user(username="outside")
        new_wallet(outsider,"Rieng")
        c=Client(); c.force_login(outsider)
        ViGiaDinh.objects.filter(pk=self.wallet.pk).update(ma_moi_han=timezone.now()-timedelta(seconds=1))
        c.post("/vi/tham-gia/",{"ma":self.code})
        self.assertFalse(self.wallet.thanh_vien.filter(pk=outsider.pk).exists())
        self.assertNotContains(c.get("/vi/"),"Gia dinh V3")


from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

class LegacyMigrationTest(TransactionTestCase):
    def test_old_expense_preserved_and_owner_backfilled(self):
        before = ("expenses", "0008_khoanchi_gio_chi_khoanchi_luu_luc")
        executor = MigrationExecutor(connection)
        after = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate([before])
            old = executor.loader.project_state([before]).apps
            User = old.get_model("auth", "User")
            Wallet = old.get_model("expenses", "ViGiaDinh")
            Expense = old.get_model("expenses", "KhoanChi")
            first = User.objects.create(username="old_owner")
            second = User.objects.create(username="old_member")
            wallet = Wallet.objects.create(ten="Ví cũ")
            wallet.thanh_vien.add(first)
            wallet.thanh_vien.add(second)
            expense = Expense.objects.create(vi=wallet, mo_ta="Dữ liệu V2",
                so_tien=123000, ngay_chi=timezone.localdate(), danh_muc="an_uong")
            MigrationExecutor(connection).migrate(after)
            self.assertEqual(ViGiaDinh.objects.get(pk=wallet.pk).chu_vi_id, first.pk)
            row = KhoanChi.objects.get(pk=expense.pk)
            self.assertEqual(row.so_tien, 123000)
            self.assertIsNone(row.nguoi_tao_id)
            self.assertEqual(row.vi.thanh_vien.count(), 2)
        finally:
            MigrationExecutor(connection).migrate(after)
