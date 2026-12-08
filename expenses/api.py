"""DRF read/write API, using the exact same wallet permissions and forms as UI."""
from datetime import timedelta
from time import perf_counter
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError, Throttled
from rest_framework.response import Response
from .models import KhoanChi,KhoanThu,ViGiaDinh,PhienChat,NhatKyAI
from .forms import KhoanChiForm,KhoanThuForm
from .v4_ai import classify, chat_answer, add_chat_pair, log, apply_feedback, choice_code
from .assistant import execute
from .v4_views import get_entry
from phan_loai_chi_tieu.mo_hinh import chuan_hoa
from .models import QuyTacDanhMuc

def scope(request,pk,lock=False):
    qs=ViGiaDinh.objects
    if lock: qs=qs.select_for_update(of=("self",))
    return get_object_or_404(qs,pk=pk,thanh_vien=request.user)

def model_for(kind):
    if kind not in ("chi","thu"):
        raise ValidationError("Loại giao dịch không hợp lệ.")
    return KhoanChi if kind=="chi" else KhoanThu

def row_json(row,kind):
    return {"id":row.pk,"loai":kind,"mo_ta":row.mo_ta,"so_tien":row.so_tien,
            "ngay":getattr(row,"ngay_"+kind).isoformat(),"danh_muc":choice_code(row),
            "ten_danh_muc":row.ten_danh_muc,"nguoi_tao_id":row.nguoi_tao_id}

class EntryInput(serializers.Serializer):
    mo_ta=serializers.CharField(max_length=200)
    so_tien=serializers.IntegerField(min_value=1,max_value=10**15)
    ngay=serializers.DateField()
    danh_muc=serializers.CharField(max_length=40)

def save_entry(request,vi,kind,instance=None):
    data=EntryInput(data=request.data);data.is_valid(raise_exception=True)
    values=data.validated_data;code=values["danh_muc"]
    if code.startswith("r:") and not code[2:].isdigit():
        raise ValidationError("Danh mục không hợp lệ.")
    form_cls=KhoanChiForm if kind=="chi" else KhoanThuForm
    form=form_cls({"mo_ta":values["mo_ta"],"so_tien":values["so_tien"],"ngay_"+kind:values["ngay"],"danh_muc":"khac" if code.startswith("r:") else code,"danh_muc_rieng":code[2:] if code.startswith("r:") else ""},wallet=vi,instance=instance)
    if not form.is_valid(): raise ValidationError(form.errors.get_json_data())
    row=form.save(commit=False)
    if instance is None:
        row.vi=vi;row.nguoi_tao=request.user
        if kind=="chi": apply_feedback(request,vi,row)
    elif kind=="chi" and row.ai_nhan_de_xuat and choice_code(row)!=row.ai_nhan_de_xuat:
        row.nguon_phan_loai="manual"
        norm=chuan_hoa(row.mo_ta)
        if norm: QuyTacDanhMuc.objects.update_or_create(vi=vi,mo_ta_chuan=norm,defaults={"ma":choice_code(row),"danh_muc_rieng":row.danh_muc_rieng,"nguoi_xac_nhan":request.user})
    row.save()
    return row

@api_view(["GET","POST"])
@transaction.atomic
def transactions(request,pk):
    vi=scope(request,pk,request.method=="POST")
    if request.method=="POST":
        kind=request.data.get("loai")
        model_for(kind)
        return Response(row_json(save_entry(request,vi,kind),kind),status=201)
    result=[]
    kind_filter=request.query_params.get("loai","")
    keyword=request.query_params.get("q","")[:100]
    if kind_filter and kind_filter not in ("chi","thu"): raise ValidationError("Loại không hợp lệ")
    for kind in ("chi","thu"):
        if kind_filter and kind!=kind_filter: continue
        qs=model_for(kind).objects.filter(vi=vi,mo_ta__icontains=keyword)
        result.extend(row_json(r,kind) for r in qs.select_related("danh_muc_rieng").order_by("-ngay_"+kind,"-pk")[:50])
    return Response(sorted(result,key=lambda r:(r["ngay"],r["id"]),reverse=True)[:50])

@api_view(["GET","PUT","DELETE"])
@transaction.atomic
def detail(request,pk,kind,item):
    vi=scope(request,pk,request.method!="GET")
    model=model_for(kind)
    row=get_object_or_404(model,vi=vi,pk=item)
    if request.method=="GET": return Response(row_json(row,kind))
    if vi.chu_vi_id!=request.user.pk and row.nguoi_tao_id!=request.user.pk:
        raise PermissionDenied("Chỉ chủ ví hoặc người ghi được sửa/xóa.")
    if request.method=="DELETE":
        row.delete()
        return Response(status=204)
    return Response(row_json(save_entry(request,vi,kind,row),kind))

class Description(serializers.Serializer):
    mo_ta=serializers.CharField(max_length=200)

@api_view(["POST"])
@transaction.atomic
def classify_api(request,pk):
    vi=scope(request,pk,True);data=Description(data=request.data);data.is_valid(raise_exception=True)
    start=perf_counter();desc=data.validated_data["mo_ta"]
    try:
        result=classify(vi,desc)
    except Exception:
        log(vi,request.user,"classify",start,"error")
        return Response({"error":"Không phân loại được; chọn danh mục thủ công."},status=503)
    request.session["v4_suggestion"]={"vi":vi.pk,"text":chuan_hoa(desc),"result":result}
    log(vi,request.user,"classify",start,"ok")
    return Response(result)

class Period(serializers.Serializer):
    start=serializers.DateField()
    end=serializers.DateField()
    def validate(self,data):
        if data["end"]<data["start"] or (data["end"]-data["start"]).days>366: raise serializers.ValidationError("Khoảng thời gian không hợp lệ.")
        return data

@api_view(["GET"])
def summary(request,pk):
    vi=scope(request,pk)
    p=Period(data={"start":request.query_params.get("from"),"end":request.query_params.get("to")});p.is_valid(raise_exception=True)
    a,b=p.validated_data["start"],p.validated_data["end"]
    chi=vi.khoan_chi.filter(ngay_chi__range=(a,b)).aggregate(t=Sum("so_tien",default=0))["t"]
    thu=vi.khoan_thu.filter(ngay_thu__range=(a,b)).aggregate(t=Sum("so_tien",default=0))["t"]
    return Response({"from":a,"to":b,"tong_thu":thu,"tong_chi":chi,"chenh_lech":thu-chi})

class ChatInput(serializers.Serializer):
    cau_hoi=serializers.CharField(max_length=400)
    knowledge=serializers.BooleanField(default=False)
    llm=serializers.BooleanField(default=False)

@api_view(["GET","POST"])
@transaction.atomic
def chat_api(request,pk):
    vi=scope(request,pk,request.method=="POST")
    sessions=PhienChat.objects.filter(vi=vi,user=request.user)
    if request.method=="GET": return Response(list(sessions.order_by("-pk").values("id","tieu_de","tao_luc")[:100]))
    thread=PhienChat.objects.create(vi=vi,user=request.user,tieu_de="Trò chuyện mới")
    return Response({"id":thread.pk},status=201)

@api_view(["GET","POST","DELETE"])
@transaction.atomic
def chat_messages(request,pk,item):
    vi=scope(request,pk,request.method!="GET")
    thread=get_object_or_404(PhienChat,vi=vi,user=request.user,pk=item)
    if request.method=="GET":
        return Response(list(reversed(list(thread.tin_nhan.order_by("-pk").values("id","vai_tro","noi_dung","nguon","tao_luc")[:100]))))
    if request.method=="DELETE":
        thread.delete();return Response(status=204)
    inputs=ChatInput(data=request.data);inputs.is_valid(raise_exception=True);d=inputs.validated_data
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    if NhatKyAI.objects.filter(user=request.user,loai="chat",tao_luc__gte=timezone.now()-timedelta(hours=24)).count()>=50:
        raise Throttled(detail="Đã hết 50 câu hỏi trong 24 giờ.")
    started=perf_counter()
    try:
        result,mode=chat_answer(vi,d["cau_hoi"],d["knowledge"],d["llm"],list(thread.tin_nhan.order_by("-pk")[:6]));state="ok"
    except Exception:
        result,mode,state="Trợ lý chưa phản hồi được. Hãy thử lại.","error","error"
    add_chat_pair(thread,d["cau_hoi"],result,mode);log(vi,request.user,"chat",started,state)
    return Response({"tra_loi":result,"nguon":mode},status=201 if state=="ok" else 503)
