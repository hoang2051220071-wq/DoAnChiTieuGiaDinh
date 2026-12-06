from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.shortcuts import redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.urls import reverse
from .models import ViGiaDinh

SALT = "so-nha.wallet.invite.v1"

def current_wallet(request):
    wallets = ViGiaDinh.objects.filter(thanh_vien=request.user).order_by("pk")
    return wallets.filter(pk=request.session.get("wallet_id")).first() or wallets.first()

def back():
    return redirect(reverse("home") + "#vi-gia-dinh")

@login_required
@require_POST
def select_wallet(request):
    wallet_id = request.POST.get("wallet_id", "")
    if not wallet_id.isdigit() or len(wallet_id)>18:
        messages.error(request,"Mã ví không hợp lệ.")
        return back()
    vi = get_object_or_404(ViGiaDinh, pk=int(wallet_id), thanh_vien=request.user)
    request.session["wallet_id"] = vi.pk
    return redirect("home")

@login_required
@require_POST
def create_wallet(request):
    name = request.POST.get("ten", "").strip()
    if not 1 <= len(name) <= 100:
        messages.error(request, "Tên ví cần từ 1 đến 100 ký tự.")
        return back()
    vi = ViGiaDinh.objects.create(ten=name)
    vi.thanh_vien.add(request.user)
    request.session["wallet_id"] = vi.pk
    messages.success(request, "Đã tạo ví mới.")
    return back()

@login_required
@require_POST
def generate_invite(request):
    vi = current_wallet(request)
    if vi is None:
        return back()
    # Tất cả thành viên hiện tại được quyền mời; mã có hạn 24h.
    request.session["invite"] = signing.dumps({"vi": vi.pk, "by": request.user.pk}, salt=SALT)
    return back()

@login_required
@require_POST
def join_wallet(request):
    try:
        payload = signing.loads(request.POST.get("ma", "").strip()[:1000], salt=SALT, max_age=86400)
        vi = ViGiaDinh.objects.filter(pk=payload["vi"], thanh_vien=payload["by"]).first()
        if vi is None:
            raise signing.BadSignature()
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        messages.error(request, "Mã mời không hợp lệ hoặc đã hết hạn.")
        return back()
    vi.thanh_vien.add(request.user)
    request.session["wallet_id"] = vi.pk
    messages.success(request, "Đã tham gia ví chung. Bạn có thể chuyển lại ví cá nhân bất cứ lúc nào.")
    return back()
