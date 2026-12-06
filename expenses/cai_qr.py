"""Chạy từ thư mục có manage.py. Sửa các vị trí đã biết và sao lưu trước khi ghi."""
import ast
import re
from datetime import datetime
from pathlib import Path
from shutil import copy2

root = Path.cwd()
if not (root / "manage.py").is_file():
    raise SystemExit("Hãy mở Terminal ở thư mục chứa manage.py.")
app = root / "expenses"
template = app / "templates/expenses/home.html"
models, views, ocr = (app / name for name in ("models.py", "views.py", "doc_hoa_don_ocr.py"))
source = Path(__file__).with_name("doc_hoa_don_ocr.py")
changes = {}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"Chưa ghi file: cần kiểm tra vị trí {old!r} trong bản đang dùng.")
    return text.replace(old, new)


m = models.read_text(encoding="utf-8-sig")
v = views.read_text(encoding="utf-8-sig")
h = template.read_text(encoding="utf-8-sig")
if "du_lieu_qr" in m or 'name="du_lieu_qr"' in h:
    raise SystemExit("Đã có phần QR. Nếu đã cài xong, tiếp tục bước migrate.")
m = replace_once(m, "class KhoanChi(models.Model):",
    'class KhoanChi(models.Model):\n    du_lieu_qr = models.TextField(blank=True, default="", editable=False)')
lines = v.splitlines(keepends=True)
indices = [i for i, line in enumerate(lines) if line.strip() == "khoan.save()"]
if len(indices) != 1:
    raise SystemExit("Chưa ghi file: cần kiểm tra chỗ lưu khoản chi trong views.py.")
i = indices[0]
indent = re.match(r"[ \t]*", lines[i])[0]
lines.insert(i, indent + 'khoan.du_lieu_qr = request.POST.get("du_lieu_qr", "")[:4096]\n')
v = "".join(lines)
h = replace_once(h, '<pre id="ket-qua-ocr"', '''<label for="du-lieu-qr">Nội dung mã QR trên ảnh</label>
<textarea id="du-lieu-qr" name="du_lieu_qr" rows="2" readonly>{{ request.POST.du_lieu_qr }}</textarea>
<pre id="ket-qua-ocr"''')
h = replace_once(h, 'const ketQua = document.getElementById("ket-qua-ocr");', '''const ketQua = document.getElementById("ket-qua-ocr");
    const qr = document.getElementById("du-lieu-qr");
    oAnh.addEventListener("change", () => { qr.value = ""; });
    nut.form.addEventListener("reset", () => { qr.defaultValue = ""; qr.value = ""; });''')
h = replace_once(h, 'if (oAnh.files[0] === anh) {\n                const oMoTa', '''if (oAnh.files[0] === anh) {
                qr.value = phanHoi.ok ? (data.qr || "") : "";
                const oMoTa''')
h = replace_once(h, 'baoSms.textContent = "Đã điền số tiền.', 'document.getElementById("du-lieu-qr").value = "";\n        baoSms.textContent = "Đã điền số tiền.')
h = replace_once(h, '<td>{{ khoan.mo_ta }}</td>', '''<td>{{ khoan.mo_ta }}
                    {% if khoan.du_lieu_qr %}<details><summary>Xem mã QR</summary>
                        <code style="overflow-wrap:anywhere">{{ khoan.du_lieu_qr }}</code>
                    </details>{% endif %}
                </td>''')
h = replace_once(h, '>Đọc hóa đơn</button>', '>Đọc hóa đơn và quét QR</button>')
changes = {models: m, views: v, template: h, ocr: source.read_text(encoding="utf-8")}
for path, content in changes.items():
    if path.suffix == ".py":
        ast.parse(content)
backup = root / ("sao_luu_qr_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
for path in changes:
    dest = backup / path.relative_to(root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        copy2(path, dest)
try:
    for path, content in changes.items():
        path.write_text(content, encoding="utf-8")
except OSError:
    for path in changes:
        saved = backup / path.relative_to(root)
        if saved.exists():
            copy2(saved, path)
        elif path.exists():
            path.unlink()
    raise
print("Đã thêm đọc và lưu QR. Bản sao trước khi sửa:", backup)
