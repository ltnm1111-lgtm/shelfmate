"""BOT – các hàm xử lý khi chủ quán bấm nút / gửi ảnh / nhắn chữ. bạn Bot Telegram phụ trách.

Ổ cắm thong_bao.py gọi 3 hàm này; ở đây chỉ lo "trả lời gì", không lo Telegram.
Mã nút: "duyet:<ma_don>" | "sua:<ma_don>" | "bo:<ma_don>"
Sửa đơn: chủ quán nhắn "sua NL01 50" (đặt bột 50kg) → chạy lại kiểm soát.

Bản hiện tại: Duyệt / Bỏ / Sửa / ảnh / "chạy ngay" đã chạy được ở mức cơ bản.
TODO bạn Bot Telegram: giao diện đẹp hơn, nút [Đúng][Sai] sau khi đọc ảnh, 3 kịch bản hỏi đáp.
"""
import cau_hinh
import luu_tru
from agents import kiem_soat, lien_lac_ncc, thu_kho
from goi_ai import LoiAI, hoi


def _doi_trang_thai(ma_don, trang_thai):
    don = luu_tru.doc_bang("DonDeXuat")
    don.loc[don["ma_don"] == ma_don, "trang_thai"] = trang_thai
    luu_tru.ghi_bang("DonDeXuat", don)
    return don[don["ma_don"] == ma_don]


def xu_ly_nut(ma: str) -> str:
    viec, _, ma_don = ma.partition(":")
    if viec == "duyet":
        don = _doi_trang_thai(ma_don, "da_duyet")
        if (don["muc"] == "chan").any():
            _doi_trang_thai(ma_don, "cho_duyet")
            return "⛔ Đơn còn dòng bị chặn, chị sửa trước rồi duyệt nha."
        tin_gui = []
        for ma_ncc, nhom in don.groupby("ma_ncc"):
            tin = lien_lac_ncc.soan_tin(ma_ncc, nhom.to_dict("records"))
            luu_tru.them_dong("TinNhanNCC", {"luc": cau_hinh.bay_gio().isoformat(),
                                             "ma_don": ma_don, "ma_ncc": ma_ncc,
                                             "chieu": "di", "noi_dung": tin})
            tin_gui.append(tin)
        _doi_trang_thai(ma_don, "da_gui")
        return "✅ Đã duyệt và gửi NCC:\n\n" + "\n\n".join(tin_gui)
    if viec == "bo":
        _doi_trang_thai(ma_don, "da_bo")
        return f"Đã bỏ đơn {ma_don}. Tối mai ShelfMate đề xuất lại."
    if viec == "sua":
        return "Chị nhắn theo mẫu: <code>sua NL01 50</code> (mã nguyên liệu, số lượng mới)."
    return "Không hiểu nút này."


def xu_ly_anh(anh: bytes) -> str:
    try:
        kq = thu_kho.doc_anh(anh)
    except LoiAI:
        return "Máy đọc hóa đơn đang bận, chị gửi lại ảnh sau ít phút nha."
    if kq.get("do_tin_cay", 0) < 0.7:
        return "Ảnh hơi mờ, chị chụp lại giúp em (đủ sáng, thẳng tờ hóa đơn) nha."
    thu_kho.nhap_kho(kq, ten_anh="telegram")
    dong = "\n".join(f"• {d['ten_tren_anh']}: {d['so_luong']:g} {d['don_vi']}" for d in kq["dong"])
    return f"Đã đọc hóa đơn {kq.get('ma_ncc')} ngày {kq.get('ngay')}:\n{dong}\nTổng: {kq.get('tong_tien'):,}đ"


def xu_ly_chu(chu: str) -> str:
    chu_thuong = chu.strip().lower()
    if chu_thuong in ("chạy ngay", "chay ngay", "/chay"):
        from vong_21h import chay_vong
        chay_vong()
        return "Đã chạy vòng đặt hàng."
    if chu_thuong.startswith("sua "):
        try:
            _, ma_nl, so = chu.split()
            ma_nl, so = ma_nl.upper(), float(so)
        except ValueError:
            return "Sai mẫu. Ví dụ: <code>sua NL01 50</code>"
        ma_don = f"D{cau_hinh.hom_nay():%Y%m%d}"
        don = luu_tru.doc_bang("DonDeXuat")
        dong = (don["ma_don"] == ma_don) & (don["ma_nl"] == ma_nl)
        if not dong.any():
            return f"Đơn {ma_don} không có {ma_nl}."
        don.loc[dong, "so_luong"] = so
        don.loc[dong, "thanh_tien"] = so * don.loc[dong, "don_gia"]
        cac_dong = kiem_soat.soat(don[don["ma_don"] == ma_don].to_dict("records"))
        for d in cac_dong:
            m = (don["ma_don"] == ma_don) & (don["ma_nl"] == d["ma_nl"])
            don.loc[m, ["muc", "ly_do_soat"]] = [d["muc"], d["ly_do_soat"]]
        luu_tru.ghi_bang("DonDeXuat", don)
        return f"Đã sửa {ma_nl} thành {so:g}. Bấm Duyệt ở tin trên để gửi."
    # TODO bạn Bot Telegram: 3 kịch bản hỏi đáp – Python lấy số, AI chỉ diễn đạt lại
    try:
        return hoi(f"Bạn là trợ lý kho của tiệm bánh. Trả lời ngắn gọn: {chu}",
                   tra_json=False, mau_gia="(Bản giả) Em chưa học trả lời câu này.",
                   ai_goi="bot")
    except LoiAI:
        return "Trợ lý AI đang bận, chị hỏi lại sau ít phút nha. Duyệt / Sửa / Bỏ đơn vẫn dùng bình thường."
