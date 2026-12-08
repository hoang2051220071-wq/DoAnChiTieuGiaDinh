import hashlib
import secrets
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.utils import timezone
from .models import ViGiaDinh, LoiMoiVi


def current_wallet(request):
    wallets = ViGiaDinh.objects.filter(thanh_vien=request.user).order_by("pk")
    return wallets.filter(pk=request.session.get("wallet_id")).first() or wallets.first()


def back():
    return redirect(reverse("home") + "#vi-gia-dinh")


def new_wallet(user, name):
    with transaction.atomic():
        wallet = ViGiaDinh.objects.create(ten=name, chu_vi=user)
        wallet.thanh_vien.add(user)
    return wallet


def owner_wallet(request):
    """Called inside a transaction: serialize invite, budget and membership changes."""
    current = current_wallet(request)
    if current is None:
        raise PermissionDenied()
    vi = ViGiaDinh.objects.select_for_update().get(pk=current.pk)
    if (vi.chu_vi_id != request.user.pk or
            not vi.thanh_vien.filter(pk=request.user.pk).exists() or
            (request.POST.get("wallet_id") and request.POST["wallet_id"] != str(vi.pk))):
        raise PermissionDenied()
    return vi


@login_required
@require_POST
def select_wallet(request):
    wallet_id = request.POST.get("wallet_id", "")
    if not wallet_id.isascii() or not wallet_id.isdigit() or len(wallet_id) > 18:
        messages.error(request, "Mã ví không hợp lệ.")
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
    vi = new_wallet(request.user, name)
    request.session["wallet_id"] = vi.pk
    messages.success(request, "Đã tạo ví mới.")
    return back()


def invite_hash(code):
    return hashlib.sha256(code.encode("ascii")).hexdigest()


@login_required
@require_POST
@transaction.atomic
def generate_invite(request):
    vi = owner_wallet(request)
    code = secrets.token_hex(8).upper()
    vi.loi_moi.filter(thu_hoi_luc__isnull=True).update(thu_hoi_luc=timezone.now())
    vi.ma_moi_hash = invite_hash(code)
    vi.ma_moi_han = timezone.now() + timedelta(hours=24)
    vi.save(update_fields=["ma_moi_hash", "ma_moi_han"])
    LoiMoiVi.objects.create(vi=vi,nguoi_tao=request.user,code_hash=vi.ma_moi_hash,het_han=vi.ma_moi_han)
    request.session["invite"] = code
    request.session["invite_wallet"] = vi.pk
    return back()


@login_required
@require_POST
@transaction.atomic
def join_wallet(request):
    code = "".join(request.POST.get("ma", "").split()).replace("-", "").upper()
    if len(code) != 16 or any(c not in "0123456789ABCDEF" for c in code):
        vi = None
    else:
        vi = ViGiaDinh.objects.select_for_update().filter(
            ma_moi_hash=invite_hash(code), ma_moi_han__gt=timezone.now()
        ).first()
    if vi is not None and not vi.loi_moi.filter(code_hash=invite_hash(code),het_han__gt=timezone.now(),thu_hoi_luc__isnull=True).exists():
        vi=None
    if vi is None or not vi.chu_vi_id or not vi.thanh_vien.filter(pk=vi.chu_vi_id).exists():
        messages.error(request, "Mã mời không hợp lệ hoặc đã hết hạn. Hãy xin mã mới từ chủ ví.")
        return back()
    vi.thanh_vien.add(request.user)
    request.session["wallet_id"] = vi.pk
    messages.success(request, "Đã tham gia ví chung.")
    return back()


@login_required
@require_POST
@transaction.atomic
def remove_member(request):
    vi = owner_wallet(request)
    member_id = request.POST.get("member_id", "")
    if not member_id.isascii() or not member_id.isdigit() or len(member_id) > 18:
        raise PermissionDenied()
    member_id = int(member_id)
    if member_id == vi.chu_vi_id:
        messages.error(request, "Không thể xóa chủ ví.")
    elif vi.thanh_vien.filter(pk=member_id).exists():
        vi.thanh_vien.remove(member_id)
        vi.loi_moi.filter(thu_hoi_luc__isnull=True).update(thu_hoi_luc=timezone.now())
        vi.ma_moi_hash = None
        vi.ma_moi_han = None
        vi.save(update_fields=["ma_moi_hash", "ma_moi_han"])
        request.session.pop("invite", None)
        messages.success(request, "Đã xóa thành viên và vô hiệu hóa mã mời cũ. Giao dịch cũ vẫn được giữ.")
    return back()
