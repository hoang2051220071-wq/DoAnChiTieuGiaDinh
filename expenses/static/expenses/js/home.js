// Xem ảnh trước khi đọc hóa đơn.
(() => {
    const oChon = document.getElementById("anh-hoa-don");
    const anh = document.getElementById("xem-hoa-don");
    const bao = document.getElementById("bao-anh");
    let diaChiAnh = null;

    function xoaXemTruoc() {
        anh.hidden = true;
        anh.removeAttribute("src");
        bao.textContent = "";
        if (diaChiAnh) {
            URL.revokeObjectURL(diaChiAnh);
            diaChiAnh = null;
        }
    }

    anh.onload = () => {
        anh.hidden = false;
        bao.textContent = "Ảnh xem trước:";
    };

    anh.onerror = () => {
        bao.textContent = "Trình duyệt chưa đọc được ảnh. Bạn thử một tệp PNG hoặc JPG khác.";
    };

    oChon.addEventListener("change", () => {
        xoaXemTruoc();
        const tep = oChon.files[0];
        if (!tep) return;

        bao.textContent = "Đang mở ảnh…";
        diaChiAnh = URL.createObjectURL(tep);
        anh.src = diaChiAnh;
    });

    oChon.form?.addEventListener("reset", xoaXemTruoc);
})();

// Đọc hóa đơn và mã QR.
(() => {
    const nut = document.getElementById("nut-doc-hoa-don");
    const oAnh = document.getElementById("anh-hoa-don");
    const ketQua = document.getElementById("ket-qua-ocr");
    const qr = document.getElementById("du-lieu-qr");
    oAnh.addEventListener("change", () => { qr.value = ""; });
    nut.form.addEventListener("reset", () => { qr.defaultValue = ""; qr.value = ""; });

    oAnh.addEventListener("change", () => { ketQua.textContent = ""; });
    nut.form.addEventListener("reset", () => { ketQua.textContent = ""; });

    nut.addEventListener("click", async () => {
        const anh = oAnh.files[0];
        if (!anh) {
            ketQua.textContent = "Bạn chọn ảnh hóa đơn trước nhé.";
            return;
        }

        const duLieu = new FormData();
        duLieu.append("anh", anh);
        duLieu.append("csrfmiddlewaretoken", nut.form.elements["csrfmiddlewaretoken"].value);

        nut.disabled = true;
        ketQua.textContent = "Đang đọc hóa đơn…";
        try {
            const phanHoi = await fetch(nut.dataset.url, {
                method: "POST",
                body: duLieu
            });
            const data = await phanHoi.json();
            if (oAnh.files[0] === anh) {
                qr.value = phanHoi.ok ? (data.qr || "") : "";
                const oMoTa = oAnh.form.elements["mo_ta"];
        if (oMoTa && data.mo_ta) {
            oMoTa.value = data.mo_ta;
            document.getElementById("goi-y-danh-muc").click();
}
    if (!phanHoi.ok || data.loi) {
        ketQua.textContent = data.loi || "Chưa đọc được hóa đơn.";
        return;
    }

    const oTien = nut.form.elements["so_tien"];
    const oNgay = nut.form.elements["ngay_chi"];
    const thongBao = [];

    if (Number.isSafeInteger(data.so_tien) && data.so_tien >= 0) {
        oTien.value = data.so_tien;
        const tienHienThi = data.so_tien.toLocaleString("vi-VN");
        thongBao.push(`Đã điền số tiền: ${tienHienThi} đồng.`);
    } else {
        oTien.value = "";
        thongBao.push("Chưa đọc rõ tổng tiền. Bạn nhập lại số tiền nhé.");
    }

    if (data.ngay_chi) {
        oNgay.value = data.ngay_chi;
        thongBao.push("Đã điền ngày hóa đơn.");
    } else {
        oNgay.value = "";
        thongBao.push("Chưa đọc rõ ngày. Bạn chọn ngày trên form nhé.");
    }

    ketQua.textContent = thongBao.join(" ") + "\n\n" + (data.noi_dung || "");
}
        } catch {
            if (oAnh.files[0] === anh) {
                ketQua.textContent = "Chưa nhận được kết quả từ Django.";
            }
        } finally {
            nut.disabled = false;
        }
    });
})();

// Tìm giao dịch, gợi ý danh mục và nhập SMS.
const oTim = document.getElementById("tim-giao-dich");
    const thongBao = document.getElementById("bao-tim-kiem");
    const cacDong = document.querySelectorAll(".bang-giao-dich tbody tr");

    function boDauTiengViet(chuoi) {
    return chuoi.toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d");
}
    oTim.addEventListener("input", function () {
        const tuKhoa = boDauTiengViet(oTim.value.trim());
        let soDongHien = 0;

        for (const dong of cacDong) {
            const oMoTa = dong.cells[1];
            if (!oMoTa) continue;

        const moTa = boDauTiengViet(oMoTa.textContent);            
            const danhMuc = boDauTiengViet(dong.cells[2].textContent);
            dong.hidden = !boDauTiengViet(dong.textContent).includes(tuKhoa);
            if (!dong.hidden) soDongHien++;
        }

        thongBao.hidden = tuKhoa === "" || soDongHien > 0;
    });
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
        const response = await fetch(nutGoiY.dataset.url, {
            method: "POST",
            headers: {"X-CSRFToken": form.elements["csrfmiddlewaretoken"].value},
            body: new URLSearchParams({mo_ta: moTa,wallet_id:form.elements["wallet_id"].value})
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
        const custom=form.elements["danh_muc_rieng"];
        const score=data.confidence===null?"đã học từ ví":Math.round(data.confidence*100)+"%";
        if(data.needs_confirmation){
            baoGoiY.textContent="AI chưa chắc chắn ("+score+"). Gợi ý "+Array.from(oDanhMuc.options).find(o=>o.value===data.danh_muc).text+". Bạn hãy chọn danh mục.";
            return;
        }
        oDanhMuc.value=data.danh_muc;
        if(custom) custom.value=data.custom_id?String(data.custom_id):"";
        baoGoiY.textContent="Gợi ý ("+score+"): "+(data.custom_id&&custom?custom.selectedOptions[0].text:oDanhMuc.selectedOptions[0].text);
    } catch {
        baoGoiY.textContent = "Chưa lấy được gợi ý. Bạn có thể chọn danh mục bằng tay.";
    } finally {
        nutGoiY.disabled = false;
    }
});
    const nutDocSms = document.getElementById("nut-doc-sms");
    const baoSms = document.getElementById("bao-sms");
    nutDocSms.form.addEventListener("reset", function () {
    baoSms.textContent = "";
    document.getElementById("ket-qua-goi-y").textContent = "";
    document.getElementById("noi-dung-sms").focus();
});

nutDocSms.addEventListener("click", async function () {
    const form = nutDocSms.form;
    const noiDung = document.getElementById("noi-dung-sms").value.trim();

    if (!noiDung) {
        baoSms.textContent = "Bạn dán tin nhắn trước nhé.";
        return;
    }

    nutDocSms.disabled = true;
    try {
        const response = await fetch(nutDocSms.dataset.url, {
            method: "POST",
            headers: {"X-CSRFToken": form.elements["csrfmiddlewaretoken"].value},
            body: new URLSearchParams({noi_dung: noiDung})
        });
        const data = await response.json();

        if (!response.ok) {
            baoSms.textContent = data.loi || "Chưa đọc được tin nhắn.";
            return;
        }

        if (document.getElementById("noi-dung-sms").value.trim() !== noiDung) return;
        form.elements["so_tien"].value = data.so_tien;
        if (data.ngay_chi) {
            form.elements["ngay_chi"].value = data.ngay_chi;
}
        const oMoTa = form.elements["mo_ta"];
        if (data.mo_ta) {
            oMoTa.value = data.mo_ta;
            nutGoiY.click();
}
        document.getElementById("du-lieu-qr").value = "";
        baoSms.textContent = "Đã điền số tiền. Bạn kiểm tra lại nhé.";
    } catch {
        baoSms.textContent = "Chưa nhận được kết quả từ máy chủ.";
    } finally {
        nutDocSms.disabled = false;
    }
});

// Điều hướng các mục trong ví.
(() => {
    const links = Array.from(document.querySelectorAll("aside nav a[href^='#']"));
    const sections = links.map(link => document.getElementById(link.hash.slice(1)));
    function showPage() {
        let selected = links.find(link => link.hash === location.hash) || links[0];
        if (!location.hash) {
            const section = document.querySelector("main").dataset.initialSection;
            selected = links.find(link => link.hash === "#" + section) || links[0];
        }
        for (const link of links) {
            if (link === selected) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        }
        for (const section of sections) {
            const overviewTable = selected === links[0] && section.id === "giao-dich";
            section.hidden = section.id !== selected.hash.slice(1) && !overviewTable;
        }
        document.getElementById("page-title").textContent = selected.textContent;
    }
    window.addEventListener("hashchange", () => { showPage(); window.scrollTo(0, 0); });
    showPage();
})();


// Xác nhận trước khi thu hồi quyền thành viên.
document.querySelectorAll(".remove-form").forEach(form => {
    form.addEventListener("submit", event => {
        if (!window.confirm("Xóa thành viên khỏi ví? Giao dịch cũ vẫn được giữ.")) event.preventDefault();
    });
});
