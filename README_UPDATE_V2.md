# Sổ Nhà v2 – cập nhật ngày 06/12/2026

## Phạm vi thay đổi
Bản này xây dựng từ bản Docker/Render/PostgreSQL đã triển khai. Không chỉnh dữ liệu Neon,
không cần tạo dịch vụ mới, không thay đổi cấu trúc 5 bảng nghiệp vụ/8 migration đã có.
Không chứa dữ liệu cá nhân, khóa API hoặc DATABASE_URL.

- AI: 745 mô tả huấn luyện, TF-IDF từ/ký tự và LinearSVC; 10 danh mục.
- SMS: nhận số tiền có dấu âm, ghi nợ/rút tiền/thanh toán, phân cách chấm/phẩy; không lấy số dư, tiền vào hoặc chuỗi nhập quá dài. Luôn yêu cầu người dùng kiểm tra trước khi lưu.
- OCR: Tesseract tiếng Việt + Anh trong Docker, tiền xử lý ảnh, nhiều nhãn tổng, QR, ngày; giữ xác nhận thủ công khi mơ hồ.
- Trợ lý: tổng, số lượng, liệt kê, khoản lớn nhất, danh mục lớn nhất, trung bình, ngân sách, còn lại, tỷ lệ và khoảng ngày. Mặc định dùng phân tích câu hỏi và Django ORM có giới hạn ví; không cần API key.
- Ví gia đình: tạo nhiều ví, tạo mã mời có hạn 24 giờ, thành viên đăng nhập rồi nhập mã, chuyển ví. Mọi thành viên được quyền xem/thêm chi và chỉnh ngân sách; mã mời dùng lại được trước hạn, không phát công khai.
- Ngân sách cảnh báo 80% và 100%, gợi ý dựa trên mức chi và danh mục lớn nhất, biểu đồ thanh theo danh mục.
- PWA: manifest, icon, thanh điều hướng cho màn hình nhỏ, service worker thông báo mất mạng; không cache dữ liệu riêng. Dùng Internet để thao tác, không phải APK/iOS native.

## Cập nhật đúng repository hiện có
Nếu từ lần deploy trước bạn đã chỉnh source khác, hãy sao lưu và đối chiếu trước khi chép đè.
1. Tải ZIP, giải nén thành thư mục riêng. Bên trong có manage.py.
2. Mở repo GitHub hiện có: https://github.com/hoang2051220071-wq/DoAnChiTieuGiaDinh
3. Chọn Add file > Upload files, kéo nội dung trong thư mục Sonha_V2 vào vùng tải lên
   (không kéo thư mục bao ngoài, không tải ZIP nguyên khối). Có thể chỉ đưa các mục
   config, expenses, phan_loai_chi_tieu, kiem_thu, README_UPDATE_V2.md.
4. Ghi commit message `Nang cap So Nha v2`, Commit changes lên nhánh main.
5. Mở Render > so-nha > Deploys/Events. Nếu auto deploy không bật, Manual Deploy > Deploy latest commit.
6. Đợi Live, truy cập https://so-nha.onrender.com, thử bằng tài khoản cũ.
7. Trong Neon kiểm tra lại 5 câu SELECT. Không xóa database, không chạy flush/reset.
   Mã nguồn mới không thêm/xóa migration nên dữ liệu hiện có vẫn dùng được khi DATABASE_URL giữ nguyên.

## Chạy thử tại máy Windows
Trong VS Code, Open Folder và chọn thư mục Sonha_V2, mở Terminal PowerShell:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```
Truy cập http://127.0.0.1:8000. Mặc định SQLite mới cho local, không dùng DB Neon.
Nếu cần OCR Windows: cài Tesseract và bộ ngôn ngữ vie/eng, thêm Tesseract vào PATH.
Nếu chỉ có eng thì đặt `$env:TESSERACT_LANG="eng"` cho kiểm thử cục bộ.
Không chép db.sqlite3 lên GitHub.

## Kiểm thử và kết quả thực tế
```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe phan_loai_chi_tieu/danh_gia.py
.\.venv\Scripts\python.exe kiem_thu/benchmark.py
.\.venv\Scripts\python.exe kiem_thu/benchmark_ocr.py
```
Các script benchmark dùng DB SQLite test tạm, không ghi Neon.
- 10 Django tests: PASS.
- Phân loại: 455/500 = 91,0%; bộ mô phỏng cũ đã dùng để đánh giá v1 (446/500 = 89,2%).
  Mở rộng vốn từ huấn luyện, bỏ 4 dòng trùng chính xác với tập test; không dùng nhãn test để huấn luyện.
  Kết quả không phải thử nghiệm mù trên dữ liệu thực tế hoàn toàn độc lập.
- SMS: 35/35 giao dịch chi đọc đúng, 15/15 tiền vào/số dư không nhận nhầm. Tổng 50/50 mẫu sinh theo 10 mẫu câu.
- OCR: 20/20 ảnh PNG giả lập, gọi endpoint Django với Tesseract ngôn ngữ eng;
  trong đó có 5 nhãn tiếng Việt có dấu. Chưa kiểm thử ảnh hóa đơn thật hoặc trực tiếp Docker/Render.
- Chatbot: 50/50 câu mô phỏng theo dữ liệu kiểm thử cố định; bao gồm 4 câu ngoài phạm vi.
  Chấm bằng đáp án mong đợi trong nội dung phản hồi. Không chứng minh hiểu mọi câu tự nhiên.
- Chưa kiểm thử browser thật do Chromium cục bộ không có binary; đã kiểm tra HTML Django, manifest,
  các JS bằng node --check và header không cache. Cần chạy trên điện thoại sau deploy.
- Chưa xác minh API LLM trả lời thật; kiểm thử luồng parse/allowlist mô phỏng.

Kết quả trong phan_loai_chi_tieu/ket_qua_500.csv, kiem_thu/sms_50.csv, chatbot_50.csv, ocr_20.csv.
20 ảnh hóa đơn mẫu ở kiem_thu/hoa_don_mau. Đây là dữ liệu giả lập, không phải hóa đơn thật.

## Tùy chọn LLM (không bắt buộc, có thể có phí API)
Nếu muốn biểu diễn LLM text-to-SQL, vào Render > Environment, thêm OPENAI_API_KEY và OPENAI_MODEL
(một model bạn xác nhận hỗ trợ Structured Outputs qua Chat Completions). Không đưa API key lên GitHub.
Không đặt hai biến thì website chạy miễn phí với trợ lý nội bộ.
Khi bật, người dùng chọn ô AI nâng cao để đồng ý gửi nội dung câu hỏi tới API.
LLM chỉ trả kế hoạch JSON gồm thao tác, danh mục, ngày bắt đầu/kết thúc; máy chủ kiểm tra allowlist
và dựng truy vấn ORM (SQL tham số hóa), phạm vi ví cố định bởi phiên người dùng.
Không thực thi SQL do LLM sinh tự do, không gửi dữ liệu bảng chi tiêu ra API.
Không nhập dữ liệu nhạy cảm vào câu hỏi. Khi API lỗi, tự quay về trợ lý nội bộ.
Tài liệu: https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat

## Cài Sổ Nhà trên điện thoại khi bản v2 đã Live
Android: Chrome > truy cập website > menu ba chấm > Cài đặt ứng dụng hoặc Thêm vào màn hình chính.
iPhone: Safari > Chia sẻ > Thêm vào MH chính.
Tên tùy chọn có thể khác theo hệ điều hành/trình duyệt. Cần Internet cho chức năng ghi chi.
Đăng nhập tài khoản cũ, kiểm tra tổng chi giống máy tính, tạo khoản mới rồi kiểm tra Neon.
