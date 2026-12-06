import re
from datetime import datetime

# Bản đầu tiên đọc khoản tiền có dấu trừ và đơn vị VND hoặc VNĐ.
MAU_TIEN_CHI = re.compile(
    r"(?:[-−]\s*|\bghi\s+n[ợo]\s*:?\s*)"
    r"(\d{1,3}(?:,\d{3})+|\d{1,3}(?:\.\d{3})+|\d+)"
    r"\s*(?:VND|VNĐ)\b",
    re.IGNORECASE,
)

def lay_so_tien_chi(noi_dung):
    ket_qua = MAU_TIEN_CHI.search(noi_dung)
    if ket_qua is None:
        return None

    chuoi_tien = ket_qua.group(1)
    return int(chuoi_tien.replace(",", "").replace(".", ""))

def lay_mo_ta_chi(noi_dung):
    ket_qua = re.search(
        r"\b(?:ND|Nội dung|Noi dung)\s*:\s*(.+?)"
        r"(?=\s*[.;|]?\s*(?:Số dư|So du|SD)\s*:|$)",
        noi_dung,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if ket_qua:
        return ket_qua.group(1).strip(" .;|")[:200]
    return ""
def lay_ngay_chi(noi_dung):
    ket_qua = re.search(
        r"\b(?:ngày|ngay)\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})\b",
        noi_dung,
        flags=re.IGNORECASE,
    )
    if ket_qua is None:
        return None

    try:
        ngay = datetime.strptime(ket_qua.group(1), "%d/%m/%Y")
        return ngay.date().isoformat()
    except ValueError:
        return None
if __name__ == "__main__":
    cac_sms = [
        "TK 1234 GD: -50,000 VND. So du: 2,350,000 VND",
        "Giao dich -125.000 VNĐ tai sieu thi",
        "TK 1234 GD: +500,000 VND. So du: 2,850,000 VND",
    ]

    for sms in cac_sms:
        print(lay_so_tien_chi(sms))
