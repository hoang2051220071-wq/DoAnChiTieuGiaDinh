"""Kiểm thử cách đọc báo cáo AI; dữ liệu tạm không được đưa vào báo cáo thật."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .admin_ai import BO_TEST, DANH_MUC, bao_cao


class AIReportTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def write_csv(self, relative, headers, rows):
        path = self.base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            writer.writerows(rows)

    def test_missing_file(self):
        self.assertFalse(bao_cao(self.base, BO_TEST[0])["available"])

    def test_classification(self):
        test = [(f"mau {key} {i}", key) for key in DANH_MUC for i in range(50)]
        train = [(f"huan luyen {key}", key) for key in DANH_MUC]
        results = [(text, label, label if i % 10 else "") for i, (text, label) in enumerate(test)]
        self.write_csv("phan_loai_chi_tieu/huan_luyen.csv", ["mo_ta", "danh_muc"], train)
        self.write_csv("phan_loai_chi_tieu/giao_dich_kiem_thu_500.csv", ["mo_ta", "danh_muc"], test)
        self.write_csv(BO_TEST[0][2], ["mo_ta", "nhan_dung", "du_doan"], results)
        result = bao_cao(self.base, BO_TEST[0])
        self.assertEqual((result["correct"], result["total"], result["style"]), (450, 500, "pass"))
        self.assertEqual(len(result["details"]), 10)
        # Dữ liệu trùng huấn luyện không được tính là đạt mục tiêu.
        self.write_csv("phan_loai_chi_tieu/huan_luyen.csv", ["mo_ta", "danh_muc"], train + test[:1])
        self.assertEqual(bao_cao(self.base, BO_TEST[0])["style"], "pending")

    def test_amount(self):
        self.write_csv(BO_TEST[1][2], ["expected_amount", "actual_amount"],
                       [["38.000", "38000"], ["15000", ""], ["20000", "20001"]])
        report = bao_cao(self.base, BO_TEST[1])
        self.assertEqual((report["total"], report["correct"], report["style"]), (3, 1, "fail"))

    def test_generic_sms_flag_is_not_amount_metric(self):
        self.write_csv(BO_TEST[2][2], ["dung"], [[1], [1]])
        self.assertEqual(bao_cao(self.base, BO_TEST[2])["style"], "pending")

    def test_chatbot_threshold(self):
        self.write_csv(BO_TEST[3][2], ["dung"], [[1]] * 43 + [[0]] * 7)
        report = bao_cao(self.base, BO_TEST[3])
        self.assertEqual((report["accuracy"], report["style"]), (86, "pass"))

    def test_invalid_report(self):
        self.write_csv(BO_TEST[3][2], ["dung"], [["khong ro"]])
        self.assertFalse(bao_cao(self.base, BO_TEST[3])["available"])
