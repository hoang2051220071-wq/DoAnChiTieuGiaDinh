from unittest import TestCase

from .doc_sms import lay_so_tien_chi, lay_mo_ta_chi, lay_ngay_chi


class KiemThuDocSMS(TestCase):
    def test_ghi_no_khong_co_dau_tru(self):
        sms = "Tai khoan ghi no: 85.000 VND. So du: 1.915.000 VND"
        self.assertEqual(lay_so_tien_chi(sms), 85000)
    def test_doc_dung_khoan_chi(self):
        sms = (
            "TK 1234. Ngay: 25/11/2026. GD: -50,000 VND. "
            "ND: đổ xăng. So du: 2,350,000 VND"
        )
        self.assertEqual(lay_so_tien_chi(sms), 50000)
        self.assertEqual(lay_mo_ta_chi(sms), "đổ xăng")
        self.assertEqual(lay_ngay_chi(sms), "2026-11-25")

    def test_tien_vao(self):
        sms = "GD: +500,000 VND. ND: nhận tiền. So du: 2,850,000 VND"
        self.assertIsNone(lay_so_tien_chi(sms))

    def test_so_tien_dung_dau_cham(self):
        sms = "GD: -125.000 VNĐ. ND: mua thuốc"
        self.assertEqual(lay_so_tien_chi(sms), 125000)

    def test_ngay_khong_hop_le(self):
        sms = "Ngay: 31/02/2026. GD: -35,000 VND"
        self.assertIsNone(lay_ngay_chi(sms))