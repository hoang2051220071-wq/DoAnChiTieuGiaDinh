import logging, os
from celery import shared_task
from django.conf import settings
from .models import DoanTaiLieu
from .provider import embed
logger=logging.getLogger(__name__)

@shared_task(bind=True, autoretry_for=(OSError,), retry_backoff=True, max_retries=2)
def embed_document(self, doc_id):
    # Task receives only ID. Query only approved common documents.
    if not settings.RAG_EMBEDDING_ENABLED or not os.getenv("OPENAI_API_KEY"):
        return {"status":"disabled"}
    chunks=DoanTaiLieu.objects.filter(tai_lieu_id=doc_id,tai_lieu__duyet=True).exclude(embedding_model=settings.OPENAI_EMBEDDING_MODEL)
    count=0
    for chunk in chunks.iterator():
        vector=embed(chunk.noi_dung)
        count+=DoanTaiLieu.objects.filter(pk=chunk.pk,noi_dung=chunk.noi_dung,tai_lieu__duyet=True).update(embedding=vector,embedding_model=settings.OPENAI_EMBEDDING_MODEL)
    return {"status":"ok","chunks":count}

def enqueue_embedding(doc_id):
    if not settings.RAG_EMBEDDING_ENABLED or not os.getenv("OPENAI_API_KEY"):
        return
    try:
        embed_document.delay(doc_id)
    except Exception:
        logger.warning("RAG embedding not queued; run embed_rag after checking configuration.")

@shared_task
def prepare_import(batch_id):
    from django.db import transaction
    from .models import LoNhapGiaoDich,ViGiaDinh
    from .imports import prepare_rows
    with transaction.atomic():
        batch=LoNhapGiaoDich.objects.filter(pk=batch_id,trang_thai="queued").first()
        if not batch:return
        vi=ViGiaDinh.objects.select_for_update().filter(pk=batch.vi_id).first()
        batch=LoNhapGiaoDich.objects.select_for_update().filter(pk=batch_id,trang_thai="queued").first()
        if not vi or not batch:return
        if not vi.thanh_vien.filter(pk=batch.user_id,is_active=True).exists():
            batch.rows=[];batch.trang_thai="failed"
        else:
            try:
                batch.rows=prepare_rows(vi,batch.rows);batch.trang_thai="ready"
            except Exception:
                batch.rows=[];batch.trang_thai="failed"
        batch.save(update_fields=["rows","trang_thai"])

def enqueue_import(batch_id):
    from .models import LoNhapGiaoDich
    try: prepare_import.delay(batch_id)
    except Exception:
        LoNhapGiaoDich.objects.filter(pk=batch_id,trang_thai="queued").update(trang_thai="failed",rows=[])
