from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from expenses.models import TaiLieuRAG
from expenses.tasks import embed_document
import os

class Command(BaseCommand):
    help="Nạp embedding cho tài liệu RAG đã duyệt; yêu cầu key và opt-in cấu hình."
    def handle(self,*args,**opts):
        if not settings.RAG_EMBEDDING_ENABLED or not os.getenv("OPENAI_API_KEY"):
            raise CommandError("Cần RAG_EMBEDDING_ENABLED=1 và OPENAI_API_KEY.")
        for doc_id in TaiLieuRAG.objects.filter(duyet=True).values_list("pk",flat=True):
            result=embed_document.apply(args=[doc_id],throw=True).get()
            self.stdout.write(f"Tài liệu {doc_id}: {result}")
