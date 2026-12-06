# Sổ Nhà – Deploy Django miễn phí

**Bản v2: xem README_UPDATE_V2.md để cập nhật và kiểm thử; không tạo lại dịch vụ đang dùng.**
Bản chuẩn bị deploy từ dự án gốc. Giữ mã giao diện, AI, SMS, QR, OCR và hỏi đáp. Không chứa cơ sở dữ liệu cá nhân cũ hay khóa bí mật cũ.

## 1. GitHub
1. Giải nén ZIP. Mở thư mục chứa manage.py, Dockerfile, render.yaml và requirements.txt.
2. Tạo repository mới tại https://github.com/new (ví dụ so-nha). Có thể để Private lúc triển khai. Nếu cần nộp repo Public cho trường, kiểm tra quyền sử dụng/trích nguồn code trước.
3. Đưa các file/thư mục trong thư mục đó lên repo (không đưa nguyên file ZIP). GitHub > Add file > Upload files, hoặc dùng Git.
4. Không tải lên .env, db.sqlite3, .venv, tài khoản thực hay DATABASE_URL.

## 2. Neon PostgreSQL
1. Mở https://console.neon.tech/ và đăng nhập/đăng ký.
2. Tạo project miễn phí, tên so-nha; chọn region gần phù hợp.
3. Bấm Connect và copy chuỗi kết nối PostgreSQL (giữ sslmode=require nếu có).
4. Giữ bí mật chuỗi kết nối; không đưa vào source code, GitHub, báo cáo công khai hoặc ảnh chụp màn hình.

## 3. Render
1. Mở https://dashboard.render.com/ và đăng nhập.
2. Chọn New > Blueprint, kết nối GitHub và chọn repository. render.yaml đã khai báo Docker, gói free, biến môi trường.
3. Nhập DATABASE_URL từ Neon ở phần biến môi trường được yêu cầu; DJANGO_SECRET_KEY được tạo tự động.
4. Kiểm tra mọi dịch vụ là Free, không thêm dịch vụ trả phí. Bấm Deploy/Apply.
5. Sau khi build hoàn thành, mở URL .onrender.com được cấp. Django tự migrate tạo bảng và collectstatic. Docker tự cài Tesseract và bộ tiếng Việt.
6. Đăng ký tài khoản mới bằng trang web, thêm khoản chi, đặt ngân sách, thử SMS, ảnh hóa đơn, AI và trợ lý.
7. Free Web Service có thể ngủ sau 15 phút không truy cập, lần đầu mở lại có thể chờ khoảng một phút. Dữ liệu giao dịch lưu ở PostgreSQL ngoài Render.

Nếu Blueprint không phù hợp: New > Web Service > kết nối repo > Runtime Docker > Instance Type Free. Thêm Environment Variables DJANGO_DEBUG=0, DJANGO_SECRET_KEY (chuỗi bí mật mạnh do bạn tạo), DATABASE_URL (Neon). Dùng Dockerfile và CMD mặc định, không nhập Windows path. Health check /.

## 4. Chạy trên VS Code Windows
Mở thư mục chứa manage.py. Terminal PowerShell:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```
Mở http://127.0.0.1:8000/; SQLite tự tạo nếu không có DATABASE_URL. Nếu muốn dùng lại dữ liệu cũ trên máy, sao lưu rồi copy db.sqlite3 từ bản gốc vào thư mục trước khi migrate. Không tải DB này lên GitHub. OCR Windows vẫn cần cài Tesseract với gói vie như trước. Khóa phát triển ngẫu nhiên nếu chưa đặt DJANGO_SECRET_KEY, đăng nhập lại sau mỗi lần khởi động.

## 5. Kiểm thử
```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe phan_loai_chi_tieu/danh_gia.py
```
Đã kiểm tra 6 bài test chạy thành công trên SQLite, gồm tích hợp đăng ký/lưu giao dịch/ngân sách/AI/SMS/hỏi đáp/tách ví. Django không phát hiện migration thiếu. Chưa chạy thử Docker thực tế hoặc kết nối PostgreSQL từ môi trường chuẩn bị này; cần kiểm tra log build và OCR trên Render sau khi deploy.

## 6. Dữ liệu
PostgreSQL lưu user, ví gia đình, bảng liên kết thành viên, khoản chi và ngân sách tháng. Migration 0001–0008 tự tạo cấu trúc. CSV mô phỏng đã gán nhãn phục vụ huấn luyện và kiểm thử phân loại, không cần nhập chúng vào DB giao dịch. Trợ lý hiện phân tích mẫu câu và truy vấn ORM theo ví, chưa phải LLM text-to-SQL.
