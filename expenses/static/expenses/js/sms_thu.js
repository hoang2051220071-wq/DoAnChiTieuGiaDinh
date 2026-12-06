/* Sổ Nhà: đọc SMS báo có tại trình duyệt, không tự lưu giao dịch. */
(function () {
    "use strict";

    function chuanHoa(value) {
        return String(value).toLowerCase().normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d")
            .replace(/[−–—]/g, "-");
    }

    const mauTien = "(?:\\d{1,3}(?:,\\d{3})+|\\d{1,3}(?:\\.\\d{3})+|\\d+)";
    const donVi = "(?:vnd|dong|d|₫)(?![a-z0-9])";

    function tienSo(value) {
        const amount = Number(value.replace(/[.,]/g, ""));
        return Number.isSafeInteger(amount) && amount > 0 ? amount : null;
    }

    function layNgay(text) {
        const match = text.match(/\b(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})\b/);
        const iso = text.match(/\b(\d{4})-(\d{2})-(\d{2})\b/);
        if (!match && !iso) return null;
        const [year, month, day] = match
            ? [Number(match[3]), Number(match[2]), Number(match[1])]
            : [Number(iso[1]), Number(iso[2]), Number(iso[3])];
        const test = new Date(Date.UTC(year, month - 1, day));
        if (year < 1900 || year > 9999 || test.getUTCFullYear() !== year ||
            test.getUTCMonth() !== month - 1 || test.getUTCDate() !== day) return null;
        return [year, String(month).padStart(2, "0"), String(day).padStart(2, "0")].join("-");
    }

    function layMoTa(original) {
        const match = original.match(/\b(?:ND(?:\s+GD)?|Nội dung(?:\s+GD)?|Noi dung(?:\s+GD)?|Diễn giải|Dien giai|Remark)\s*[:=]\s*([\s\S]+)/i);
        if (!match) return "Tiền nhận qua ngân hàng";
        const value = match[1].split(/\s*[.;|\n]?\s*(?:Số dư|So du|SD(?:\s+khả dụng)?|Balance|Mã GD|Ma GD|Mã giao dịch|Ma giao dich|Tham chiếu|Tham chieu|Ref)\s*[:=]/i)[0]
            .trim().replace(/[.;|]+$/, "").trim();
        return value.slice(0, 200) || "Tiền nhận qua ngân hàng";
    }

    function goiYNguonThu(description) {
        const s = chuanHoa(description);
        if (/\b(?:hoan tien|hoan tra|refund|cashback)\b/.test(s)) return "hoan_tien";
        if (/\b(?:thuong|bonus)\b/.test(s)) return "thuong";
        if (/\b(?:luong|salary|payroll|tien cong)\b/.test(s)) return "luong";
        if (/\b(?:qua tang|tang tien|li xi|mung tuoi|gift|tien mung)\b/.test(s)) return "qua_tang";
        if (/\b(?:kinh doanh|ban hang|doanh thu|tien hang)\b/.test(s)) return "kinh_doanh";
        return "khac";
    }

    function docSmsThu(original) {
        if (typeof original !== "string" || !original.trim()) {
            throw new Error("Bạn chưa dán SMS ngân hàng.");
        }
        if (original.length > 5000) throw new Error("SMS quá dài. Chỉ dán một tin nhắn giao dịch.");
        const normalized = chuanHoa(original);
        if (/\b(?:otp|ma xac thuc|verification code|ma bao mat)\b/.test(normalized)) {
            throw new Error("Đây có thể là tin nhắn xác thực. Không nhập mã OTP.");
        }
        // Chỉ đọc phần thông báo giao dịch, không lấy số dư hoặc nội dung chuyển khoản làm số tiền.
        const header = normalized.split(/\b(?:so du(?: kha dung)?|sd(?: kha dung)?|balance|available balance|nd(?: gd)?|noi dung(?: gd)?|dien giai|remark)\s*[:=]?\s*/)[0];
        const signed = new RegExp("(?:^|[\\s:=(])([+-])\\s*(" + mauTien + ")\\s*" + donVi, "g");
        const signedAmounts = Array.from(header.matchAll(signed));
        if (signedAmounts.some(m => m[1] === "-") ||
            /\b(?:ghi no|bao no|tru tien|tien ra|debit|chuyen tien di)\b/.test(header)) {
            throw new Error("SMS có dấu hiệu tiền ra. Hãy nhập ở phần khoản chi hoặc kiểm tra lại.");
        }
        if (signedAmounts.length > 1) {
            throw new Error("SMS có nhiều số tiền giao dịch. Chỉ nhập một giao dịch mỗi lần.");
        }
        let amount = signedAmounts.length ? tienSo(signedAmounts[0][2]) : null;
        if (!amount) {
            const credit = new RegExp("\\b(?:ghi co|bao co|nhan duoc|nhan tien|tien vao|credit|so tien nhan|duoc cong|cong tien)\\s*(?:so tien\\s*)?[:=]?\\s*\\+?\\s*(" + mauTien + ")\\s*" + donVi, "g");
            const candidates = Array.from(header.matchAll(credit));
            if (candidates.length !== 1) {
                throw new Error("Chưa xác định được khoản tiền vào. Cần SMS có dấu + hoặc thông báo ghi có và số tiền VND.");
            }
            amount = tienSo(candidates[0][1]);
        }
        if (!amount) throw new Error("Số tiền không hợp lệ.");
        const description = layMoTa(original);
        return {
            so_tien: amount,
            mo_ta: description,
            danh_muc: goiYNguonThu(description),
            ngay_thu: layNgay(header),
        };
    }

    function timTruong(form, names, tag) {
        const fields = Array.from(form.elements).filter(el =>
            !el.disabled && (!tag || el.tagName === tag) &&
            names.some(name => el.name === name || el.name.endsWith("-" + name) ||
                el.name.endsWith("_" + name))
        );
        return fields.length === 1 ? fields[0] : null;
    }

    function dienTruong(field, value) {
        field.value = String(value);
        field.dispatchEvent(new Event("input", { bubbles: true }));
        field.dispatchEvent(new Event("change", { bubbles: true }));
    }

    function khoiTao() {
        const panel = document.getElementById("sms-thu");
        if (!panel || panel.dataset.initialized) return;
        panel.dataset.initialized = "1";
        const input = document.getElementById("noi-dung-sms-thu");
        const status = document.getElementById("bao-sms-thu");
        const read = document.getElementById("nut-doc-sms-thu");
        const clear = document.getElementById("nut-xoa-sms-thu");
        const form = panel.closest("form");
        read.addEventListener("click", function () {
            try {
                if (!form) throw new Error("Cần đặt mục SMS bên trong form Thêm khoản thu.");
                const amount = timTruong(form, ["so_tien", "so_tien_thu"]);
                const description = timTruong(form, ["mo_ta", "mo_ta_thu"]);
                const category = timTruong(form, ["danh_muc", "danh_muc_thu", "nguon_thu"], "SELECT");
                const date = timTruong(form, ["ngay_thu", "ngay"]);
                if (!amount || !description || !category || !date) {
                    throw new Error("Chưa tìm thấy đủ 4 trường khoản thu. Gửi tên các trường form để điều chỉnh.");
                }
                const result = docSmsThu(input.value);
                dienTruong(amount, result.so_tien);
                dienTruong(description, result.mo_ta);
                const found = Array.from(category.options).some(option => option.value === result.danh_muc);
                if (found) dienTruong(category, result.danh_muc);
                if (result.ngay_thu) dienTruong(date, result.ngay_thu);
                status.textContent = "Đã điền gợi ý " +
                    result.so_tien.toLocaleString("vi-VN") + " đồng. " +
                    (result.ngay_thu ? "" : "Không thấy ngày giao dịch rõ ràng; giữ nguyên ngày trên form. ") +
                    (found ? "" : "Chọn nguồn thu phù hợp. ") +
                    "Kiểm tra thông tin rồi bấm Lưu khoản thu.";
            } catch (error) {
                status.textContent = error.message;
            }
        });
        clear.addEventListener("click", function () {
            input.value = "";
            status.textContent = "Đã xóa SMS. Thông tin khoản thu đang nhập vẫn được giữ.";
            input.focus();
        });
    }

    // Xuất hàm thuần để chạy bộ kiểm thử bằng Node.js, không cần Django.
    if (typeof module !== "undefined" && module.exports) {
        module.exports = { docSmsThu };
    }
    if (typeof document !== "undefined") {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", khoiTao);
        } else {
            khoiTao();
        }
    }
})();
