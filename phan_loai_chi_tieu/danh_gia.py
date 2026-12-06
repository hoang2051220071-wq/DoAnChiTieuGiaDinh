import csv

from sklearn.metrics import accuracy_score, confusion_matrix

from mo_hinh import THU_MUC, chuan_hoa, doc_csv, lay_mo_hinh


def main():
    train = doc_csv("huan_luyen.csv")
    test = doc_csv("giao_dich_kiem_thu_500.csv")
    mo_ta = [chuan_hoa(r["mo_ta"]) for r in test]
    assert len(test) == len(set(mo_ta)) == 500
    assert set(mo_ta).isdisjoint(chuan_hoa(r["mo_ta"]) for r in train)
    nhan = [r["danh_muc"] for r in test]
    classes = sorted(set(nhan))
    assert len(classes) == 10 and all(nhan.count(c) == 50 for c in classes)
    assert set(classes) == {r["danh_muc"] for r in train}
    predictions = lay_mo_hinh().predict(mo_ta)
    with (THU_MUC / "ket_qua_500.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["mo_ta", "nhan_dung", "du_doan", "dung"])
        for row, predicted in zip(test, predictions):
            label = row["danh_muc"]
            writer.writerow([row["mo_ta"], label, predicted, int(label == predicted)])
    matrix = confusion_matrix(nhan, predictions, labels=classes)
    print(f"Huan luyen: {len(train)}; kiem thu: {len(test)}")
    for label, hits in zip(classes, matrix.diagonal()):
        print(f"{label}: {hits}/50")
    print(f"Tong: {matrix.trace()}/500 ({accuracy_score(nhan, predictions):.1%})")


if __name__ == "__main__":
    main()
