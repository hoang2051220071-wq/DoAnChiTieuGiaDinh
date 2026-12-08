# Sổ Nhà – phiên bản 5.0

Nâng cấp trực tiếp mã V4, không thay giao diện chính, không xóa dữ liệu. Các migration 0011–0013 bổ sung vector, lô nhập và lịch sử lời mời. Bản ZIP không chứa db.sqlite3, venv, tài khoản/password, khóa API hay dữ liệu cá nhân. Luôn sao lưu database đang dùng trước khi migrate.

## 1. Chạy trên Windows (VS Code / PowerShell)
Giải nén ZIP, mở thư mục So_Nha_V5. Python 3.12:
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py seed_rag
.\venv\Scripts\python.exe manage.py createsuperuser
.\venv\Scripts\python.exe manage.py runserver 8003
```
Truy cập http://127.0.0.1:8003/ ; Admin http://127.0.0.1:8003/admin/
Local mặc định SQLite, Celery eager (chạy cùng tiến trình, không cần Redis), AI phân loại nội bộ và RAG TF-IDF. Link đặt lại mật khẩu in ở terminal, chưa gửi mail thật.
Nếu muốn demo 2 ví/6 tài khoản/120 giao dịch, chỉ chạy trên DB thử nghiệm:
```powershell
$env:DEMO_PASSWORD = Read-Host "Nhập mật khẩu demo ít nhất 10 ký tự"
.\venv\Scripts\python.exe manage.py seed_demo_v5
```
Tên đăng nhập: demo_a1, demo_a2, demo_a3, demo_b1, demo_b2, demo_b3. Chủ ví: a1, b1. Mật khẩu bạn tự chọn; không dùng mật khẩu cá nhân. Không chạy seed trên DB thật. Tạo admin riêng.
Nếu cần OCR, Tesseract và gói tiếng Việt phải có trên máy; Dockerfile đã cài.

## 2. Render + Neon (giữ website hiện tại)
- Backup dữ liệu Neon và giữ source cũ trước khi cập nhật. Không thay DATABASE_URL, không xóa DB hoặc tạo lại tài khoản.
- Tải nội dung **bên trong** So_Nha_V5 lên repo đang được Render theo dõi, giữ Dockerfile ở root, nhánh main. Không tải venv/db.sqlite3/.env. Commit bản mới.
- Render: service so-nha > Environment: giữ DATABASE_URL (Neon), DJANGO_SECRET_KEY, DJANGO_DEBUG=0. Không gửi key/mật khẩu qua chat. Dockerfile/start.sh tự migrate và collectstatic. Health check /healthz/.
- Với Render miễn phí, bỏ biến REDIS_URL để chạy Celery eager. Không cần dịch vụ worker trả phí. Nếu dùng worker riêng thì cấu hình đầy đủ Redis, worker cùng DATABASE_URL, cùng secret/env và image. Không đặt REDIS_URL nếu chưa có worker.
- Deploys > Manual Deploy > Deploy latest commit (nếu chưa tự deploy). Xem Logs và chờ Live.
- Mở https://so-nha.onrender.com/healthz/ để kiểm tra trạng thái DB, sau đó đăng nhập, thử thu/chi, mục CSV/Excel và Admin. Smoke test hai tài khoản khác ví; không tải dữ liệu cá nhân lên demo.
- Migration 0011 cần quyền CREATE EXTENSION vector trên Neon. Nếu lỗi, xác nhận extension được hỗ trợ và bật 'CREATE EXTENSION IF NOT EXISTS vector;' trong SQL Editor của đúng DB (không đổi database). Migration 0013 giữ mã mời cũ bằng backfill. Nếu lỗi migration dừng deploy, giữ bản backup, không xóa DB.
- Không coi bản V5 đã chạy online cho tới khi xác nhận Live và các kiểm thử HTTPS.

## 3. OpenAI và RAG vector (tùy chọn, có thể phát sinh phí)
Bật biến môi trường OPENAI_API_KEY (key thật do bạn tạo, không commit), OPENAI_MODEL=gpt-5.4-mini.
Chỉ gửi câu hỏi không nhạy cảm khi người dùng tích tùy chọn dùng OpenAI. AI chỉ chọn một trong 5 function đã khai báo; server kiểm tra arg và gọi ORM đúng ví. Kết quả tính bằng backend, không gửi giao dịch/số liệu DB cho mô hình. Không mở quyền ghi tự động. Nếu API lỗi, dùng xử lý nội bộ.
RAG: mặc định dùng TF-IDF. Muốn nạp vector thật: kiểm tra tài liệu công khai đã duyệt không chứa thông tin cá nhân, đặt RAG_EMBEDDING_ENABLED=1 và key. Chạy:
```
python manage.py embed_rag
```
Với Docker: docker compose exec web python manage.py embed_rag
Admin nạp/sửa/duyệt sẽ tự xếp tác vụ khi đã bật. Mô hình text-embedding-3-small, 1536 chiều, PostgreSQL pgvector cosine distance, top 3; SQLite lưu text và tính cosine Python để thử. Không key / timeout / thiếu vector → TF-IDF.
Không gửi OTP, mật khẩu, số tài khoản. Cần xác nhận giá API và giới hạn chi tiêu trước khi bật.

## 4. Quên mật khẩu
Django local: console. SMTP: EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS, DEFAULT_FROM_EMAIL.
Render free chặn cổng SMTP 25/465/587; dùng HTTPS email qua RESEND_API_KEY và DEFAULT_FROM_EMAIL từ domain đã xác minh. Không truyền mã bí mật vào URL. Phải thử gửi/nạp email thực tế sau khi cấu hình. Reset token 30 phút. Tài liệu: https://render.com/docs/free, https://resend.com/docs/api-reference/emails/send-email.

## 5. Kiến trúc đầy đủ Nginx / Django-DRF / PostgreSQL pgvector / Redis / Celery
Phù hợp VPS hoặc máy có Docker Desktop. Đây là cấu hình nguồn chuẩn bị, chưa chạy Docker trong môi trường kiểm thử.
- Copy deploy/env.example thành .env, thay password, địa chỉ host, CSRF origin, secret bằng giá trị thật. Password Postgres phải URL-safe, khớp DATABASE_URL.
- Tạo deploy/certs và đặt fullchain.pem + privkey.pem từ chứng chỉ TLS hợp lệ cho domain; local demo có thể dùng chứng chỉ dev do bạn tạo. Không commit chứng chỉ private.
- Chạy `docker compose up -d --build`; `docker compose logs -f web worker`; `docker compose exec web python manage.py createsuperuser`; `docker compose exec web python manage.py seed_rag`.
- Nginx HTTPS 443, chuyển HTTP về HTTPS. Postgres/Redis không mở cổng internet. Redis làm broker/cache. Worker xử lý embedding, kiểm tra file và gợi ý theo lô. Các secret trong .env. Duy trì firewall, cập nhật image, kiểm chứng TLS.
- Sao lưu: chạy `sh deploy/maintenance.sh` từ thư mục dự án, thiết lập cron hằng ngày (ví dụ 02:00), lưu 7 bản; sao lưu bản ngoài VPS và thử phục hồi vào DB mới. Không phục hồi đè DB production. Với Neon dùng pg_dump hoặc backup do gói dịch vụ hỗ trợ. Chưa có lịch chạy thực tế nếu chưa đặt cron.

## 6. Nhập CSV/XLSX và API
Menu "Nhập CSV / Excel". Tải mẫu -> thêm giao dịch -> xem trước lỗi -> danh mục AI thấp confidence phải chọn -> xác nhận -> lưu đúng ví/người ghi.
Cột: loai,mo_ta,so_tien,ngay,danh_muc. loai thu/chi; danh_muc mã mặc định hoặc r:ID riêng đúng ví; trống cho chi để AI gợi ý. 1MB, 200 dòng, hạn xem trước 24h; cả lô không lưu khi còn lỗi; lô đã lưu không thể lưu lại, một file tải mới là lô mới. Cron maintenance xóa lô hết hạn.
REST API (DRF session + CSRF, C/T đăng nhập; sửa/xóa chủ ví hoặc người ghi):
| Method | Path (pk là ID ví) |
|---|---|
| GET, POST | /api/wallets/{pk}/transactions/ |
| GET, PUT, DELETE | /api/wallets/{pk}/transactions/{chi hoặc thu}/{id}/ |
| POST | /api/wallets/{pk}/ai/classify/ |
| GET | /api/wallets/{pk}/reports/summary/?from=YYYY-MM-DD&to=YYYY-MM-DD |
| GET, POST | /api/wallets/{pk}/chat/sessions/ |
| GET, POST, DELETE | /api/wallets/{pk}/chat/sessions/{id}/messages/ |
POST giao dịch JSON: {"loai":"chi","mo_ta":"Mua sữa","so_tien":50000,"ngay":"2026-12-08","danh_muc":"an_uong"}.
PUT cùng các trường (loai lấy trên URL). Gợi ý {"mo_ta":"Mua sữa"}. POST chat {"cau_hoi":"Tháng này chi bao nhiêu?","knowledge":false,"llm":false}. GET danh sách ?loai=chi&q=sữa, tối đa 50. Chỉ chủ phiên xem/xóa chat; 50 câu/24h. Sai ví 404, không quyền 403, đầu vào sai 400, thừa quota 429. DRF browsable API dùng session sau khi đăng nhập web.

## 7. Kiểm thử
```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
```
Xem KET_QUA_KIEM_THU_V5.txt. Kiểm thử mock OpenAI/Resend, không phát sinh tiền API. Phải chạy nghiệm thu thực tế trên Render/Neon/VPS có quyền truy cập trước khi công bố đã triển khai đầy đủ.
