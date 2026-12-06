import csv
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

THU_MUC = Path(__file__).resolve().parent


def chuan_hoa(text):
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def doc_csv(ten_file):
    with (THU_MUC / ten_file).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@lru_cache(maxsize=1)
def lay_mo_hinh():
    mau = doc_csv("huan_luyen.csv")
    dac_trung = FeatureUnion([
        ("tu", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("ky_tu", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5))),
    ])
    mo_hinh = make_pipeline(dac_trung, LinearSVC(C=3, class_weight="balanced", random_state=42))
    mo_hinh.fit([chuan_hoa(r["mo_ta"]) for r in mau], [r["danh_muc"] for r in mau])
    return mo_hinh


def du_doan(mo_ta):
    text = chuan_hoa(mo_ta)
    if not text:
        raise ValueError("Cần nhập mô tả khoản chi.")
    return str(lay_mo_hinh().predict([text])[0])
