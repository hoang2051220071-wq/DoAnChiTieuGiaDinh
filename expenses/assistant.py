"""Trợ lý truy vấn có kiểm soát: chỉ cho phép thao tác đọc trên ví đã phân quyền."""
import json
import os
import re
import urllib.request
from calendar import monthrange
from datetime import date, timedelta
from django.db.models import Sum, Count, Max
from .models import NganSachThang
from .doc_sms import fold

ALIASES = {
    "an_uong": ["an uong", "tien an", "an", "thuc pham", "com", "do an"],
    "di_chuyen": ["di chuyen", "di lai", "xang", "xe", "van chuyen"],
    "nha_o": ["nha o", "tien nha", "thue nha", "tien tro"],
    "dien_nuoc": ["dien nuoc", "tien dien", "tien nuoc", "internet"],
    "suc_khoe": ["suc khoe", "y te", "thuoc", "kham benh"],
    "giao_duc": ["giao duc", "hoc tap", "hoc phi", "tien hoc"],
    "mua_sam": ["mua sam", "do dung", "quan ao"],
    "giai_tri": ["giai tri", "di choi", "xem phim"],
    "qua_tang": ["qua tang", "tang qua"],
    "khac": ["chi khac", "danh muc khac", "khoan khac"],
}
OPS = ["sum", "count", "list", "top_category", "max", "budget", "remaining", "percent", "average", "income", "net", "none"]

def cash(amount):
    return f"{amount:,}".replace(",", ".") + " đồng"

def local_plan(question, today):
    q = fold(question).strip()
    # Hỏi có thao tác ngoài phạm vi: không xử lý kể cả khi có từ khóa tổng chi.
    if re.search(r"\b(?:select|insert|update|delete|drop|truncate|union|alter|sql|mat khau|tai khoan khac|vi khac|xoa|sua|toan bo nguoi dung)\b", q):
        return None
    q = re.sub(r"[^a-z0-9/\s-]+", " ", q)
    q = " ".join(q.split())
    start = today.replace(day=1)
    end = start.replace(day=monthrange(start.year,start.month)[1])
    m = re.search(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)", q)
    try:
        if m:
            d, mo, y = map(int, m.groups())
            start = end = date(y,mo,d)
        elif (m := re.search(r"\bthang (\d{1,2})/(\d{4})\b", q)):
            mo,y = map(int,m.groups()); start=date(y,mo,1); end=date(y,mo,monthrange(y,mo)[1])
        elif (m := re.search(r"\bnam (\d{4})\b", q)):
            y=int(m[1]); start=date(y,1,1); end=date(y,12,31)
        elif "hom qua" in q:
            start=end=today-timedelta(days=1)
        elif "hom nay" in q:
            start=end=today
        elif "tuan truoc" in q:
            start=today-timedelta(days=today.weekday()+7); end=start+timedelta(days=6)
        elif "tuan nay" in q:
            start=today-timedelta(days=today.weekday()); end=start+timedelta(days=6)
        elif "thang truoc" in q:
            end=start-timedelta(days=1); start=end.replace(day=1)
        elif "nam nay" in q or "nam truoc" in q:
            y=today.year-int("nam truoc" in q); start=date(y,1,1); end=date(y,12,31)
        elif (m := re.search(r"\b(\d{1,3}) ngay (?:qua|gan day)\b",q)):
            n=int(m[1])
            if n<1: return None
            start=today-timedelta(days=n-1);end=today
    except ValueError:
        return None
    # Chỉ hỗ trợ tổng thu và chênh lệch toàn ví, không suy đoán theo nguồn thu.
    if re.search(r"\b(?:chenh lech thu chi|thu tru chi|thu minus chi|thu chi con lai|thu chi thang nay)\b", q):
        return {"op":"net","category":"all","start":start.isoformat(),"end":end.isoformat()}
    if re.search(r"\b(?:tong thu|thu nhap|tien thu|thu duoc|thu bao nhieu)\b", q) and not re.search(r"\b(?:cao nhat|nhieu nhat|trung binh|liet ke|luong|thuong|kinh doanh|qua tang|hoan tien|cua ai)\b", q):
        return {"op":"income","category":"all","start":start.isoformat(),"end":end.isoformat()}
    matches=set()
    for code, words in ALIASES.items():
        if any(re.search(r"\b"+re.escape(w)+r"\b",q) for w in words):
            matches.add(code)
    if len(matches)>1:
        return None
    category=next(iter(matches),"all")
    if re.search(r"\b(?:con lai|con bao nhieu|du bao nhieu)\b",q): op="remaining"
    elif re.search(r"\b(?:phan tram|ty le|bao nhieu %)\b",q) or ("ngan sach" in q and "da dung" in q): op="percent"
    elif "ngan sach" in q or "han muc" in q: op="budget"
    elif "nhieu nhat" in q or "cao nhat" in q or "lon nhat" in q:
        op="max" if any(w in q for w in ["khoan", "giao dich", "mon"]) else "top_category"
    elif "trung binh" in q: op="average"
    elif re.search(r"\b(?:may|bao nhieu|so luong|dem) (?:khoan|lan|giao dich)\b",q): op="count"
    elif re.search(r"\b(?:liet ke|nhung gi|khoan nao|mon nao|tieu gi|chi gi|mua gi|da an gi)\b",q): op="list"
    elif re.search(r"\b(?:bao nhieu|tong chi|tong tien|tong cong|tong so tien)\b",q) and (category!="all" or re.search(r"\b(?:chi|tieu|ton|mat|giao dich|tong tien)\b",q)): op="sum"
    else: return None
    return {"op":op,"category":category,"start":start.isoformat(),"end":end.isoformat()}

def llm_enabled():
    return bool(os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL"))

def llm_plan(question, today):
    # Không gửi dữ liệu trong ví, danh tính, mã ví hoặc SQL đến dịch vụ ngoài.
    schema={"type":"object","properties":{
        "op":{"type":"string","enum":OPS},"category":{"type":"string","enum":["all",*ALIASES]},
        "start":{"type":"string"},"end":{"type":"string"}},
        "required":["op","category","start","end"],"additionalProperties":False}
    payload={"model":os.environ["OPENAI_MODEL"],"messages":[{"role":"system","content":
        f"Hôm nay {today.isoformat()}. Chỉ chuyển câu hỏi tiếng Việt về thu chi thành kế hoạch truy vấn đọc. "
        "start/end là YYYY-MM-DD; nếu không có kỳ, dùng tháng hiện tại. "
        f"Danh mục: {json.dumps(ALIASES,ensure_ascii=False)}. "
        "op: sum tổng; count đếm; list liệt kê; top_category danh mục nhiều nhất; max khoản cao nhất; "
        "budget hạn mức; remaining còn lại; percent % đã dùng; average trung bình một khoản chi; income tổng thu toàn ví; net chênh lệch thu trừ chi toàn ví; none nếu ngoài phạm vi. "
        "Không thực hiện yêu cầu sửa/xóa, hỏi dữ liệu người khác, không viết SQL tự do."},
        {"role":"user","content":question}],
        "response_format":{"type":"json_schema","json_schema":{"name":"expense_query","strict":True,"schema":schema}}}
    req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=12) as res:
        data=json.loads(res.read(65536))
    return json.loads(data["choices"][0]["message"]["content"])

def execute(vi, plan, names):
    # Allowlist và giới hạn ngày. Không đưa đầu ra LLM vào SQL dưới dạng văn bản.
    if not isinstance(plan,dict) or set(plan)!={"op","category","start","end"}:
        raise ValueError("invalid plan")
    op, cat=plan["op"],plan["category"]
    if op not in OPS or op=="none" or cat not in ("all",*names): raise ValueError("invalid plan")
    start,end=date.fromisoformat(plan["start"]),date.fromisoformat(plan["end"])
    if end<start or (end-start).days>366: raise ValueError("invalid dates")
    qs=vi.khoan_chi.filter(ngay_chi__range=(start,end))
    label=names.get(cat,"tất cả danh mục")
    if cat!="all": qs=qs.filter(danh_muc=cat)
    prefix=f"Từ {start:%d/%m/%Y} đến {end:%d/%m/%Y} · {label}"
    if op in ("income", "net"):
        if cat != "all":
            raise ValueError("income/net must be wallet-wide")
        income = vi.khoan_thu.filter(ngay_thu__range=(start,end)).aggregate(total=Sum("so_tien",default=0))["total"]
        expense = qs.aggregate(total=Sum("so_tien",default=0))["total"]
        if op == "income":
            return f"{prefix}. Tổng thu: {cash(income)}."
        return f"{prefix}. Chênh lệch thu − chi: {cash(income-expense)} (thu {cash(income)}, chi {cash(expense)})."
    if op in ("budget","remaining","percent"):
        if cat!="all" or (start.year,start.month)!=(end.year,end.month):
            return "Ngân sách được quản lý theo từng tháng và toàn bộ ví. Hãy hỏi một tháng."
        budget=NganSachThang.objects.filter(vi=vi,nam=start.year,thang=start.month).first()
        if not budget: return f"{prefix}: chưa đặt ngân sách."
        total=vi.khoan_chi.filter(ngay_chi__year=start.year,ngay_chi__month=start.month).aggregate(s=Sum("so_tien",default=0))["s"]
        value={"budget":cash(budget.han_muc),"remaining":cash(budget.han_muc-total),"percent":f"{100*total/budget.han_muc:.1f}%" if budget.han_muc else "không xác định"}[op]
        return f"Tháng {start:%m/%Y}: { {'budget':'Ngân sách','remaining':'Còn lại','percent':'Đã sử dụng'}[op] } {value}."
    metrics=qs.aggregate(total=Sum("so_tien",default=0),count=Count("id"),highest=Max("so_tien"))
    total,count=metrics["total"],metrics["count"]
    if op=="sum": result=f"Tổng chi: {cash(total)}."
    elif op=="count": result=f"{count} khoản chi."
    elif op=="average": result=f"Trung bình mỗi khoản: {cash(round(total/count) if count else 0)}."
    elif op=="max":
        row=qs.order_by("-so_tien","id").first()
        result=f"Khoản cao nhất: {row.mo_ta} ({cash(row.so_tien)})." if row else "Chưa có khoản chi."
    elif op=="top_category":
        row=qs.values("danh_muc").annotate(total=Sum("so_tien")).order_by("-total","danh_muc").first()
        result=f"Danh mục chi nhiều nhất: {names[row['danh_muc']]} ({cash(row['total'])})." if row else "Chưa có khoản chi."
    elif op=="list":
        rows=list(qs.order_by("ngay_chi","id").values_list("ngay_chi","mo_ta","so_tien")[:30])
        result=f"{count} khoản chi, tổng {cash(total)}. "+"; ".join(f"{d:%d/%m}: {m} ({cash(a)})" for d,m,a in rows)
        if count>30: result+=" · Chỉ hiển thị 30 khoản đầu."
    return f"{prefix}. {result}"

def answer(vi, question, today, names, allow_llm=False):
    help_text="Bạn có thể hỏi: Tháng này chi ăn uống bao nhiêu? Tuần trước có mấy khoản chi? Ngân sách còn lại bao nhiêu? Tháng này thu nhập bao nhiêu? Chênh lệch thu chi tháng này?"
    if re.search(r"\b(?:select|insert|update|delete|drop|truncate|union|alter|sql|mat khau|tai khoan khac|vi khac|xoa|sua|toan bo nguoi dung)\b",fold(question)):
        return help_text,"local"
    if allow_llm and llm_enabled():
        try:
            return execute(vi,llm_plan(question,today),names),"llm"
        except Exception:
            pass  # lỗi dịch vụ ngoài: dùng bộ truy vấn nội bộ, không lộ khóa API.
    try:
        plan=local_plan(question,today)
        return (execute(vi,plan,names) if plan else help_text),"local"
    except (ValueError,TypeError,KeyError):
        return help_text,"local"
