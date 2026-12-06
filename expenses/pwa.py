from pathlib import Path
from django.http import HttpResponse
from django.views.decorators.http import require_GET

@require_GET
def service_worker(request):
    source = Path(__file__).parent / "static/expenses/js/sw.js"
    response = HttpResponse(source.read_text(encoding="utf-8"), content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    response["Service-Worker-Allowed"] = "/"
    return response
