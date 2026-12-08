"""Import file preview; no write until explicit confirmation. CSV/XLSX max 200 rows."""
import csv, io, zipfile
from datetime import date, datetime, timedelta
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404,redirect,render
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import LoNhapGiaoDich,KhoanChi,KhoanThu,ViGiaDinh,QuyTacDanhMuc
from phan_loai_chi_tieu.mo_hinh import chuan_hoa
from .forms import KhoanChiForm,KhoanThuForm
from .v4_views import category_choices
from .v4_ai import classify

HEADERS=["loai","mo_ta","so_tien","ngay","danh_muc"]
MAX_ROWS=200

def parse_file(upload):
    if upload.size>1024*1024: raise ValueError("Tệp tối đa 1 MB.")
    content=upload.read()
    if upload.name.lower().endswith(".csv"):
        reader=csv.reader(io.StringIO(content.decode("utf-8-sig")))
        rows=list(reader)
    elif upload.name.lower().endswith(".xlsx"):
        import openpyxl
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            if sum(i.file_size for i in z.infolist())>8*1024*1024: raise ValueError("Tệp Excel giải nén quá lớn.")
        wb=openpyxl.load_workbook(io.BytesIO(content),read_only=True,data_only=False)
        try:
            sheet=wb.active
            if sheet.max_row and sheet.max_row>MAX_ROWS+1 or sheet.max_column and sheet.max_column>5: raise ValueError("Tệp tối đa 200 dòng, 5 cột.")
            rows=list(sheet.iter_rows(min_row=1,max_row=min(sheet.max_row or MAX_ROWS+2,MAX_ROWS+2),min_col=1,max_col=5,values_only=True))
        finally: wb.close()
    else: raise ValueError("Chỉ hỗ trợ CSV UTF-8 và XLSX.")
    if not rows or list(rows[0])!=HEADERS: raise ValueError("Cột phải đúng mẫu: "+",".join(HEADERS))
    if not 1<=len(rows)-1<=MAX_ROWS: raise ValueError("Cần từ 1 đến 200 giao dịch.")
    output=[]
    for i,row in enumerate(rows[1:],2):
        if len(row)!=5:
            output.append({"line":i,"error":"Thiếu/thừa cột."});continue
        kind,desc,amount,day,cat=row
        if isinstance(day,datetime):day=day.date()
        if isinstance(day,date):day=day.isoformat()
        output.append({"line":i,"loai":str(kind or "").strip(),"mo_ta":str(desc or "").strip(),
                       "so_tien":str(amount or "").strip(),"ngay":str(day or "").strip(),"danh_muc":str(cat or "").strip()})
    return output

def validate_row(vi,row,code):
    kind=row.get("loai")
    if kind not in ("chi","thu"): return None,"Loại phải là thu hoặc chi."
    if code not in dict(category_choices(vi,kind)): return None,"Danh mục không hợp lệ; hãy chọn lại."
    form=(KhoanChiForm if kind=="chi" else KhoanThuForm)({
        "mo_ta":row.get("mo_ta"),"so_tien":row.get("so_tien"),"ngay_"+kind:row.get("ngay"),
        "danh_muc":"khac" if code.startswith("r:") else code,"danh_muc_rieng":code[2:] if code.startswith("r:") else ""},wallet=vi)
    if not form.is_valid():
        return None,"; ".join(str(x) for errors in form.errors.values() for x in errors)
    return form,""

def prepare_rows(vi,rows):
    for row in rows:
        if row.get("error"):continue
        kind=row["loai"]
        if kind not in ("chi","thu"):
            row["error"]="Loại phải là thu hoặc chi.";continue
        # Validate non-category fields before classification.
        fallback=row["danh_muc"] or "khac"
        form,error=validate_row(vi,row,fallback)
        if error:
            row["error"]=error;continue
        if not row["danh_muc"] and kind=="chi":
            try:
                proposal=classify(vi,row["mo_ta"])
                row["proposal"]=proposal
                if not proposal["needs_confirmation"]:
                    row["danh_muc"]=("r:"+str(proposal["custom_id"])) if proposal.get("custom_id") else proposal["danh_muc"]
            except Exception:pass
        # Thu trống hoặc chi thấp confidence: không tự chọn, cần xác nhận.
    return rows

class UploadForm(forms.Form):
    file=forms.FileField(label="Tệp CSV / Excel")

@login_required
def template_download(request):
    response=HttpResponse("\ufeff"+",".join(HEADERS)+"\nchi,Mua sua,50000,2026-12-08,an_uong\nthu,Luong,12000000,2026-12-08,luong\n",content_type="text/csv; charset=utf-8")
    response["Content-Disposition"]='attachment; filename="so_nha_mau_nhap.csv"'
    return response

@login_required
def import_page(request,pk):
    vi=get_object_or_404(ViGiaDinh,pk=pk,thanh_vien=request.user)
    form=UploadForm(request.POST or None,request.FILES or None)
    if request.method=="POST" and form.is_valid():
        try: rows=parse_file(form.cleaned_data["file"])
        except Exception:
            form.add_error("file","Tệp không hợp lệ. Kiểm tra định dạng, kích thước và tiêu đề cột.")
        else:
            from .tasks import enqueue_import
            with transaction.atomic():
                # Serialize membership changes before storing personal file.
                vi=get_object_or_404(ViGiaDinh.objects.select_for_update(of=("self",)),pk=pk,thanh_vien=request.user)
                LoNhapGiaoDich.objects.filter(user=request.user,tao_luc__lt=timezone.now()-timedelta(hours=24)).delete()
                batch=LoNhapGiaoDich.objects.create(vi=vi,user=request.user,rows=rows)
                transaction.on_commit(lambda: enqueue_import(batch.pk))
            return redirect("import_preview",pk,batch.pk)
    return render(request,"expenses/import.html",{"vi":vi,"form":form})

@login_required
def import_preview(request,pk,item):
    vi=get_object_or_404(ViGiaDinh,pk=pk,thanh_vien=request.user)
    batch=get_object_or_404(LoNhapGiaoDich,pk=item,vi=vi,user=request.user,tao_luc__gte=timezone.now()-timedelta(hours=24))
    rows=[dict(r,choices=category_choices(vi,r["loai"]) if r.get("loai") in ("thu","chi") else []) for r in batch.rows]
    return render(request,"expenses/import.html",{"vi":vi,"batch":batch,"rows":rows,"has_errors":any(r.get("error") for r in rows)})

@login_required
@require_POST
@transaction.atomic
def import_confirm(request,pk,item):
    vi=get_object_or_404(ViGiaDinh.objects.select_for_update(of=("self",)),pk=pk,thanh_vien=request.user)
    batch=get_object_or_404(LoNhapGiaoDich.objects.select_for_update(),pk=item,vi=vi,user=request.user,tao_luc__gte=timezone.now()-timedelta(hours=24))
    if batch.trang_thai!="ready": return HttpResponse("Lô không còn chờ xác nhận.",status=409)
    forms_to_save=[]
    for row in batch.rows:
        if row.get("error"):
            messages.error(request,"Tệp có dòng lỗi. Vui lòng sửa tệp và tải lại.")
            return redirect("import_preview",pk,item)
        code=request.POST.get("category_"+str(row["line"]),"")
        form,error=validate_row(vi,row,code)
        if error:
            messages.error(request,f"Dòng {row['line']}: {error}")
            return redirect("import_preview",pk,item)
        forms_to_save.append((form,row,code))
    for form,row,code in forms_to_save:
        obj=form.save(commit=False);obj.vi=vi;obj.nguoi_tao=request.user
        p=row.get("proposal")
        if p and row["loai"]=="chi":
            proposed="r:"+str(p["custom_id"]) if p.get("custom_id") else p["danh_muc"]
            obj.ai_nhan_de_xuat=proposed;obj.ai_confidence=p["confidence"]
            obj.nguon_phan_loai=p["source"] if code==proposed and not p["needs_confirmation"] else "manual"
            if code!=proposed or p["needs_confirmation"]:
                key=chuan_hoa(obj.mo_ta)
                if key: QuyTacDanhMuc.objects.update_or_create(vi=vi,mo_ta_chuan=key,defaults={"ma":code,"danh_muc_rieng":obj.danh_muc_rieng,"nguoi_xac_nhan":request.user})
        obj.save()
    batch.rows=[];batch.trang_thai="saved";batch.save(update_fields=["rows","trang_thai"])
    messages.success(request,f"Đã nhập {len(forms_to_save)} giao dịch.")
    return redirect("home")
