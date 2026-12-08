"""Đọc giao dịch chi; không suy ra số tiền từ số dư hoặc mã giao dịch."""
import re
import unicodedata
from datetime import datetime

def fold(text):
    t = unicodedata.normalize('NFD', text.casefold().replace('đ', 'd'))
    return ''.join(c for c in t if not unicodedata.combining(c))

AMOUNT = r"(?:\d{1,3}(?:[.,]\d{3})+|\d+)"
CURRENCY = r"(?:vnd|dong|d)(?!\w)"
# Không lấy số nằm sau các nhãn số dư, nội dung, mã tham chiếu.
TRAIL = r"\b(?:so du(?: kha dung)?|sd(?:ck)?|balance|available balance|nd|noi dung|ref|ma gd|ma giao dich)\s*[:=]?"
DEBIT = r"\b(?:ghi no|rut tien|thanh toan|debit(?:ed)?|chi tieu|chuyen di|chuyen tien di|tru tien|phat sinh no|ps no|so tien chi)\b"

def lay_so_tien_chi(noi_dung):
    t = fold(noi_dung[:5000])
    if re.search(r"\b(?:otp|ma xac thuc|verification code|ma bao mat)\b", t): return None
    t = re.split(TRAIL, t, maxsplit=1)[0]
    # Dấu trừ và đơn vị tiền là bằng chứng mạnh nhất.
    amounts = re.findall(r"(?<!\d)[-−]\s*("+AMOUNT+r")\s*"+CURRENCY, t)
    # Một số thông báo ghi nợ không có dấu trừ.
    if not amounts and not re.search(r"\+\s*\d|\b(?:ghi co|tien vao|nhan tien|credit(?:ed)?)\b", t):
        amounts = re.findall(DEBIT+r"\s*(?:so tien\s*)?[:=]?\s*("+AMOUNT+r")\s*"+CURRENCY, t)
    # Dạng GD: -50.000, có ngữ cảnh giao dịch rõ ràng nhưng không ghi VND.
    if not amounts:
        amounts = re.findall(r"\b(?:gd|giao dich|bien dong)\s*[:=]?\s*[-−]\s*("+AMOUNT+r")(?![\d.,])(?=\s*(?:[;|.]\s|$))", t)
    values = {int(re.sub(r"[.,]", "", a)) for a in amounts}
    return values.pop() if len(values) == 1 and 0 < next(iter(values)) <= 10**15 else None

def lay_mo_ta_chi(noi_dung):
    match = re.search(r"\b(?:ND|Nội dung|Noi dung|Description|Memo)\s*[:=]\s*(.+?)(?=\s*[.;|]?\s*(?:Số dư|So du|SD|Balance|Ref|Mã GD)\s*[:=]|$)", noi_dung, flags=re.I|re.S)
    return match[1].strip(" .;|")[:200] if match else ""

def lay_ngay_chi(noi_dung):
    for pattern, fmt in [(r"\b(\d{1,2}/\d{1,2}/\d{4})\b", "%d/%m/%Y"), (r"\b(\d{1,2}-\d{1,2}-\d{4})\b", "%d-%m-%Y"), (r"\b(\d{4}-\d{2}-\d{2})\b", "%Y-%m-%d")]:
        match = re.search(pattern, noi_dung)
        if match:
            try:
                return datetime.strptime(match[1], fmt).date().isoformat()
            except ValueError:
                return None
    return None
