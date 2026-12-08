from time import perf_counter
from datetime import date,timedelta
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordResetView
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import transaction, IntegrityError
from django.db.models import Sum, Q
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import *
from .forms import KhoanChiForm, KhoanThuForm
from .v4_ai import budget_qs, chat_answer, add_chat_pair, log
from .assistant import llm_enabled
from .wallets import current_wallet
from phan_loai_chi_tieu.mo_hinh import chuan_hoa

def wallet(request,pk,owner=False):
    qs=ViGiaDinh.objects
    if request.method=="POST":
        qs=qs.select_for_update(of=("self",))
    vi=get_object_or_404(qs,pk=pk,thanh_vien=request.user)
    if owner and vi.chu_vi_id!=request.user.pk: raise PermissionDenied
    return vi

def show(request,vi,title,**ctx):
    return render(request,"expenses/v4_page.html",{"vi":vi,"title":title,"is_owner":vi.chu_vi_id==request.user.pk,**ctx})

def jump(name,vi,*args):
    return redirect(name,vi.pk,*args)

def bad(request,text):
    messages.error(request,text)

def category_choices(vi,kind):
    model=KhoanChi if kind=="chi" else KhoanThu
    return list(model._meta.get_field("danh_muc").choices)+[(f"r:{c.pk}",c.ten) for c in DanhMucRieng.objects.filter(vi=vi,loai=kind)]

def category_value(vi,kind,code):
    if code.startswith("r:"):
        c=get_object_or_404(DanhMucRieng,pk=code[2:] if code[2:].isdigit() else 0,vi=vi,loai=kind)
        return c
    if code not in dict(category_choices(vi,kind)): raise PermissionDenied
    return None

class CategoryForm(forms.Form):
    ten=forms.CharField(max_length=80,label="Tên danh mục")
    loai=forms.ChoiceField(choices=[("chi","Chi"),("thu","Thu")],label="Loại")
    def clean_ten(self):
        name=self.cleaned_data["ten"].strip()
        if not chuan_hoa(name): raise forms.ValidationError("Tên không hợp lệ.")
        return name

@login_required
@transaction.atomic
def categories(request,pk):
    vi=wallet(request,pk,request.method=="POST")
    form=CategoryForm(request.POST or None)
    if request.method=="POST" and form.is_valid():
        name,kind=form.cleaned_data["ten"],form.cleaned_data["loai"]
        norm=chuan_hoa(name)
        model=KhoanChi if kind=="chi" else KhoanThu
        if norm in {chuan_hoa(n) for _,n in model._meta.get_field("danh_muc").choices} or DanhMucRieng.objects.filter(vi=vi,loai=kind,ten_chuan=norm).exists():
            form.add_error("ten","Danh mục đã tồn tại.")
        else:
            DanhMucRieng.objects.create(vi=vi,ten=name,ten_chuan=norm,loai=kind)
            messages.success(request,"Đã thêm danh mục."); return jump("v4_categories",vi)
    return show(request,vi,"Danh mục gia đình",page="categories",form=form,categories=DanhMucRieng.objects.filter(vi=vi),fixed_chi=category_choices(vi,"chi"),fixed_thu=category_choices(vi,"thu"))

@login_required
@transaction.atomic
def category_edit(request,pk,item):
    vi=wallet(request,pk,True); c=get_object_or_404(DanhMucRieng,vi=vi,pk=item)
    form=CategoryForm(request.POST or None,initial={"ten":c.ten,"loai":c.loai})
    if request.method=="POST" and form.is_valid():
        name,kind=form.cleaned_data["ten"],form.cleaned_data["loai"]; norm=chuan_hoa(name)
        if kind!=c.loai: form.add_error("loai","Không được đổi loại danh mục đã tạo.")
        elif norm in {chuan_hoa(n) for _,n in (KhoanChi if kind=="chi" else KhoanThu)._meta.get_field("danh_muc").choices} or DanhMucRieng.objects.filter(vi=vi,loai=kind,ten_chuan=norm).exclude(pk=c.pk).exists(): form.add_error("ten","Danh mục đã tồn tại.")
        else:
            c.ten=name;c.ten_chuan=norm;c.save(update_fields=["ten","ten_chuan"])
            return jump("v4_categories",vi)
    return show(request,vi,"Sửa danh mục",page="form",form=form)

@login_required
@require_POST
@transaction.atomic
def category_delete(request,pk,item):
    vi=wallet(request,pk,True); c=get_object_or_404(DanhMucRieng,vi=vi,pk=item)
    try:
        with transaction.atomic(): c.delete()
        messages.success(request,"Đã xóa danh mục.")
    except ProtectedError: bad(request,"Không thể xóa danh mục đang có giao dịch hoặc ngân sách.")
    return jump("v4_categories",vi)

def get_entry(vi,kind,item,user):
    if kind not in ("chi","thu"): raise PermissionDenied
    model=KhoanChi if kind=="chi" else KhoanThu
    obj=get_object_or_404(model,vi=vi,pk=item)
    if vi.chu_vi_id!=user.pk and obj.nguoi_tao_id!=user.pk: raise PermissionDenied
    return obj

@login_required
@transaction.atomic
def entry_edit(request,pk,kind,item):
    vi=wallet(request,pk); obj=get_entry(vi,kind,item,request.user)
    form=(KhoanChiForm if kind=="chi" else KhoanThuForm)(request.POST or None,instance=obj,wallet=vi)
    if request.method=="POST" and form.is_valid():
        row=form.save(commit=False)
        if kind=="chi":
            from .v4_ai import choice_code
            if row.ai_nhan_de_xuat and choice_code(row)!=row.ai_nhan_de_xuat:
                row.nguon_phan_loai="manual"
                norm=chuan_hoa(row.mo_ta)
                if norm: QuyTacDanhMuc.objects.update_or_create(vi=vi,mo_ta_chuan=norm,defaults={"ma":choice_code(row),"danh_muc_rieng":row.danh_muc_rieng,"nguoi_xac_nhan":request.user})
        row.save()
        messages.success(request,"Đã cập nhật giao dịch và thống kê.")
        return redirect(reverse("home")+"#giao-dich")
    return show(request,vi,"Sửa giao dịch",page="form",form=form)

@login_required
@transaction.atomic
def entry_delete(request,pk,kind,item):
    vi=wallet(request,pk); obj=get_entry(vi,kind,item,request.user)
    if request.method=="POST":
        obj.delete();messages.success(request,"Đã xóa giao dịch.")
        return redirect(reverse("home")+"#giao-dich")
    return show(request,vi,"Xóa giao dịch",page="delete",obj=obj)

@login_required
@require_POST
@transaction.atomic
def leave_wallet(request,pk):
    vi=wallet(request,pk)
    if vi.chu_vi_id==request.user.pk: raise PermissionDenied("Chủ ví không thể tự rời.")
    vi.thanh_vien.remove(request.user)
    vi.loi_moi.filter(thu_hoi_luc__isnull=True).update(thu_hoi_luc=timezone.now())
    vi.ma_moi_hash=None;vi.ma_moi_han=None;vi.save(update_fields=["ma_moi_hash","ma_moi_han"])
    if request.session.get("wallet_id")==vi.pk: request.session.pop("wallet_id",None)
    messages.success(request,"Đã rời ví. Giao dịch cũ được giữ nguyên.")
    return redirect("home")

class BudgetForm(forms.Form):
    ma=forms.ChoiceField(label="Danh mục chi")
    nam=forms.IntegerField(min_value=2000,max_value=2100,label="Năm")
    thang=forms.IntegerField(min_value=1,max_value=12,label="Tháng")
    han_muc=forms.IntegerField(min_value=1,max_value=10**15,label="Hạn mức (VND)")
    def __init__(self,*a,vi,**kw):
        super().__init__(*a,**kw);self.fields["ma"].choices=category_choices(vi,"chi")

@login_required
@transaction.atomic
def budgets(request,pk):
    vi=wallet(request,pk,request.method=="POST"); today=timezone.localdate()
    form=BudgetForm(request.POST or None,vi=vi,initial={"nam":today.year,"thang":today.month})
    if request.method=="POST" and form.is_valid():
        data=form.cleaned_data;c=category_value(vi,"chi",data["ma"])
        NganSachDanhMuc.objects.update_or_create(vi=vi,ma=data["ma"],nam=data["nam"],thang=data["thang"],defaults={"han_muc":data["han_muc"],"danh_muc_rieng":c})
        return jump("v4_budgets",vi)
    rows=[]
    for b in NganSachDanhMuc.objects.filter(vi=vi).select_related("danh_muc_rieng").order_by("-nam","-thang","ma"):
        total=budget_qs(vi,b).aggregate(t=Sum("so_tien",default=0))["t"]
        status="Đạt/vượt 100%" if total>=b.han_muc else ("Cảnh báo 80%" if total*100>=80*b.han_muc else "Trong hạn mức")
        rows.append({"b":b,"name":dict(category_choices(vi,"chi")).get(b.ma,b.ma),"total":total,"percent":round(total*100/b.han_muc,1),"status":status})
    return show(request,vi,"Ngân sách theo danh mục",page="budgets",form=form,rows=rows)

class GoalForm(forms.ModelForm):
    so_tien_muc_tieu=forms.IntegerField(min_value=1,max_value=10**15,label="Số tiền mục tiêu")
    class Meta:
        model=MucTieuTietKiem
        fields=["ten","so_tien_muc_tieu","ngay_du_kien"]
        widgets={"ngay_du_kien":forms.DateInput(attrs={"type":"date"})}
        labels={"ten":"Tên mục tiêu","ngay_du_kien":"Ngày dự kiến"}

class ContributionForm(forms.Form):
    so_tien=forms.IntegerField(min_value=1,max_value=10**15,label="Số tiền đóng góp (VND)")

@login_required
@transaction.atomic
def goals(request,pk):
    vi=wallet(request,pk,request.method=="POST");form=GoalForm(request.POST or None)
    if request.method=="POST" and form.is_valid():
        g=form.save(commit=False);g.vi=vi;g.nguoi_tao=request.user;g.save()
        return jump("v4_goals",vi)
    rows=MucTieuTietKiem.objects.filter(vi=vi).annotate(total=Sum("dong_gop__so_tien",default=0)).order_by("pk")
    return show(request,vi,"Mục tiêu tiết kiệm",page="goals",form=form,goals=rows)

@login_required
@transaction.atomic
def contribute(request,pk,item):
    vi=wallet(request,pk,True);g=get_object_or_404(MucTieuTietKiem,vi=vi,pk=item);form=ContributionForm(request.POST or None)
    if request.method=="POST" and form.is_valid():
        DongGopTietKiem.objects.create(muc_tieu=g,nguoi_tao=request.user,so_tien=form.cleaned_data["so_tien"])
        return jump("v4_goals",vi)
    return show(request,vi,"Cập nhật tiến độ: "+g.ten,page="form",form=form)

@login_required
@transaction.atomic
def chat(request,pk,item=None):
    vi=wallet(request,pk); sessions=PhienChat.objects.filter(vi=vi,user=request.user).order_by("-pk")
    session=get_object_or_404(sessions,pk=item) if item else None
    if request.method=="POST":
        question=request.POST.get("cau_hoi","").strip()
        if not 1<=len(question)<=400:
            bad(request,"Câu hỏi từ 1–400 ký tự.")
        else:
            with transaction.atomic():
                # Serialize quota across wallets for this account.
                vi=wallet(request,pk)
                get_user_model().objects.select_for_update().get(pk=request.user.pk)
                if NhatKyAI.objects.filter(user=request.user,loai="chat",tao_luc__gte=timezone.now()-timedelta(hours=24)).count()>=50:
                    return HttpResponse("Đã hết 50 câu hỏi trong 24 giờ.",status=429)
                if session is None: session=PhienChat.objects.create(vi=vi,user=request.user,tieu_de=question[:100])
                start=perf_counter()
                try:
                    result,mode=chat_answer(vi,question,request.POST.get("knowledge")=="1",request.POST.get("llm")=="1",list(session.tin_nhan.order_by("-pk")[:6]))
                    status="ok"
                except Exception: result,mode,status="Trợ lý chưa phản hồi được. Hãy thử lại.","error","error"
                add_chat_pair(session,question,result,mode);log(vi,request.user,"chat",start,status)
                return jump("v4_chat_thread",vi,session.pk)
    return show(request,vi,"Trợ lý AI và lịch sử",page="chat",sessions=sessions,session=session,chat_messages=session.tin_nhan.order_by("pk") if session else [],llm_enabled=llm_enabled())

@login_required
@require_POST
@transaction.atomic
def chat_delete(request,pk,item):
    vi=wallet(request,pk);get_object_or_404(PhienChat,vi=vi,user=request.user,pk=item).delete()
    return jump("v4_chat",vi)

class ResetView(PasswordResetView):
    template_name="expenses/reset.html"
    email_template_name="expenses/reset_email.txt"
    subject_template_name="expenses/reset_subject.txt"
    success_url=reverse_lazy("password_reset_done")
    def post(self,request,*a,**kw):
        key="reset:"+request.META.get("REMOTE_ADDR","unknown")
        cache.add(key,0,300)
        try: count=cache.incr(key)
        except ValueError: count=1
        if count>5: return HttpResponse("Vui lòng chờ 5 phút rồi thử lại.",status=429)
        return super().post(request,*a,**kw)
