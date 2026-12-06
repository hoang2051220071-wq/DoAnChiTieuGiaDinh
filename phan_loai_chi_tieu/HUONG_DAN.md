# Bộ gợi ý danh mục chi tiêu gia đình

## Chạy lại trên Windows

Giải nén để thư mục phan_loai_chi_tieu nằm cạnh manage.py. Trong PowerShell ở thư mục chứa manage.py, chạy lần lượt:

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\phan_loai_chi_tieu\requirements.txt
.\.venv\Scripts\python.exe .\phan_loai_chi_tieu\danh_gia.py
```

Lệnh thứ hai huấn luyện lại bằng huan_luyen.csv, đánh giá toàn bộ giao_dich_kiem_thu_500.csv và ghi ket_qua_500.csv. Cột dung bằng 1 khi đúng, bằng 0 khi sai.

## Đưa vào Django

1. Trong config/urls.py, thêm dòng import cùng nhóm import đầu file:

```python
from phan_loai_chi_tieu.django_views import goi_y_ai
```

2. Thêm một mục bên trong danh sách urlpatterns:

```python
path("goi-y-ai/", goi_y_ai, name="goi_y_ai"),
```

3. Trong expenses/templates/expenses/home.html, giữ nút có id goi-y-danh-muc và phần thông báo có id ket-qua-goi-y. Trong khối script gần cuối file, thay đoạn từ const quyTacDanhMuc đến hết dấu }); kết thúc sự kiện click của nút bằng đoạn dưới. Giữ phần JavaScript tìm giao dịch và thẻ đóng script. Đoạn này dùng token CSRF sẵn có trong form khoản chi.

```javascript
const nutGoiY = document.getElementById("goi-y-danh-muc");
const baoGoiY = document.getElementById("ket-qua-goi-y");

nutGoiY.addEventListener("click", async function () {
    const form = nutGoiY.form;
    const oMoTa = form.elements["mo_ta"];
    const moTa = oMoTa.value.trim();
    if (!moTa) {
        baoGoiY.textContent = "Bạn nhập mô tả khoản chi trước nhé.";
        return;
    }
    nutGoiY.disabled = true;
    baoGoiY.textContent = "Đang tìm danh mục…";
    try {
        const response = await fetch("{% url 'goi_y_ai' %}", {
            method: "POST",
            headers: {"X-CSRFToken": form.elements["csrfmiddlewaretoken"].value},
            body: new URLSearchParams({mo_ta: moTa})
        });
        if (!response.ok || response.redirected) throw new Error();
        const data = await response.json();
        if (oMoTa.value.trim() !== moTa) {
            baoGoiY.textContent = "Mô tả đã đổi. Bạn bấm gợi ý lại nhé.";
            return;
        }
        const oDanhMuc = form.elements["danh_muc"];
        if (!Array.from(oDanhMuc.options).some(o => o.value === data.danh_muc)) {
            throw new Error();
        }
        oDanhMuc.value = data.danh_muc;
        baoGoiY.textContent = "Gợi ý: " + oDanhMuc.selectedOptions[0].text;
    } catch {
        baoGoiY.textContent = "Chưa lấy được gợi ý. Bạn có thể chọn danh mục bằng tay.";
    } finally {
        nutGoiY.disabled = false;
    }
});
```

4. Lưu các file, chạy manage.py runserver và tải lại trang. Đăng nhập, nhập mô tả rồi bấm Gợi ý danh mục. Bạn có thể sửa danh mục trước khi lưu. Mô hình được huấn luyện một lần khi tiến trình Django nhận yêu cầu gợi ý đầu tiên rồi được giữ trong bộ nhớ.

## Dữ liệu và phương pháp đánh giá

Bộ phân loại dùng TF-IDF theo từ và theo ký tự, kết hợp với LinearSVC. Khi dự đoán, đầu vào chỉ gồm văn bản mô tả. Chương trình chuẩn hóa chữ hoa, dấu tiếng Việt và dấu câu. Nguồn huấn luyện là 535 mô tả tiếng Việt mô phỏng có nhãn do người biên soạn xây dựng theo phạm vi 10 nhóm của đồ án. Chạy với scikit-learn 1.8.0 cho kết quả 446/500 trên bộ kiểm thử mô phỏng đã có, tương đương 89,2%. Mục tiêu gốc 90% tương ứng 450 câu đúng.

Hai tập độc lập về dòng dữ liệu theo kiểm tra trùng khớp sau chuẩn hóa. Chủ đề, cụm từ và phong cách giữa chúng có giao nhau. Người xây dựng đã biết nội dung bộ kiểm thử trước khi biên soạn tập huấn luyện. Vì thế đây là điểm trên bộ mẫu đã biết. Muốn ước lượng hiệu quả thực tế, cần đánh giá thêm trên giao dịch mới do người khác gán nhãn độc lập và giữ kín đến khi chốt mô hình.
