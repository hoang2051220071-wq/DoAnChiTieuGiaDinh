# Sổ Nhà V3 — Thu chi & phân quyền ví gia đình

## Chức năng mới
- Ghi khoản thu (lương, thưởng, kinh doanh, quà tặng, hoàn tiền, khác) bằng form riêng.
- Giao dịch thu/chi mới tự ghi người tạo theo tài khoản đăng nhập, không lấy người tạo từ form.
- Tổng quan tháng: tổng thu, tổng chi, chênh lệch thu - chi; bảng theo từng thành viên (kể cả người đã rời ví có giao dịch tháng này).
- Lịch sử tối đa 50 giao dịch mới nhất theo ngày, tìm theo mô tả, danh mục, người ghi, loại thu/chi.
- Chủ ví mời/xóa thành viên và sửa ngân sách; thành viên được xem và thêm thu chi chung.
- Mã mời ngẫu nhiên 16 ký tự, hạn 24 giờ; lưu hash trong DB. Tạo mã mới hoặc xóa thành viên sẽ vô hiệu hóa mã trước.
- Trợ lý hỗ trợ hỏi tổng thu và chênh lệch thu chi toàn ví. OCR, đọc SMS khoản chi và AI phân loại chi giữ nguyên.
- Web responsive và PWA dùng chung backend.

**Lưu ý:** Người ghi không nhất thiết là người thực sự trả tiền; số liệu theo người ghi. Chênh lệch thu chi tháng không phải số dư ngân hàng. Khoản thu hiện nhập tay; OCR/SMS tự động vẫn dành cho khoản chi.

## Cập nhật GitHub/Render (không tạo database mới)
1. Sao lưu code đang dùng (tải ZIP repository hiện tại) và dữ liệu trước khi cập nhật.
2. Giải nén ZIP V3 thành thư mục riêng. Bên trong thư mục Sổ Nhà có manage.py, config, expenses, Dockerfile, render.yaml...
3. Vào repo DoAnChiTieuGiaDinh branch main. Add file > Upload files. Kéo nội dung bên trong thư mục So_Nha_V3 vào repo (không kéo cả thư mục ngoài). Hoặc chỉ kéo thư mục config, expenses và file README_UPDATE_V3.md để cập nhật phần thực thi. Đảm bảo thư mục expenses/migrations chứa file 0009 mới, và các file 0001–0008 vẫn có.
4. Commit changes: "V3 thu chi va phan quyen vi gia dinh".
5. Render > so-nha > Deploys, đợi Auto Deploy hoặc Manual Deploy > Deploy latest commit. start.sh tự chạy migrate và collectstatic; không đổi DATABASE_URL, DJANGO_SECRET_KEY hoặc tạo lại Neon. Không dùng flush.
6. Khi thấy Live, mở https://so-nha.onrender.com, hard refresh (Ctrl+F5), đăng nhập lại.
7. Mã mời V2 không còn hợp lệ. Chủ ví tạo mã mới. Tài khoản khác đăng nhập bằng trình duyệt/hồ sơ riêng hoặc cửa sổ ẩn danh để không dùng chung cookie CSRF.

## Migration
0009 tự bổ sung cột expenses_khoanchi.nguoi_tao_id, expenses_vigiadinh.chu_vi_id, ma_moi_hash, ma_moi_han; thêm bảng expenses_khoanthu.
Ví cũ có thành viên: lấy người tham gia sớm nhất theo ID bảng liên kết làm chủ ví (do V2 chưa lưu trường chủ ví); các khoản chi cũ không gán sai người ghi, hiển thị Chưa xác định. Ví không có thành viên giữ nguyên chủ null. Không xóa dữ liệu cũ.
Xóa thành viên chỉ xóa liên kết thành viên với ví, thu hồi mã mời đang hoạt động, không xóa tài khoản và giao dịch.

## Kiểm thử demo
- Tạo ví gia đình từ tài khoản chủ ví.
- Tạo mã mời. Dùng 3 tài khoản riêng đăng nhập, dán cùng mã để tham gia.
- Mỗi người thêm một khoản thu và chi. Kiểm tra tổng hợp tại Tổng quan, lịch sử tại Giao dịch thu chi.
- Chủ ví đặt ngân sách. Thành viên nhìn thấy ngân sách nhưng không được sửa.
- Chủ ví xóa một thành viên. Người bị xóa không xem được ví chung; lịch sử cũ vẫn còn ở ví chung. Mã cũ không thể dùng lại.
- Kiểm tra câu hỏi trợ lý: "Tháng này thu nhập bao nhiêu?", "Chênh lệch thu chi tháng này?", "Ngân sách còn lại bao nhiêu?".

## SQL Editor Neon (chỉ đọc)
```sql
SELECT k.id, k.mo_ta, k.so_tien, k.ngay_chi, k.vi_id, u.username AS nguoi_ghi
FROM expenses_khoanchi k LEFT JOIN auth_user u ON u.id = k.nguoi_tao_id
ORDER BY k.id DESC;
SELECT t.id, t.mo_ta, t.so_tien, t.ngay_thu, t.vi_id, u.username AS nguoi_ghi
FROM expenses_khoanthu t LEFT JOIN auth_user u ON u.id = t.nguoi_tao_id
ORDER BY t.id DESC;
SELECT v.id, v.ten, u.username AS chu_vi
FROM expenses_vigiadinh v LEFT JOIN auth_user u ON u.id = v.chu_vi_id;
```

## Kiểm thử local
```sh
python manage.py migrate
python manage.py test expenses
python manage.py makemigrations --check --dry-run
python kiem_thu/benchmark.py
```
Kiểm thử tự động chạy trên database test độc lập. Không nhập thông tin Neon thật lên GitHub.
