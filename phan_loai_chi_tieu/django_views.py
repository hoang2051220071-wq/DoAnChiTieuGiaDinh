from time import perf_counter
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from expenses.wallets import current_wallet
from expenses.v4_ai import classify, log
from .mo_hinh import chuan_hoa

@login_required
@require_POST
def goi_y_ai(request):
    desc=request.POST.get("mo_ta","").strip()
    vi=current_wallet(request)
    if not vi or (request.POST.get("wallet_id") and request.POST["wallet_id"]!=str(vi.pk)):
        return JsonResponse({"loi":"Không có quyền truy cập ví."},status=403)
    if not 1<=len(desc)<=200: return JsonResponse({"loi":"Nhập mô tả từ 1 đến 200 ký tự."},status=400)
    start=perf_counter()
    try:
        result=classify(vi,desc)
        request.session["v4_suggestion"]={"vi":vi.pk,"text":chuan_hoa(desc),"result":result}
        log(vi,request.user,"classify",start,"uncertain" if result["needs_confirmation"] else "ok")
        return JsonResponse(result)
    except Exception:
        log(vi,request.user,"classify",start,"error")
        return JsonResponse({"loi":"Chưa thể phân loại; hãy chọn danh mục thủ công."},status=503)
