from datetime import timedelta
from django.utils import timezone
from django.core.management.base import BaseCommand
from expenses.models import LoNhapGiaoDich

class Command(BaseCommand):
    help="Xóa lô nhập đã hết hạn 24 giờ; không xóa giao dịch đã lưu."
    def handle(self,*args,**kwargs):
        count,_=LoNhapGiaoDich.objects.filter(tao_luc__lt=timezone.now()-timedelta(hours=24)).delete()
        self.stdout.write(f"Đã xóa {count} lô hết hạn.")
