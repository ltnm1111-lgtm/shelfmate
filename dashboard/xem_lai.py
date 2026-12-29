"""XEM LẠI NGÀY CŨ trên trang Chủ quán: chọn ngày đã qua trên lịch để đối chiếu. Chỉ ĐỌC sổ, không lùi giờ của quán, không đổi số nào."""
from datetime import timedelta

import pandas as pd
import streamlit as st

import so_sach
import trang_chu_quan as cq
from chung import THU_DAY, THU_NGAN, bang_html, doc, esc, luong, ngay_day_du, ngay_ngan, so_gon, so_vn, tien
from giao_dien import chan_trang, loi_tat, tieu_muc, ve
from mo_phong.ton_kho import EPS, MOC, ngay_cua

MOT = timedelta(days=1)


def _ve_hom_nay():
    st.session_state.pop("xem_ngay", None)
    st.session_state["nhay_toi"] = "toi-nay"


def _lien(chu) -> str:
    """Số và đơn vị không bị bẻ đôi trên điện thoại."""
    return f'<span style="white-space:nowrap">{chu}</span>'


def _toi(ngay):
    st.session_state["xem_ngay"] = ngay


def _chon(khoa):
    st.session_state["xem_ngay"] = st.session_state[khoa]


def thanh_ngay(d, hom_nay):
    """Thay cho hàng nút tua ngày: lùi, tiến, chọn trên lịch, về hôm nay."""
    ve(f'<div class="kho-doi kho-doi-cho" style="margin-top:14px"><div class="noi-dung"><b>Đang xem lại {THU_DAY[d.weekday()]} {ngay_day_du(d)}.</b> '
       f'Quán vẫn đang ở {THU_DAY[hom_nay.weekday()]} {ngay_ngan(hom_nay)}. Trang này chỉ để xem, không đổi sổ.</div></div>')
    with st.container(key="tua_ngay"):
        a, b, c, e = st.columns([1.1, 1, 1, 1.3], vertical_alignment="bottom", gap="small")
        a.button("‹ Ngày trước", key="xem_truoc", disabled=d <= MOC, on_click=_toi, args=(d - MOT,))
        khoa = f"xem_lich_{d}"
        b.date_input("Xem ngày", value=d, min_value=MOC, max_value=hom_nay, format="DD/MM/YYYY", key=khoa, on_change=_chon, args=(khoa,))
        c.button("Ngày sau ›", key="xem_sau", on_click=_toi, args=(d + MOT,))
        e.button("Về hôm nay", key="xem_xong", type="primary", on_click=_ve_hom_nay)
        import trang_chu_quan
        trang_chu_quan.nut_ve_dau()


def khoi_ban(d):
    """Từng món: đoán bao nhiêu, bán bao nhiêu. Ngày mô hình đã học thì chỉ hiện số bán, không khoe số đã biết trước."""
    ve(tieu_muc("", "Đoán và bán", f"{THU_NGAN[d.weekday()]} {ngay_ngan(d)}", "xem-ban"))
    ten = doc("DanhMucMon").set_index("ma_mon")["ten_mon"]
    cac = so_sach.doan_va_ban(d, 1)
    if cac:
        c, m = cac[0], cac[0]["mon"].sort_values("ban", ascending=False)
        lech = lambda r: "đúng" if round(r.doan) == round(r.ban) else f"{'dư' if r.doan > r.ban else 'hụt'} {so_vn(abs(round(r.doan) - round(r.ban)))}"
        dau = f'Đoán {so_vn(c["doan"])} cái, bán thật {so_vn(c["ban"])} cái'
        bang = bang_html(["Món", "Đoán", "Bán", "Đoán lệch"], [[esc(ten.get(r.Index, r.Index)), so_vn(r.doan), so_vn(r.ban), lech(r)] for r in m.itertuples()])
    else:
        b = doc("BanHang")
        b = b[pd.to_datetime(b["ngay"]).dt.date == d]
        q = pd.to_numeric(b.set_index("ma_mon")["so_luong"], errors="coerce").fillna(0).sort_values(ascending=False)
        if not q.sum():
            return ve('<div class="the"><div class="noi-dung">Ngày này quán không bán.</div></div>')
        dau = f"Bán thật {so_vn(q.sum())} cái"
        bang = '<div class="chu-thich">Agent bắt đầu đoán từ ngày hôm sau, nên ngày này chỉ có số bán.</div>' + bang_html(["Món", "Bán"], [[esc(ten.get(m, m)), so_vn(v)] for m, v in q.items()])
    ve(f'<div class="the"><div class="hd-ten">{dau}</div>{bang}</div>')


def _dong_mon(h, r):
    sl = lambda x: esc(luong(x, r["don_vi"], r["ten_nl"]))
    lech = cq.cau_lech(r, h["co_hd"])
    if h["cho_duyet"]:
        nhan = "chờ duyệt"
    elif not h["da_ve"]:
        nhan = f'giao {ngay_ngan(h["ngay_giao"])}'
    elif r["nhan"] is None:
        nhan = "không về"
    else:
        nhan = sl(r["nhan"])
    if not h["da_ve"]:
        ket = ""
    elif not h["co_hd"]:
        ket = "chưa có hóa đơn"
    elif not r["co_hd"]:
        ket = '<b class="hm-loi">chưa thấy trên hóa đơn</b>'
    elif lech:
        ket = f'<b class="hm-loi">{"thiếu" if r["lech"] < 0 else "dư"} {sl(abs(r["lech"]))}</b>'
    else:
        ket = "đúng"
    return [esc(r["ten_nl"]), _lien(sl(r["so_luong"])) if r["so_luong"] else "không đặt", _lien(nhan), ket]


def khoi_doi_chieu(tua, phu, neo, cac, trong):
    ve(tieu_muc("", tua, phu, neo))
    if not cac:
        return ve(f'<div class="the"><div class="noi-dung">{trong}</div></div>')
    for c in so_sach.gom_chuyen(cac):
        if len(c["cac"]) > 1:
            ve(f'<div class="the" style="margin-bottom:12px">{cq.bang_chuyen(c)}</div>')
    for h in cac:
        ve(f'<div class="the" style="margin-bottom:12px">{cq.dau_don(h)}{bang_html(["Món", "Đặt", "Nhận", "So lại"], [_dong_mon(h, r) for r in h["dong"]])}</div>')


def khoi_kho(d, hom_nay):
    """Sổ kho của ngày đó, tính lại từ đơn, hóa đơn và số bán (kể cả hóa đơn nhập trễ)."""
    ve(tieu_muc("", "Kho cuối ngày", ngay_day_du(d), "xem-kho"))
    t = so_sach.the_kho(hom_nay)
    t = t[t["ngay"] == d]
    o = lambda r, x: _lien(esc(luong(x, r.don_vi, r.ten_nl, True))) if x >= 0.05 else "·"
    if d == MOC:
        bang = '<div class="chu-thich">Ngày đầu tiên vào sổ, chỉ có số tồn chốt cuối ngày.</div>' + bang_html(["Món", "Còn"], [[esc(r.ten_nl), esc(luong(r.ton_hien_tai, r.don_vi, r.ten_nl, True))] for r in t.itertuples()])
    else:
        con = lambda r: _lien(esc(luong(r.ton_hien_tai, r.don_vi, r.ten_nl, True))) + (f'<br><b class="hm-loi">hụt {esc(luong(r.thieu, r.don_vi, r.ten_nl, True))}</b>' if r.thieu > EPS else "") + (
            f'<br>kiểm kho {"+" if r.dieu_chinh > 0 else "-"}{esc(luong(abs(r.dieu_chinh), r.don_vi, r.ten_nl, True))}' if abs(r.dieu_chinh) > EPS else "")
        bang = bang_html(["Món", "Nhập", "Dùng", "Bỏ", "Còn"], [[esc(r.ten_nl), o(r, r.nhap), o(r, r.da_dung), o(r, r.huy), con(r)] for r in t.itertuples()])
    ve(f'<div class="the">{bang}</div>')


def hien_thi(d, hom_nay):
    thanh_ngay(d, hom_nay)
    hanh = cq.lay("Đơn đặt hàng", so_sach.hanh_trinh, hom_nay) or []
    don = doc("DonDeXuat")
    bo = don[(don["trang_thai"] == "da_bo") & (don["ngay_lap"].astype(str).str[:10] == str(d))] if len(don) else don
    loi_tat([("xem-don", "Đơn tối đó"), ("xem-nhan", "Hàng nhận"), ("xem-ban", "Đoán và bán"), ("xem-kho", "Kho")])
    trong = (f"Đơn tối này có {len(bo)} món, {tien(pd.to_numeric(bo['thanh_tien'], errors='coerce').sum())}, nhưng không được duyệt nên đã bỏ, không gửi cho ai." if len(bo) else
             "Kho đủ dùng nên tối này không đặt gì." if cq._da_chay_toi_nay(d) else "Tối này agent chưa chạy nên không có đơn.")
    cq.lay("Đơn tối đó", khoi_doi_chieu, "Đơn đặt tối đó", f"đặt tối {ngay_ngan(d)}, so với lúc nhận", "xem-don", [h for h in hanh if h["ngay_lap"] == d], trong)
    cq.lay("Hàng nhận", khoi_doi_chieu, "Hàng nhận trong ngày", f"giao sáng {ngay_ngan(d)}", "xem-nhan",
           [h for h in hanh if h["ngay_giao"] == d and h["da_ve"]], "Ngày này không có chuyến hàng nào.")
    cq.lay("Đoán và bán", khoi_ban, d)
    cq.lay("Kho", khoi_kho, d, hom_nay)
    ve(chan_trang("Số ở đây đọc từ sổ của quán và do Python tính."))
