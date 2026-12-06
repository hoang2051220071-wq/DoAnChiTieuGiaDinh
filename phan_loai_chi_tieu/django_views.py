from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .mo_hinh import du_doan


@login_required
@require_POST
def goi_y_ai(request):
    mo_ta = request.POST.get("mo_ta", "").strip()
    if not 1 <= len(mo_ta) <= 200:
        return JsonResponse({"loi": "Nhập mô tả từ 1 đến 200 ký tự."}, status=400)
    try:
        return JsonResponse({"danh_muc": du_doan(mo_ta)})
    except ValueError as exc:
        return JsonResponse({"loi": str(exc)}, status=400)
