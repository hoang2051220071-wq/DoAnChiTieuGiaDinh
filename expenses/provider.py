"""OpenAI integration. No wallet IDs, raw transactions or credentials sent.
Financial results are rendered by the backend, never composed by a model.
"""
import json, os, math, urllib.request
from datetime import date
from django.conf import settings

def request_json(endpoint, payload, timeout=8):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("AI provider not configured")
    req = urllib.request.Request("https://api.openai.com/v1/"+endpoint,
        data=json.dumps(payload,ensure_ascii=False).encode("utf-8"),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=timeout) as response:
        return json.loads(response.read(2_000_000))

def embed(text):
    result=request_json("embeddings",{"model":settings.OPENAI_EMBEDDING_MODEL,"input":text,"dimensions":1536})
    v=result["data"][0]["embedding"]
    if not isinstance(v,list) or len(v)!=1536 or not all(type(x) in (float,int) and math.isfinite(x) for x in v) or not any(v):
        raise ValueError("Invalid embedding")
    return v

def tool_plan(question,today):
    from .assistant import ALIASES, OPS
    # Each function is explicitly allowed. No arbitrary SQL, identity or wallet ID.
    def tool(name,description,properties):
        return {"type":"function","function":{"name":name,"description":description,"strict":True,
            "parameters":{"type":"object","properties":properties,"required":list(properties),"additionalProperties":False}}}
    dates={"start":{"type":"string"},"end":{"type":"string"}}
    category={"type":"string","enum":["all",*ALIASES]}
    tools=[
        tool("query_wallet_summary","Read sum/count/average/top category/max/list/budget/income/net, or none if unsupported.",{"op":{"type":"string","enum":OPS},"category":category,**dates}),
        tool("compare_months","Compare two months by total expenses.",{"month_a":{"type":"string"},"month_b":{"type":"string"}}),
        tool("top_expenses","Largest expenses in a period, descending.",{**dates,"limit":{"type":"integer"}}),
        tool("get_category_budgets","Category budgets of a month.",{"month":{"type":"string"}}),
        tool("get_goal_progress","List savings progress of the current wallet.",{}),
    ]
    result=request_json("chat/completions",{"model":settings.OPENAI_MODEL,
        "messages":[{"role":"system","content":f"Today {today.isoformat()}. Map Vietnamese question to one allowed read-only operation. Use ISO dates and YYYY-MM months; default this month. Categories: {json.dumps(ALIASES,ensure_ascii=False)}. Use op none for unsupported or cross-wallet requests. Never provide SQL, wallet ID or invented data."},
        {"role":"user","content":question}],"tools":tools,"tool_choice":"required","parallel_tool_calls":False,"max_completion_tokens":400})
    calls=result["choices"][0]["message"]["tool_calls"]
    if len(calls)!=1: raise ValueError("Unexpected tool calls")
    name=calls[0]["function"]["name"]
    schemas={t["function"]["name"]:t["function"]["parameters"] for t in tools}
    if name not in schemas: raise ValueError("Unexpected tool")
    args=json.loads(calls[0]["function"]["arguments"])
    if not isinstance(args,dict) or set(args)!=set(schemas[name]["required"]):
        raise ValueError("Invalid tool arguments")
    if name=="query_wallet_summary":
        if args["op"] not in OPS or args["category"] not in ["all",*ALIASES]: raise ValueError("Unsupported tool arguments")
    if "start" in args:
        start,end=date.fromisoformat(args["start"]),date.fromisoformat(args["end"])
        if end<start or (end-start).days>366: raise ValueError("Invalid period")
    if name=="top_expenses" and (type(args["limit"]) is not int or not 1<=args["limit"]<=10): raise ValueError("Invalid limit")
    for key in ("month","month_a","month_b"):
        if key in args:
            import re
            if not re.fullmatch(r"\d{4}-\d{2}",args[key]): raise ValueError("Invalid month")
            date.fromisoformat(args[key]+"-01")
    return args if name=="query_wallet_summary" else {"tool":name,"args":args}

def run_tool(vi,plan,names):
    from .assistant import execute,cash
    from .models import NganSachDanhMuc,MucTieuTietKiem,NganSachThang
    from .v4_ai import budget_qs
    from django.db.models import Sum
    if "tool" not in plan: return execute(vi,plan,names)
    tool,args=plan["tool"],plan["args"]
    if tool=="compare_months":
        values=[]
        for key in ("month_a","month_b"):
            d=date.fromisoformat(args[key]+"-01");q=vi.khoan_chi.filter(ngay_chi__year=d.year,ngay_chi__month=d.month)
            if not q.exists(): return "Chưa đủ dữ liệu của hai tháng để so sánh."
            values.append(q.aggregate(t=Sum("so_tien",default=0))["t"])
        return f"{args['month_a']}: {cash(values[0])}; {args['month_b']}: {cash(values[1])}. Chênh lệch: {cash(values[1]-values[0])}."
    if tool=="top_expenses":
        rows=vi.khoan_chi.filter(ngay_chi__range=(args["start"],args["end"])).order_by("-so_tien","pk")[:args["limit"]]
        return "; ".join(f"{r.mo_ta}: {cash(r.so_tien)}" for r in rows) or "Chưa có dữ liệu khoản chi."
    if tool=="get_category_budgets":
        d=date.fromisoformat(args["month"]+"-01");rows=[]
        for b in NganSachDanhMuc.objects.filter(vi=vi,nam=d.year,thang=d.month).select_related("danh_muc_rieng"):
            total=budget_qs(vi,b).aggregate(t=Sum("so_tien",default=0))["t"]
            label=b.danh_muc_rieng.ten if b.danh_muc_rieng_id else names.get(b.ma,b.ma)
            rows.append(f"{label}: đã chi {cash(total)} / {cash(b.han_muc)}")
        return "; ".join(rows) or "Chưa đặt ngân sách danh mục tháng này."
    if tool=="get_goal_progress":
        rows=MucTieuTietKiem.objects.filter(vi=vi).annotate(total=Sum("dong_gop__so_tien",default=0))
        return "; ".join(f"{r.ten}: {cash(r.total)} / {cash(r.so_tien_muc_tieu)}" for r in rows) or "Ví chưa có mục tiêu tiết kiệm."
    raise ValueError("Unknown tool")
