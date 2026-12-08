"""Đánh giá mô hình hiệu chỉnh V4 trên bộ 500 mẫu độc lập, không sửa nhãn."""
import os,sys,csv,json
from pathlib import Path
from time import perf_counter
from statistics import median
from math import ceil
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django;django.setup()
from expenses.v4_ai import calibrated_model,THRESHOLD
from phan_loai_chi_tieu.mo_hinh import doc_csv,chuan_hoa
samples=doc_csv("giao_dich_kiem_thu_500.csv")
started=perf_counter();model=calibrated_model();cold=perf_counter()-started
records=[];times=[]
for row in samples:
    t=perf_counter();p=model.predict_proba([chuan_hoa(row["mo_ta"])])[0];times.append((perf_counter()-t)*1000)
    i=int(p.argmax());label=str(model.classes_[i]);confidence=float(p[i])
    records.append({"mo_ta":row["mo_ta"],"nhan_chuan":row["danh_muc"],"nhan_du_doan":label,"confidence":round(confidence,4),"hoi_lai":confidence<THRESHOLD,"dung":label==row["danh_muc"]})
with (ROOT/"kiem_thu/ket_qua_500_v4.csv").open("w",encoding="utf-8-sig",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=records[0].keys());writer.writeheader();writer.writerows(records)
n=len(records);correct=sum(r["dung"] for r in records);ask=sum(r["hoi_lai"] for r in records);accepted=n-ask
metrics={"samples":n,"correct":correct,"accuracy_percent":round(correct*100/n,2),"ask_again":ask,"ask_again_percent":round(ask*100/n,2),"accepted":accepted,"accepted_correct":sum(r["dung"] and not r["hoi_lai"] for r in records),"threshold":THRESHOLD,"cold_training_seconds":round(cold,3),"p50_ms":round(median(times),3),"p95_ms":round(sorted(times)[ceil(.95*n)-1],3)}
(ROOT/"kiem_thu/ket_qua_phan_loai_v4.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding="utf8")
print(metrics)
