"""Bản web cho người ngoài thử: tin gửi nhà cung cấp hiện ngay trong khung chat, KHÔNG gửi Zalo thật
(trừ vai mà chính người xem đã nối Zalo của mình vào).

Người xem bấm nút để đóng vai nhà cung cấp; câu trả lời đi đúng đường của tin Zalo thật (agents/lien_lac_ncc).
"""
import html

import cau_hinh
import luu_tru
import thong_bao

NUT = "nccgia"


def _ten(ma_ncc):
    from bot.xu_ly import _ten_ncc
    return _ten_ncc().get(ma_ncc, "nhà cung cấp")


def _mon_doi_duoc(ma_ncc):
    """Một món trong đơn vừa gửi mà nơi khác cũng bán, để thử cảnh báo hết hàng rồi đổi chỗ mua."""
    don, gia = luu_tru.doc_bang("DonDeXuat"), luu_tru.doc_bang("BangGia")
    don = don[(don["ma_ncc"] == ma_ncc) & (don["ngay_lap"].astype(str).str[:10] == str(cau_hinh.hom_nay()))]
    khac = set(gia.loc[gia["ma_ncc"] != ma_ncc, "ma_nl"])
    co = [t for m, t in zip(don["ma_nl"], don["ten_nl"]) if m in khac]
    return co[0].split(" (")[0] if co else None


def gui(ma_ncc: str, tin: str) -> bool:
    import zalo
    if zalo.bat() and ma_ncc in zalo.danh_ba():      # khách đã tự nối một Zalo vào vai này thì nhắn thật
        if thong_bao._gui_ncc(ma_ncc, tin):
            thong_bao.vao_hop_thu("ncc", f"<b>📱 Đã nhắn vào Zalo của {html.escape(_ten(ma_ncc))}</b>\n{html.escape(tin)}")
            return True
    duoi = f"{ma_ncc}:{cau_hinh.hom_nay()}"
    la_don = "đặt hàng" in tin and _mon_doi_duoc(ma_ncc)
    nut = [("👌 Đồng ý", f"{NUT}:nhan:{duoi}")] + ([("📦 Báo hết 1 món", f"{NUT}:het:{duoi}")] if la_don else [])
    thong_bao.vao_hop_thu("ncc", f"<b>📱 Máy của {html.escape(_ten(ma_ncc))}</b> (bản web, không gửi Zalo thật)\n{html.escape(tin)}", [nut])
    return True


def bam(ma: str) -> str:
    from bot.xu_ly import _KHOA
    from agents import lien_lac_ncc
    _, viec, ma_ncc, ngay = ma.split(":")
    for t in thong_bao.HOP_THU:                      # trả lời rồi thì cất nút của tin đó
        if t["nut"] and any(m.endswith(f":{ma_ncc}:{ngay}") and m.startswith(NUT) for h in t["nut"] for _, m in h):
            t["nut"] = None
    if ngay != str(cau_hinh.hom_nay()):
        return "Tin này của ngày trước rồi ạ."
    mon = _mon_doi_duoc(ma_ncc) if viec == "het" else None
    chu = f"hết {mon.lower()} rồi chị" if mon else "ok chị"
    thong_bao.vao_hop_thu("ncc", f"<b>{html.escape(_ten(ma_ncc))}:</b> {html.escape(chu)}")
    with _KHOA:
        lien_lac_ncc.xu_ly_tra_loi(None, ma_ncc, chu)
    return ""
