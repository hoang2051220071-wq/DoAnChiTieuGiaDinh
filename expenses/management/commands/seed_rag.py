from django.core.management.base import BaseCommand
from expenses.models import TaiLieuRAG
from expenses.v4_ai import index_document
DOCS=[
("Lập ngân sách gia đình","Tài liệu hướng dẫn nội bộ Sổ Nhà – mẫu demo","Ngân sách là hạn mức chi tiêu đặt trước cho một khoảng thời gian. Lập danh sách các khoản thiết yếu, theo dõi thu nhập và chi phí thực tế, phân bổ hạn mức phù hợp cho từng danh mục như ăn uống, điện nước và đi lại. Khi tổng chi gần 80% hạn mức, hãy xem lại các khoản chưa cần thiết. Khi đạt 100%, rà soát ngân sách. Không coi hạn mức là số dư tài khoản ngân hàng."),
("Mục tiêu tiết kiệm","Tài liệu hướng dẫn nội bộ Sổ Nhà – mẫu demo","Mục tiêu tiết kiệm nên có tên, số tiền cần đạt, thời hạn và số tiền đã đóng góp. Theo dõi tiến độ bằng tổng số tiền đã dành riêng chia cho số tiền mục tiêu nhân 100%. Ưu tiên nhu cầu thiết yếu và điều chỉnh mục tiêu theo khả năng. Sổ Nhà chỉ ghi nhận đóng góp, không chuyển tiền vào tài khoản thực."),
("Ghi chép và bảo vệ thông tin","Tài liệu hướng dẫn nội bộ Sổ Nhà – mẫu demo","Mỗi giao dịch nên ghi mô tả, ngày, số tiền và danh mục. Kiểm tra lại thông tin đọc từ hóa đơn hoặc SMS trước khi lưu. Không chia sẻ mật khẩu, OTP, số thẻ ngân hàng hay mã mời gia đình cho người không đáng tin. Báo cáo thu chi là số liệu đã ghi nhận trong ứng dụng, không phải số dư ngân hàng."),
]
class Command(BaseCommand):
    help="Tạo ba tài liệu hướng dẫn tự soạn, không phải tư vấn đầu tư."
    def handle(self,*a,**kw):
        for title,source,content in DOCS:
            obj,_=TaiLieuRAG.objects.get_or_create(tieu_de=title,defaults={"nguon":source,"noi_dung":content,"duyet":True})
            index_document(obj)
        self.stdout.write(self.style.SUCCESS("Đã chuẩn bị kho kiến thức demo."))
