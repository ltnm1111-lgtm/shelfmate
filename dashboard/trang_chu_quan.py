"""TRANG 1 · CHỦ QUÁN. Giúp chủ quán quyết định duyệt đơn tối nay trong vài giây.

Thứ tự: kết luận (nên duyệt hay không) → vì sao (kho → dự báo → đề xuất → ngân sách) → chi tiết từng phần.
Chỉ ĐỌC dữ liệu (qua chung.doc → luu_tru.doc_bang). Số liệu do Python tính, không gọi AI.
"""
import os
import re
from collections import Counter
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import cau_hinh
import chung
import phong
import so_sach
import zalo
from agents import du_bao, kiem_soat, tu_van
from chung import MAU, THU_DAY, THU_NGAN, cau_ngan, doc, doc_hoac_rong, esc, ngay_day_du, ngay_ngan, nhan, nhan_muc, num, \
    so_gon, so_vn, tien
from mo_phong import ton_kho, viec_nen
from giao_dien import CHU_O_NGAY, chan_trang, cuon_toi, hero, ic, loi_tat, o_icon, o_ngay, tieu_muc, thanh, ten_icon, ve

SO_NGAY_SAP_HET = 2       # không đủ dùng 2 ngày tới → "sắp hết", cùng mốc với agent Mua hàng
NGAY_THANG = 7            # thanh tiến độ kho: đầy = đủ dùng 7 ngày
MUC_NHAN = {"on": "Ổn", "de_y": "Để ý", "can_sua": "Cần sửa"}


def lay(ten_o: str, ham, *args):
    """Lấy dữ liệu 1 phần; lỗi thì báo vàng nhẹ nhàng và trả None để các phần khác vẫn hiện."""
    try:
        return ham(*args)
    except Exception as e:
        st.warning(f"Chưa lấy được dữ liệu “{ten_o}”: {e}")
        return None


# ------------------------------------------------------------------ lấy và tính dữ liệu
def _ten_ncc() -> dict:
    ncc = doc_hoac_rong("NhaCungCap")
    return ncc.set_index("ma_ncc")["ten_ncc"].to_dict() if {"ma_ncc", "ten_ncc"} <= set(ncc.columns) else {}


def xem_thu() -> bool:
    """Web công khai: không có khung chat, quán chạy ngày giả lập và sổ đơn còn trống → cho khách xem đơn agent lập."""
    return os.getenv("SHELFMATE_CHAT") != "1" and bool(cau_hinh.NGAY_GIA_LAP) and doc("DonDeXuat").empty


@st.cache_data(show_spinner="Đội agent đang lập đơn...", ttl=3600)
def _don_xem_thu(hom_nay) -> pd.DataFrame:
    """Gọi đúng 3 agent Dự báo → Mua hàng → Kiểm soát, chỉ tính chứ không ghi vào sổ."""
    from agents import mua_hang
    from mo_phong.ton_kho import doc_ton_kho
    du_bao = chung.du_bao_7_ngay(hom_nay + timedelta(days=1), mua_hang.SO_NGAY_CAN_DU_BAO)
    don = kiem_soat.soat(mua_hang.lap_don(du_bao, doc_ton_kho(hom_nay), hom_nay))
    return pd.DataFrame([{**d, "ma_don": f"D{hom_nay:%Y%m%d}", "ngay_lap": str(hom_nay), "trang_thai": "cho_duyet"} for d in don])


def don_cho_duyet() -> pd.DataFrame:
    if xem_thu():
        return _don_xem_thu(cau_hinh.hom_nay())
    don = doc("DonDeXuat")
    if "trang_thai" not in don.columns:
        return don.iloc[0:0].copy()
    return don[don["trang_thai"] == "cho_duyet"].copy()


def da_gui_ncc(hom_nay) -> set:
    """Mã nguyên liệu đã đặt, đang chờ giao (đơn đã duyệt/đã gửi, ngày giao sau hôm nay)."""
    don = doc("DonDeXuat")
    if don.empty or not {"trang_thai", "ngay_giao", "ma_nl"} <= set(don.columns):
        return set()
    giao = pd.to_datetime(don["ngay_giao"], errors="coerce")
    return set(don.loc[don["trang_thai"].isin(["da_duyet", "da_gui"]) & (giao > pd.Timestamp(hom_nay)), "ma_nl"])


def chua_gui_duoc(hom_nay) -> int:
    """Số món đã duyệt nhưng tin chưa tới nhà cung cấp."""
    don = doc("DonDeXuat")
    if don.empty or not {"trang_thai", "ngay_giao"} <= set(don.columns):
        return 0
    giao = pd.to_datetime(don["ngay_giao"], errors="coerce")
    return int(((don["trang_thai"] == "da_duyet") & (giao > pd.Timestamp(hom_nay))).sum())


KENH = "khung chat góc phải" if os.getenv("SHELFMATE_CHAT") == "1" else "Telegram"


def phan_tich_don(cho: pd.DataFrame, ncc: dict):
    """Tóm tắt đơn chờ duyệt: tổng tiền, số dòng cần sửa/để ý, danh sách việc (câu Kiểm soát đã rút gọn)."""
    if cho is None or cho.empty:
        return None
    tt = num(cho["thanh_tien"]).fillna(0)
    muc = cho["muc"] if "muc" in cho.columns else pd.Series("on", index=cho.index)
    co_co = cho[muc.isin(["canh_bao", "chan"])]
    cau_cua = {i: cau_ngan(r.get("ly_do_soat", ""), r.get("ten_nl", ""), ncc) for i, r in co_co.iterrows()}
    dem = Counter(c for cs in cau_cua.values() for c in set(cs))
    chung_ca_don = []
    if len(co_co) >= 2:      # câu giống nhau ở mọi dòng (vd. vượt ngân sách) gộp thành "Cả đơn"
        chung_ca_don = [c for c in next(iter(cau_cua.values())) if dem[c] == len(co_co)]
    muc_ca_don = "chan" if (co_co["muc"] == "chan").any() else "canh_bao"
    viec = [(muc_ca_don, "Cả đơn", c) for c in chung_ca_don]
    for i, r in co_co.iterrows():
        rieng = [c for c in cau_cua[i] if c not in chung_ca_don]
        if rieng:
            viec.append((r["muc"], r.get("ten_nl", ""), "; ".join(rieng)))
    ngay_giao = None
    if "ngay_giao" in cho.columns:
        g = pd.to_datetime(cho["ngay_giao"], errors="coerce").dropna()
        ngay_giao = g.min() if len(g) else None
    return {"tong": float(tt.sum()), "so_don": cho["ma_don"].nunique() if "ma_don" in cho.columns else 1,
            "so_dong": len(cho), "so_ncc": cho["ma_ncc"].nunique() if "ma_ncc" in cho.columns else 1,
            "n_chan": int((muc == "chan").sum()), "n_cb": int((muc == "canh_bao").sum()),
            "viec": viec, "ngay_giao": ngay_giao}


def _ton_that(hom_nay):
    """Cùng cách tính với đội agent (mo_phong/ton_kho.py). None = chưa có đơn hay hóa đơn nào để tính."""
    don, nhap = doc("DonDeXuat"), doc("NhapKho")
    co_don = "trang_thai" in don and don["trang_thai"].isin(["da_duyet", "da_gui"]).any()
    co_nhap = "cong_kho" in nhap and (num(nhap["cong_kho"]).fillna(0) > 0).any()
    if not (co_don or co_nhap):
        return None
    try:
        return _tinh_ton(hom_nay, nhap.to_csv(), don.to_csv(), ton_kho.dang_ban_ngay(hom_nay), phong.ma()).set_index("ma_nl")
    except Exception as loi:
        print("⚠️ Dashboard chưa tính được tồn mới, đang hiện tồn đầu kỳ:", loi)
        return None


@st.cache_data(show_spinner=False, max_entries=30)
def _tinh_ton(hom_nay, nhap, don, ban_ngay, ma_phong):          # ban_ngay, ma_phong chỉ để nhớ riêng từng ca, từng khách
    from mo_phong.ton_kho import xem_ton
    return xem_ton(hom_nay)


def kho_hom_nay(hom_nay) -> pd.DataFrame:
    """Tồn agent đang dùng (đơn đã giao + hóa đơn đã nhập). Chưa có đơn hay hóa đơn nào thì lấy TonKhoBanDau; nếu TonKhoTheoNgay có ngày ≤ hôm nay thì lấy tồn cuối ngày gần nhất (ShelfMate)."""
    d = doc("TonKhoBanDau").copy().merge(doc("NguyenLieu")[["ma_nl", "han_dung_ngay"]], on="ma_nl", how="left")
    tk = doc("TonKhoTheoNgay")
    if {"ngay", "chinh_sach", "ma_nl", "ton_cuoi_ngay"} <= set(tk.columns):
        ngay = pd.to_datetime(tk["ngay"], errors="coerce")
        t = tk[(tk["chinh_sach"] == chung.KEY_SHELF) & (ngay <= pd.Timestamp(hom_nay))]
        if not t.empty:
            moi_nhat = pd.to_datetime(t["ngay"]).max()
            moi = t[pd.to_datetime(t["ngay"]) == moi_nhat].set_index("ma_nl")["ton_cuoi_ngay"]
            d["ton_hien_tai"] = d["ma_nl"].map(moi).fillna(d["ton_hien_tai"])
    that = _ton_that(hom_nay)
    if that is not None:
        for cot in ("ton_hien_tai", "dang_ve"):
            d[cot] = d["ma_nl"].map(that[cot]).fillna(d[cot])
        d["lo"] = d["ma_nl"].map(that["lo"])
    else:
        from mo_phong.ton_kho import MOC, doc_ton_kho
        if hom_nay == MOC:
            d["lo"] = d["ma_nl"].map(doc_ton_kho(hom_nay).set_index("ma_nl")["lo"])
    dung = num(d["dung_tb_ngay_theo_don_vi_mua"])
    d["ton"] = num(d["ton_hien_tai"])
    d["du_ngay"] = d["ton"] / dung.where(dung > 0)
    d["sap_hu"] = 0.0
    try:                                # cùng dự báo, cùng cách đếm với agent Mua hàng nên hai bên không nói ngược nhau
        from agents.mua_hang import du_dung_may_ngay, sap_hu
        db = chung.du_bao_7_ngay(ton_kho.ngay_chot(hom_nay) + timedelta(days=1))      # ca ngày thì hôm nay còn phải bán
        d["du_ngay"] = d["ma_nl"].map(du_dung_may_ngay(db, d)).fillna(d["du_ngay"])
        d["sap_hu"] = d["ma_nl"].map(sap_hu(db, d)).fillna(0.0)
    except Exception as loi:
        print("⚠️ Trang kho chưa dùng được dự báo, tạm tính theo mức dùng trung bình:", loi)

    def tinh_trang(r):
        if pd.notna(r["du_ngay"]) and r["du_ngay"] < SO_NGAY_SAP_HET - 1e-6:
            return "het"
        if r["sap_hu"] >= 0.05:
            return "hu"          # có lô sẽ hết hạn trước khi kịp dùng
        return "on"
    d["tinh_trang"] = d.apply(tinh_trang, axis=1)
    return d.sort_values("du_ngay", na_position="last")


def tien_tuan(hom_nay) -> dict:
    ngan_sach, nguon = kiem_soat._ngan_sach_tuan(hom_nay, doc("BanHang"), doc("DanhMucMon"))   # cùng hàm với Kiểm soát
    da_chi = kiem_soat._da_duyet_trong_tuan(hom_nay, doc("DonDeXuat"))                        # cùng cách tính "đã duyệt"
    if ngan_sach <= 0:
        raise ValueError("ngân sách tuần bằng 0")
    return {"ngan_sach": ngan_sach, "nguon": nguon, "da_chi": da_chi}


def trang_thai_ngan_sach(ty_le: float) -> str:
    return "on" if ty_le < 1 else ("de_y" if ty_le <= 1.3 else "can_sua")


# ------------------------------------------------------------------ vẽ từng khối
def khoi_hero(hom_nay):
    gia_lap = " (ngày giả lập)" if getattr(cau_hinh, "NGAY_GIA_LAP", "") else ""
    ve(hero("Sổ tay chủ tiệm", esc(cau_hinh.TEN_QUAN),
            f"{THU_DAY[hom_nay.weekday()]} {ngay_day_du(hom_nay)}{gia_lap} · cập nhật {cau_hinh.bay_gio():%H:%M}",
            [("croissant", 68, 40), ("cupcake", 84, 46), ("banh_lat", 68, 40)]))
    if xem_thu():
        ve('<div class="the" style="margin:14px 0"><div class="noi-dung"><b>ShelfMate</b> là đội 5 trợ lý lo việc đặt nguyên liệu cho quán bánh, quán cà phê nhỏ. '
           'Mỗi tối đội đoán ngày mai bán bao nhiêu, soạn sẵn đơn, chủ quán chỉ cần xem và duyệt. Trang này là thứ chủ quán nhìn thấy.</div></div>')
    elif cau_hinh.DANG_DEMO:
        may_thoi_gian(hom_nay)
        if phong.NHIEU_NGUOI:
            _huong_dan(hom_nay)
    elif st.button("Làm mới"):
        st.cache_data.clear()
        st.rerun()


def _da_chay_toi_nay(hom_nay) -> bool:
    """Đội agent đã chạy tối nay chưa (kể cả tối kho đủ, không có đơn nào)."""
    nk = doc("NhatKy")
    return bool(len(nk)) and bool(((nk["ai"] == "kiem_soat") & nk["luc"].astype(str).str.startswith(str(hom_nay))).any())


def _chon_ngay_cu(khoa, hom_nay):
    """Chọn ngày đã qua trên lịch = xem lại ngày đó."""
    if st.session_state[khoa] and st.session_state[khoa] < hom_nay:
        st.session_state["xem_ngay"] = st.session_state[khoa]


@st.cache_data(show_spinner=False)
def _ngay_nghi():
    from mo_phong import ngay_bat_ki
    return ngay_bat_ki.ngay_nghi()


def cho_viec_nen():
    """app.py gọi trước khi vẽ trang. Đang dựng sổ thì chỉ hiện tiến độ, không vẽ gì khác, để không ai đọc hay ghi vào sổ dở."""
    if viec_nen.dang_chay():
        with st.container(key="cho_viec"):
            ve('<div class="muc-ten">Đang chuẩn bị quán</div><div class="noi-dung">Xong thì trang tự mở, bấm chỗ khác cũng không sao.</div>')
            _tien_do()
        st.stop()
    loi = viec_nen.lay_ket_qua()
    if loi is None:
        return
    if loi:
        import thong_bao
        thong_bao.vao_hop_thu("bot", loi)
        st.session_state["chat_dang_mo"] = True
        st.toast(loi)
        return
    _xong_dieu_khien("")


@st.fragment(run_every=1)
def _tien_do():
    if not viec_nen.dang_chay():
        st.rerun()
    phan, chu = viec_nen.tien_do()
    st.progress(phan, chu)


def _xong_dieu_khien(loi, nhay=True):
    """Vừa đổi ngày của quán xong: vẽ lại cả trang, hộp thoại tự đóng. Có lỗi thì báo ngay trong hộp thoại."""
    if loi:
        st.error(loi)
        return
    st.cache_data.clear()
    for k in ("vua_ghi", "xem_ngay", "bo_phieu"):
        st.session_state.pop(k, None)
    st.session_state["chat_dang_mo"] = True
    if nhay:
        st.session_state["nhay_toi"] = "toi-nay"
    st.rerun()


@st.dialog("Demo một ngày bất kì")
def chon_ngay_demo():
    """Thầy chỉ ngày nào cũng chạy được: dựng sổ tới tối hôm trước (3/7 thì đúng tối 3/7), từ đó đi tiếp như thường."""
    from mo_phong import ngay_bat_ki as nb
    chon = st.date_input("Muốn xem ngày nào?", date(2022, 8, 18), min_value=date(2021, 1, 1), max_value=date(2030, 12, 31), format="DD/MM/YYYY", key="ngay_demo")
    d, vi = nb.quy_ngay(chon)
    if vi:
        ve(f'<div class="nhac" style="margin:0 0 10px">{esc(vi)}</div>')
    toi = nb.toi_mo(d)
    ve((f'<div class="noi-dung">Mở thẳng <b>tối {ngay_ngan(d)}</b>, tối đầu tiên của sổ. Duyệt đơn xong bấm Sang ngày mai là tới sáng {ngay_ngan(d + timedelta(days=1))}.</div>' if toi == d else
        f'<div class="noi-dung">Bắt đầu từ <b>tối {ngay_ngan(toi)}</b> để duyệt đơn giao sáng hôm sau. '
        f'Bấm Sang ngày mai là tới <b>{THU_DAY[d.weekday()].lower()} {ngay_ngan(d)}</b>: nhận hàng, rồi Tới 21h chốt ngày.</div>')
       + (f'<div class="noi-dung"><b>Ngày {ngay_ngan(d)} tiệm đóng cửa</b>, bán 0 cái. Vẫn nhận hàng và chốt ngày được.</div>' if d in _ngay_nghi() else "")
       + '<div class="chu-thich" style="margin-top:10px"><b>Thật:</b> số bán từng ngày. <b>Giả lập:</b> các đêm trước đó coi như anh/chị duyệt đơn, nhà cung cấp giao đủ, tiền trả đều mỗi tuần; phiếu giao do app vẽ. '
         + ('Sổ đang dùng sẽ được thay bằng sổ mới.</div>' if phong.NHIEU_NGUOI else 'Sổ đang dùng được cất vào thư mục so_da_luu.</div>'))
    if st.button(f"Mở tối {ngay_ngan(d)}" if toi == d else f"Mở để demo ngày {ngay_ngan(d)}", key="mo_ngay_demo", type="primary"):
        viec_nen.bat_dau(lambda bao: nb.dung_toi(d, bao))       # chạy nền: bấm chỗ khác giữa chừng cũng không làm dở sổ
        st.rerun()


@st.dialog("Thêm cho buổi demo")
def them_dieu_khien(hom_nay):
    from bot import xu_ly
    from mo_phong import dong_ho
    if hom_nay < dong_ho.NGAY_CUOI:
        ve('<div class="hd-ten">Tua nhanh</div><div class="chu-thich">Đi tiếp từ sổ đang có. Các đêm ở giữa coi như anh/chị duyệt đơn.</div>')
        dich = st.date_input("Tua tới tối", min(hom_nay + timedelta(days=7), dong_ho.NGAY_CUOI), min_value=hom_nay + timedelta(days=1), max_value=dong_ho.NGAY_CUOI, format="DD/MM/YYYY", key="tua_dich")
        if st.button("Tua", key="tua", icon=":material/fast_forward:"):
            viec_nen.bat_dau(lambda bao: dong_ho.tua_toi(dich, bao), "Đang tua...")
            st.rerun()
    ban_ngay = ton_kho.dang_ban_ngay(hom_nay)
    ve('<div class="hd-ten cach-nho2">Thử đơn sai 900 kg bột</div><div class="chu-thich">Xem Kiểm soát chặn đơn vô lý.' + (" Chỉ thử được trong ca đêm." if ban_ngay else "") + "</div>")
    if st.button("Thử đơn sai", key="thu_don_sai", icon=":material/science:", disabled=ban_ngay):
        tra = xu_ly.xu_ly_chu("thử đơn lỗi")
        if tra:
            import thong_bao
            thong_bao.vao_hop_thu("bot", tra)
        _xong_dieu_khien("")


@st.dialog("Quay lại tối 03/07?")
def hoi_ve_dau():
    from mo_phong import dong_ho
    ve('<div class="noi-dung">Quán về lại tối đầu tiên, chưa có đơn nào. Bấm Tới 21h là đội soạn đơn lại từ đầu.</div>'
       '<div class="chu-thich" style="margin-top:10px">' + ('Sổ và khung chat của riêng bạn được làm mới, người khác không bị ảnh hưởng.' if phong.NHIEU_NGUOI else 'Sổ đang dùng được cất vào thư mục so_da_luu, không mất. Tin trong khung chat sẽ xóa.') + '</div>')
    if st.button("Quay lại tối 03/07", key="chay_lai", type="primary", icon=":material/restart_alt:"):
        _xong_dieu_khien(dong_ho.chay_lai(), nhay=False)            # đứng yên ở đầu trang, nút kế tiếp là Tới 21h


def nut_ve_dau():
    """Luôn hiện cho chủ quán, sổ đang ở ngày nào, ca nào cũng bấm được. Hỏi lại một lần để khỏi lỡ tay."""
    if st.button("Về tối 03/07", key="ve_dau", icon=":material/restart_alt:"):
        hoi_ve_dau()


def phieu_mau(hom_nay, co_hang):
    """Ca ngày, chỉ khi demo: vẽ phiếu giao khớp đơn sáng nay rồi gửi cho Thủ kho đọc như phiếu thật."""
    from mo_phong import ngay_bat_ki as nb
    if not nb.ve_duoc():
        return
    with st.container(key="the_phieu_mau"):
        ve('<div class="hd-ten">Phiếu giao mẫu cho sáng nay</div><div class="chu-thich">' +
           ("Giả lập: app vẽ phiếu theo đơn đã gửi, chụp như ảnh điện thoại. AI đọc phiếu này như phiếu thật." if co_hang else
            "Sáng nay không có chuyến nào. Giả lập: nhà cung cấp giao một món ngoài đơn, để thử xem app xử lý ra sao.") + "</div>")
        kieu = st.segmented_control("Kiểu phiếu", list(nb.KIEU), format_func=nb.KIEU.get, default="dung", required=True, key="kieu_phieu", label_visibility="collapsed") if co_hang else "dung"
        khoa, giu = (str(hom_nay), kieu), st.session_state.get("bo_phieu")
        a, b = st.columns(2, gap="small", vertical_alignment="bottom")
        gui, tai = a.button("Gửi vào khung chat", key="gui_phieu_mau", type="primary", icon=":material/send:", width="stretch"), None
        if not giu or giu[0] != khoa:
            tai = b.button("Vẽ rồi tải PDF", key="ve_phieu_mau", icon=":material/draw:", width="stretch")
        if (gui or tai) and (not giu or giu[0] != khoa):
            try:
                with st.spinner("Đang vẽ phiếu..."):
                    giu = khoa, nb.ve_bo_phieu(hom_nay, kieu)
            except Exception as loi:
                print("⚠️ Chưa vẽ được phiếu mẫu:", loi)
                st.error("Chưa vẽ được phiếu. Anh/chị gửi ảnh phiếu có sẵn vào khung chat giúp em.")
                return
            st.session_state["bo_phieu"] = giu
        ten = f"phieu_giao_{hom_nay:%d%m}_{kieu}.pdf"
        if gui:
            st.session_state.update(chat_gui_tep=[TepGui(ten, giu[1])], chat_dang_mo=True)
        elif giu and giu[0] == khoa:
            if tai:
                st.rerun()
            b.download_button("Tải PDF", giu[1], ten, icon=":material/download:", key="tai_phieu_mau", width="stretch")


class TepGui:
    """Giống tệp người dùng tải lên: có name và getvalue()."""
    def __init__(self, name, du_lieu):
        self.name, self.getvalue = name, lambda: du_lieu


BUOC_THU = ["Nhập mã ở khung chat góc phải", "Bấm <b>Tới 21h</b>: đội agent soạn đơn cho sáng mai", "Trong khung chat, xem đơn rồi bấm <b>Duyệt</b>",
            "Đóng vai nhà cung cấp: bấm <b>Đồng ý</b> hoặc <b>Báo hết 1 món</b>", "Bấm <b>Sang ngày mai</b>: hàng về",
            "Ở ô phiếu giao mẫu, chọn kiểu phiếu rồi <b>Gửi vào khung chat</b>, AI đọc và so với đơn", "Bấm <b>Đúng</b>, chốt phần giao sai, rồi <b>Tới 21h</b> cho vòng kế tiếp"]


def _huong_dan(hom_nay):
    """Bản web: người mở link lần đầu không có ai ngồi cạnh chỉ."""
    with st.expander(f"Thử một vòng trong {len(BUOC_THU) - (not cau_hinh.MA_WEB)} bước", expanded=hom_nay == ton_kho.MOC, icon=":material/route:"):
        ve('<ol class="noi-dung" style="margin:0;padding-left:22px;line-height:1.75">' + "".join(f"<li>{b}</li>" for b in (BUOC_THU if cau_hinh.MA_WEB else BUOC_THU[1:])) + "</ol>"
           '<div class="chu-thich" style="margin-top:8px">Sổ này là của riêng anh/chị, bấm sai cứ chọn “Về tối 03/07” để làm lại. Tin cho nhà cung cấp hiện trong khung chat'
           + (", muốn thử Zalo thật thì bấm Mời nhà cung cấp kết nối Zalo ở đó." if zalo.bat() else ", không gửi Zalo thật.")
           + " Lâu không dùng hoặc web khởi động lại thì sổ thử mất, bắt đầu lại từ tối 3/7.</div>")


def may_thoi_gian(hom_nay):
    """Chỉ hiện khi --demo: cho quán sống tiếp từng ngày trên số bán thật, agent tự lập đơn mỗi tối."""
    if chung.vai() != "chu":
        if chung.vai() is None and not phong.NHIEU_NGUOI:
            ve('<div class="chu-thich">Mở khung chat và nhập mã chủ quán để tua ngày.</div>')
        return
    from mo_phong import dong_ho
    loi = None                          # None = chưa bấm gì
    d = chung.doc("DonDeXuat")
    cho = len(d) and (d["trang_thai"] == "cho_duyet").any()      # còn đơn chờ thì nút nổi nhất phải là duyệt đơn, không phải sang ngày
    with st.container(key="tua_ngay", horizontal=True, vertical_alignment="center", gap="small"):
        if not _da_chay_toi_nay(hom_nay):
            if st.button("Tới 21h", key="toi_21h", type="primary", icon=":material/bedtime:"):
                with st.spinner("Đội agent đang soạn đơn..."):
                    dong_ho.vong_21h.chay_vong(hom_nay)
                    st.cache_data.clear()                    # làm trong này: lỡ bấm chỗ khác thì trang sau vẫn đọc sổ mới
                st.session_state["chat_dang_mo"] = True      # mở sẵn khung chat: tin đơn kèm nút Duyệt nằm ở đó
                loi = ""
        elif st.button("Sang ngày mai", key="sang_ngay", type="secondary" if cho else "primary", icon=":material/light_mode:", disabled=hom_nay >= dong_ho.NGAY_CUOI):
            with st.spinner("Đang mở cửa ngày mới..."):
                loi = dong_ho.sang_ngay_moi()
                st.cache_data.clear()
            st.session_state["nhay_toi"] = "toi-nay"
        if hom_nay > dong_ho.ton_kho.MOC:
            with st.popover("Xem lại ngày cũ", icon=":material/history:"):
                khoa, qua = f"tua_{hom_nay}", hom_nay - timedelta(days=1)
                st.button(f"Hôm qua, {ngay_ngan(qua)}", key="xem_hom_qua", on_click=lambda: st.session_state.update(xem_ngay=qua))
                st.date_input("Hoặc chọn ngày", value=None, min_value=dong_ho.ton_kho.MOC, max_value=qua, format="DD/MM/YYYY", key=khoa, on_change=_chon_ngay_cu, args=(khoa, hom_nay))
        if st.button("Demo ngày bất kì", key="mo_demo", icon=":material/event:"):
            chon_ngay_demo()
        nut_ve_dau()
        if st.button("Thêm", key="mo_them", icon=":material/more_horiz:"):
            them_dieu_khien(hom_nay)
    if loi:
        import thong_bao
        thong_bao.vao_hop_thu("bot", loi)
    if loi is not None:
        chung.doc.clear()
        st.rerun()


def dai_ca(ban_ngay, gon=False) -> str:
    """Hai ca trong ngày: ai làm việc gì. Ca đang làm thì sáng lên, None = chỉ giới thiệu. gon = một dòng, để việc cần quyết lên cao."""
    ca = lambda bat, ten, viec: f'<div class="ca{" ca-dang" if bat else ""}{" ca-gon" if gon else ""}"><b>{ten}</b>{"<span>đang làm</span>" if bat else ""}<div>{viec}</div></div>'
    return ('<div class="hai-ca">' + ca(ban_ngay, "☀️ Ca ngày", "Nhận hàng, sửa kho" if gon else "Thủ kho nhận hàng, đọc phiếu, sửa kho. Liên lạc báo hàng giao sai.")
            + ca(ban_ngay is False, "🌙 Ca đêm, 21h", "Soạn đơn, duyệt, gửi đơn" if gon else "Dự báo, Mua hàng, Kiểm soát soạn đơn. Anh/chị duyệt, Liên lạc gửi đơn.") + "</div>")


def khoi_ca_ngay(hanh, hom_nay):
    """Kết luận của ca ngày: còn chờ phiếu nào, còn phần giao sai nào chưa chốt. Chưa nói gì tới đơn mới."""
    ve_ = [h for h in hanh if h["ngay_giao"] == hom_nay and h["da_ve"]]
    ban = so_sach.da_nhap_ban(hom_nay)
    toi = f"Đã có số bán hôm nay: {so_vn(ban)} cái. Bấm Tới 21h để trừ kho và soạn đơn mới." if ban is not None else "Tới 21h đội ca đêm chốt số bán rồi soạn đơn mới."
    cho, lech = list({h["ma_ncc"]: h for h in ve_ if not h["co_hd"]}.values()), [h for h in ve_ if h["co_hd"] and h["lech"] and not h["da_bao"]]
    if lech:
        muc, dau, phu = "de_y", f"Có {len(lech)} nơi giao sai, cần chốt", "Kho đã ghi đúng số nhận thật. Anh/chị chọn cách xử lý với nhà cung cấp, em nhắn giúp."
    elif cho:
        muc, dau, phu = "de_y", f"Đang chờ {len(cho)} phiếu giao hàng", "Hàng tới thì gửi ảnh phiếu vào khung chat. Thủ kho so với đơn rồi sửa kho ngay."
    elif ve_:
        muc, dau, phu = "on", "Hàng sáng nay đã vào kho xong", toi
    else:
        muc, dau, phu = "on", "Hôm nay không có hàng về", toi
    viec = "".join(f'<div class="viec"><span class="cham" style="background:{MAU["de_y"]}"></span><div class="noi-dung"><span class="dam">{esc(h["ten"])}:</span> {cau}</div></div>'
                   for ds, cau in ((lech, "giao sai, chưa chốt"), (cho, "chờ phiếu giao")) for h in ds)
    ve(f'<div class="qd qd-{muc}" id="toi-nay"><div class="qd-dau"><div class="tieu-the">Việc ban ngày</div>{nhan(muc, MUC_NHAN[muc])}</div>'
       f'<div class="qd-tieu-de">{dau}</div><div class="noi-dung">{phu}</div>{viec}</div>')
    if cau_hinh.DANG_DEMO and chung.vai() == "chu" and os.getenv("SHELFMATE_CHAT") == "1" and (cho or not ve_):
        phieu_mau(hom_nay, bool(cho))
    if (lech or cho) and os.getenv("SHELFMATE_CHAT") == "1" and not st.session_state.get("chat_dang_mo"):
        st.button("Mở khung chat để gửi phiếu" if not lech else "Mở khung chat", key="mo_chat", type="primary", on_click=lambda: st.session_state.update(chat_dang_mo=True))


def chot_lech(h):
    """Gọi lại câu hỏi chốt hàng giao sai vào khung chat, phòng khi tin cũ đã trôi mất."""
    import thong_bao
    from bot import xu_ly
    thong_bao.NGUOI.set("chu")
    tra = xu_ly.chot_tu_so(h)
    if tra:
        thong_bao.vao_hop_thu("bot", tra)
    st.session_state["chat_dang_mo"] = True


def nut_chot(h, khoa):
    if h["co_hd"] and h["lech"] and not h["da_bao"] and chung.vai() == "chu" and os.getenv("SHELFMATE_CHAT") == "1":
        st.button("Chốt phần giao sai", key=f"{khoa}_{h['ma_don']}_{h['ma_ncc']}", type="primary", on_click=chot_lech, args=(h,))


def khoi_quyet_dinh(don, kho, tt, da_gui=frozenset(), ket=0):
    """Kết luận lớn: nên duyệt, nên sửa, hay chưa có việc. Có đơn thì kèm số tiền, ngân sách, ngày giao và việc cần làm."""
    chua_dat = []
    if kho is not None:
        het = kho[kho["tinh_trang"] == "het"]
        da_dat = set(kho.loc[num(kho["dang_ve"]).fillna(0) > 0, "ma_nl"])
        da_dat |= set(da_gui)
        if don is not None:
            da_dat |= set(don["ma_nl_set"])
        chua_dat = [r["ten_nl"] for _, r in het.iterrows() if r["ma_nl"] not in da_dat]
    pct_sau = None
    if tt and don:
        pct_sau = (tt["da_chi"] + don["tong"]) / tt["ngan_sach"]

    if don is None:
        if ket:
            muc, tieu_de = "de_y", f"Đã duyệt, nhưng {ket} món chưa gửi được"
        elif da_gui:
            muc, tieu_de = "on", f"Đã gửi đơn {len(da_gui)} món cho nhà cung cấp"
        elif chua_dat:
            muc, tieu_de = "de_y", f"Chưa có đơn, nhưng {len(chua_dat)} món sắp hết chưa được đặt"
        else:
            muc, tieu_de = "on", "Tối nay chưa có việc gì cần quyết định"
        phu = (f"Tin chưa tới nhà cung cấp. Lý do nằm trong {KENH}." if ket else "Hàng đang chờ giao. Có gì thay đổi em sẽ báo anh/chị." if da_gui else
               "Bấm “Tới 21h” ở trên để đội agent soạn đơn tối nay." if cau_hinh.DANG_DEMO and not xem_thu() and not _da_chay_toi_nay(cau_hinh.hom_nay()) else
               "Tồn kho đủ, đội agent xem rồi, tối nay không cần đặt." if cau_hinh.DANG_DEMO and not xem_thu() else
               f"Hệ thống sẽ lập đơn đề xuất vào 21h; khi đó anh/chị duyệt hoặc sửa qua {KENH}.")
    elif don["n_chan"]:
        muc, tieu_de = "can_sua", "Chưa nên duyệt đơn này"
        phu = f"Kiểm soát chặn {don['n_chan']} món. Anh/chị sửa đơn rồi hãy duyệt."
    elif don["n_cb"] or chua_dat:
        muc, tieu_de = "de_y", "Duyệt được, nhưng xem kỹ vài điểm"
        phu = "Không có món nào bị chặn, nhưng có điểm Kiểm soát muốn anh/chị biết."
    else:
        muc, tieu_de = "on", "Đơn ổn, anh/chị duyệt được"
        phu = "Kiểm soát không thấy điểm nào bất thường."

    chips = ""
    if don:
        chips += f'<span class="chip-so">{o_icon("gio", "bot", 22, 32)}{don["so_don"]} đơn · {esc(tien(don["tong"]))}</span>'
        if pct_sau is not None:
            chips += f'<span class="chip-so">{o_icon("vi", "hat_de", 22, 32)}Sau khi duyệt dùng {so_vn(pct_sau * 100)}% ngân sách tuần</span>'
        if don["ngay_giao"] is not None:
            chips += f'<span class="chip-so">{o_icon("xe_giao", "hong", 22, 32)}Giao ngày {ngay_ngan(don["ngay_giao"])}</span>'
    viec = ""
    mau_cham = {"chan": MAU["can_sua"], "canh_bao": MAU["de_y"], "de_y": MAU["de_y"], "on": MAU["on"]}
    cac = list(don["viec"]) if don else []
    if chua_dat:
        cac.append(("de_y", "Sắp hết, chưa có trong đơn", ", ".join(chua_dat)))
    for m, ten, cau in cac:
        viec += (f'<div class="viec"><span class="cham" style="background:{mau_cham[m]}"></span>'
                 f'<div class="noi-dung"><span class="dam">{esc(ten)}:</span> {esc(cau)}</div></div>')
    co_chat = os.getenv("SHELFMATE_CHAT") == "1"
    cta = ('<div class="cta">Duyệt, sửa hoặc bỏ đơn ngay trong khung chat bên cạnh.</div>' if co_chat and st.session_state.get("chat_dang_mo") else
           '' if co_chat else '<div class="cta">Mở ' + KENH + ' để Duyệt / Sửa / Bỏ</div>') if don else ""
    if don and xem_thu():
        cta = '<div class="chu-thich" style="margin-top:14px">Bản xem thử: đơn này do đội agent vừa tính. Ở quán thật, chủ quán bấm Duyệt ngay trong khung chat.</div>'
    loai = {"chan": "can_sua", "canh_bao": "de_y"}.get(muc, muc)
    ve(f'<div class="qd qd-{loai}" id="toi-nay"><div class="qd-dau"><div class="tieu-the">Quyết định tối nay</div>{nhan(loai, MUC_NHAN[loai])}</div>'
       f'<div class="qd-tieu-de">{esc(tieu_de)}</div><div class="noi-dung">{esc(phu)}</div>'
       f'<div class="qd-chips">{chips}</div>{viec}{cta}</div>')
    if don and co_chat and not st.session_state.get("chat_dang_mo"):
        st.button("Mở khung chat để duyệt đơn" if chung.vai() != "nv" else "Mở khung chat", key="mo_chat", type="primary", on_click=_mo_chat_duyet)


def _mo_chat_duyet():
    """Mở khung chat. App vừa bật lại thì tin nhắn cũ đã mất, nhắn lại đơn để có nút Duyệt mà bấm."""
    import thong_bao
    from bot import xu_ly
    st.session_state["chat_dang_mo"] = True
    if chung.vai() == "chu" and not any(ma.startswith("duyet:") for t in thong_bao.HOP_THU for hang in t["nut"] or [] for _, ma in hang):
        tra = xu_ly.xu_ly_chu("đơn tối nay")
        if tra:
            thong_bao.vao_hop_thu("bot", tra)


def mo_so_sach(h):
    """Nút dưới mỗi đơn: sang Sổ sách, mở sẵn đúng đơn đó."""
    st.session_state["viec_so"], st.session_state["don_so"] = "don", (h["ma_don"], h["ma_ncc"])


def ly_do_gon(d) -> str:
    """'Tồn 40 kg, 7 ngày tới dùng 278.6 kg + ...' → 'Còn 40 kg, 7 ngày tới cần khoảng 278,6 kg'."""
    cau = str(d.get("ly_do") or "")
    m = re.match(r"Tồn ([\d.]+) (.+?), (\d+) ngày tới dùng ([\d.]+)", cau)
    if not m:
        return re.sub(r"(\d)\.(\d{1,2})(?!\d)", r"\1,\2", cau.split(" → ")[0])
    ton, dv, ngay, can = m.groups()
    return f"Còn {chung.luong(ton, dv, d.get('ten_nl', ''), True)}, {ngay} ngày tới cần khoảng {chung.luong(can, dv, d.get('ten_nl', ''), True)}" + (". Chưa gấp, gom chung chuyến" if "gom chung" in cau else "")


def buoc_don(h) -> str:
    """Bốn chấm: Duyệt, Gửi, Nhận, Trả tiền. Nhân viên không thấy bước trả tiền."""
    dau = {"xong": "✓", "loi": "!", "dang": "●", "cho": ""}
    cac = h["buoc"] if chung.vai() != "nv" else h["buoc"][:3]
    return '<div class="hd-buoc">' + "".join(f'<div class="hb hb-{tt}"><i>{dau[tt]}</i>{esc(chu)}</div>' for tt, chu in cac) + "</div>"


def dau_don(h) -> str:
    tien_don = h["tien_nhan"] if h["da_ve"] and h["co_hd"] else h["tien_dat"]
    return (f'<div class="hd-dau"><div><div class="hd-ten">{esc(h["ten"])}</div><div class="chu-thich">{"Giao bù phần thiếu, hẹn ngày" if h["giao_bu"] else "Đặt tối"} {ngay_ngan(h["ngay_lap"])}, giao sáng {ngay_ngan(h["ngay_giao"])}</div></div>'
            f'<div class="hd-tien">{esc(tien(tien_don))}</div></div>{buoc_don(h)}')


def cau_lech(d, co_hd: bool) -> str:
    """Món này nhận có đúng không. Rỗng = đúng, hoặc chưa có hóa đơn để so."""
    sl = lambda x: chung.luong(x, d["don_vi"], d["ten_nl"])
    if d["nhan"] is None or not co_hd:
        return ""
    if not d["co_hd"]:
        return "chưa thấy trên hóa đơn"
    if not d["so_luong"]:
        return f"giao {sl(d['nhan'])}, không có trong đơn"
    if d["lech"]:
        return f"đặt {sl(d['so_luong'])}, nhận {sl(d['nhan'])}, {'thiếu' if d['lech'] < 0 else 'dư'} {sl(abs(d['lech']))}"
    return ""


def bang_chuyen(c) -> str:
    """Một nhà cung cấp giao nhiều đơn trong cùng một buổi (đơn mới và hàng bù): bảng tổng phải giao, tách rõ hai phần."""
    sl = lambda d, x: esc(chung.luong(x, d["don_vi"], d["ten_nl"])) if x else "–"
    cot = ["Món", "Đơn mới", "Giao bù", "Tổng"] + (["Đã nhận"] if c["co_hd"] else [])
    dong = [[esc(d["ten_nl"].split(" (")[0]), sl(d, d["moi"]), sl(d, d["bu"]), f"<b>{sl(d, d['tong'])}</b>"] + ([sl(d, d["nhan"])] if c["co_hd"] else []) for d in c["dong"]]
    moi, bu = [sum(h["tien_dat"] for h in c["cac"] if h["giao_bu"] == g) for g in (False, True)]
    ghi = (f"Đơn mới {tien(moi)}" + (", còn chờ duyệt" if c["cho_duyet"] else "") + f". Giao bù {tien(bu)}, đã hẹn rồi nên không tính vào đơn mới." if moi and bu else "Các phần giao bù về chung một buổi.")
    return (f'<div class="hd-dau"><div><div class="hd-ten">{esc(c["ten"])}: tổng giao sáng {ngay_ngan(c["ngay_giao"])}</div>'
            f'<div class="chu-thich">{ghi}</div></div><div class="hd-tien">{esc(tien(c["tien"]))}</div></div>{chung.bang_html(cot, dong)}')


def khoi_don(cac, kho, hom_nay, ncc, cho):
    """Hành trình đơn: đơn chờ duyệt hiện từng món kèm lý do; đơn đang giao và vừa nhận hiện tới bước nào, lệch món gì."""
    from agents.mua_hang import o_ngay as tinh_o
    ve(tieu_muc("", "Đơn đặt hàng", "đang tới bước nào", "don"))
    o = tinh_o(chung.du_bao_7_ngay(hom_nay + timedelta(days=1)), kho, cho.to_dict("records"), hom_nay) if kho is not None and cho is not None and len(cho) else {}
    tong = {}
    chuyen = so_sach.gom_chuyen(cac)
    for c in chuyen:
        if len(c["cac"]) > 1:
            tong[id(c["cac"][0])] = c
    xong = [c for c in chuyen if all(h["da_ve"] and h["co_hd"] and (not h["lech"] or h["da_bao"]) for h in c["cac"])]      # không còn gì phải làm thì gập lại
    con = [c for c in chuyen if c not in xong]
    for nhom in (con, xong):
        if not nhom:
            continue
        with st.expander(f"Đã nhận xong {sum(len(c['cac']) for c in xong)} đơn", expanded=not con, icon=":material/task_alt:") if nhom is xong else st.container():
            for h in [h for c in nhom for h in c["cac"]]:
                if id(h) in tong:
                    c = tong[id(h)]
                    with st.container(key=f"hd_tong_{c['ma_ncc']}_{c['ngay_giao']:%m%d}"):
                        ve(bang_chuyen(c))
                with st.container(key=f"hd_{h['ma_don']}_{h['ma_ncc']}".replace("-", "_")):
                    mon = ""
                    for d in h["dong"]:
                        lech = cau_lech(d, h["co_hd"])
                        if not h["cho_duyet"] and h["da_ve"] and h["co_hd"] and not lech:
                            continue                    # đã nhận thì chỉ nói món có chuyện
                        nhac = "; ".join(cau_ngan(d.get("ly_do_soat", ""), d["ten_nl"], ncc)) if d.get("muc", "on") != "on" and h["cho_duyet"] else ""
                        loi_mon = "hm-loi" if d.get("muc") == "chan" else "hm-y"
                        sl = esc(chung.luong(d["so_luong"], d["don_vi"], d["ten_nl"])) if d["so_luong"] else ""
                        mon += (f'<div class="hm"><div><div class="hang-ten">{esc(d["ten_nl"])}</div>'
                                + (f'<div class="noi-dung hm-loi">{esc(lech[0].upper() + lech[1:])}</div>' if lech else f'<div class="chu-thich">{esc(ly_do_gon(d))}</div>')
                                + (f'<div class="chu-thich {loi_mon}">Để ý: {esc(nhac[:1].lower() + nhac[1:])}</div>' if nhac else "")
                                + f'</div><div><div class="sl">{sl}</div>{o_ngay(o[d["ma_nl"]]) if h["cho_duyet"] and o.get(d["ma_nl"]) else ""}</div></div>')
                    if mon and not h["cho_duyet"] and not (h["da_ve"] and h["co_hd"]):
                        mon = f'<details class="gap"><summary>Xem {len(h["dong"])} món đã đặt</summary>{mon}</details>'
                    cuoi = ""
                    if h["da_ve"] and not h["co_hd"]:
                        cuoi = '<div class="noi-dung">Hàng tới thì gửi ảnh hóa đơn vào khung chat để so với đơn.</div>'
                    elif h["da_bao"]:
                        cuoi = f'<div class="chu-thich">Đã nhắn nhà cung cấp. {esc(h["chot"] or "Phần thiếu tính vào lần đặt sau")}.</div>'
                    ve(dau_don(h) + mon + cuoi)
                    nut_chot(h, "chot")
                    if st.button("Mở đơn này trong Sổ sách", key=f"mo_{h['ma_don']}_{h['ma_ncc']}", on_click=mo_so_sach, args=(h,)) and chung.TRANG_SO_SACH is not None:
                        st.switch_page(chung.TRANG_SO_SACH)
    if any(h["cho_duyet"] for h in cac):
        ve(CHU_O_NGAY)


def kho_doi_hom_nay(hom_nay) -> list:
    """Kho hôm nay đã đổi những gì. Mỗi phần tử: (đã chốt chưa, tiêu đề, các món đã đổi)."""
    h, ra = so_sach.nhap_hang(hom_nay), []
    h = h[h["ngay"] == hom_nay]
    ten, nk, kk = so_sach.ncc()["ten"], doc("NhapKho"), doc("KiemKho")
    gio = lambda d: str(d["luc"].iloc[-1])[11:16]
    for (n, co_hd), g in h.groupby(["ma_ncc", "co_hoa_don"], sort=False):
        mon = ", ".join(f"{r.ten_nl} +{chung.luong(r.sl_giao, r.don_vi, r.ten_nl)}" for r in g.itertuples() if r.sl_giao > 0)
        if co_hd:
            hd = nk[(nk["ma_ncc"] == n) & (nk["ngay_kho"].astype(str).str[:10] == str(hom_nay))]
            ra.append((True, f"Đã nhập kho theo hóa đơn {ten.get(n, 'nhà cung cấp')}" + (f" lúc {gio(hd)}" if len(hd) else ""), mon or "không nhận được món nào"))
        else:
            ra.append((False, f"Tạm cộng theo đơn {ten.get(n, 'nhà cung cấp')}, chưa có hóa đơn", mon))
    if len(kk):
        k = kk[kk["ngay"].astype(str).str[:10] == str(hom_nay)]
        if len(k):
            nl = doc("NguyenLieu").set_index("ma_nl")
            ra.append((True, f"Đã sửa theo kiểm kho lúc {gio(k)}",
                       ", ".join(f"{nl.at[r.ma_nl, 'ten_nl']} từ {chung.luong(r.so_sach, *nl.loc[r.ma_nl, ['don_vi_mua', 'ten_nl']])} thành {chung.luong(r.so_dem, *nl.loc[r.ma_nl, ['don_vi_mua', 'ten_nl']])}" for r in k.itertuples())))
    return ra


def _bao_kho_doi(hom_nay):
    doi = kho_doi_hom_nay(hom_nay)
    dong = "".join(f'<div class="viec"><span class="cham" style="background:{MAU["on" if chot else "de_y"]}"></span><div class="noi-dung"><span class="dam">{esc(dau)}</span>'
                   f'<div class="chu-thich">{esc(mon)}</div></div></div>' for chot, dau, mon in doi)
    if not doi:
        return ve('<div class="kho-doi"><div class="noi-dung">Hôm nay kho chưa có hàng mới và chưa kiểm kho.</div></div>')
    cho = any(not c for c, _, _ in doi)
    ve(f'<div class="kho-doi {"kho-doi-cho" if cho else "kho-doi-xong"}"><div class="dong-dau">{nhan("de_y" if cho else "on", "Chờ hóa đơn" if cho else "Kho đã cập nhật")}'
       f'<span class="noi-dung">Hàng vào kho hôm nay {ngay_ngan(hom_nay)}</span></div>{dong}'
       + ('<div class="chu-thich">Gửi ảnh hóa đơn trong khung chat để chốt đúng số thật nhận.</div>' if cho else "") + "</div>")


def _tai_kho(kho, hom_nay):
    try:
        import phieu
    except ImportError:                      # máy chưa cài reportlab
        return
    st.download_button("Tải kho ra Excel", phieu.excel_kho(kho, hom_nay), f"Kho_{hom_nay:%Y%m%d}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="tai_kho")


def khoi_kho(kho, hom_nay, dat_bu, co_don=False):
    ve(tieu_muc("", "Kho: món cần để ý", f"sáng {ngay_day_du(hom_nay)}, chưa trừ phần bán hôm nay" if ton_kho.dang_ban_ngay(hom_nay) else f"tồn cuối ngày {ngay_day_du(hom_nay)}", "kho"))
    if not xem_thu():
        lay("Kho đã cập nhật", _bao_kho_doi, hom_nay)
    ca = kho[kho["tinh_trang"].isin(["het", "hu"])]

    def dong(r):
        bu = r["ma_nl"] in dat_bu
        tt = r["tinh_trang"]
        chi_tiet = f"còn {esc(chung.luong(r['ton'], r['don_vi_mua'], r['ten_nl'], True))}"
        if pd.notna(r["du_ngay"]):
            chi_tiet += f" · đủ {so_gon(r['du_ngay'], 1)} ngày"
        if tt == "het":
            chip = nhan("on", "Sắp hết · đã đặt bù") if bu else nhan("de_y", "Sắp hết · chưa đặt" if co_don else "Sắp hết · chờ đơn tối nay")
        elif tt == "hu":
            chip = nhan("de_y", "Sắp hư")
            chi_tiet += f" · {esc(chung.luong(r['sap_hu'], r['don_vi_mua'], r['ten_nl'], True))} sẽ hết hạn trước khi kịp dùng"
        else:
            chip = nhan("on", "Ổn")
        mau = MAU["on"] if tt == "on" or (bu and tt == "het") else MAU["de_y"]
        dai = 0 if pd.isna(r["du_ngay"]) else r["du_ngay"] / NGAY_THANG
        return (f'<div class="hang">{o_icon(ten_icon(r["ten_nl"]), "bot", 36, 56)}<div class="hang-than">'
                f'<div class="hang-ten">{esc(r["ten_nl"])}</div><div class="chu-thich">{chi_tiet}</div>'
                f'{thanh(dai, mau)}</div><div>{chip}</div></div>')

    hang = "".join(dong(r) for _, r in ca.iterrows())
    if not hang:
        hang = f'<div class="hang">{o_icon("tich", "hat_de", 28, 50)}<div class="noi-dung">Không có món nào sắp hết hay sắp hư.</div></div>'
    on = kho[kho["tinh_trang"] == "on"]
    con_lai = (f'<details class="gap"><summary>Xem {len(on)} món đang ổn</summary>{"".join(dong(r) for _, r in on.iterrows())}</details>'
               if len(on) else "")
    ve(f'<div class="the">{hang}<div class="chu-thich">Sắp hết = không đủ dùng {SO_NGAY_SAP_HET} ngày tới. '
       f'Sắp hư = có hàng hết hạn trước khi kịp dùng, nên không tính là còn. Thanh đầy = đủ dùng {NGAY_THANG} ngày.</div>{con_lai}</div>')
    lay("Kho ra Excel", _tai_kho, kho, hom_nay)


def khoi_tien(tt, don):
    ve(tieu_muc("", "Tiền tuần này", "tuần từ thứ Hai đến Chủ nhật", "tien"))
    ngan_sach, da_chi = tt["ngan_sach"], tt["da_chi"]
    ty = da_chi / ngan_sach
    sau = (da_chi + don["tong"]) / ngan_sach if don else None
    tr = trang_thai_ngan_sach(ty)
    mau = {"on": MAU["on"], "de_y": MAU["de_y"], "can_sua": MAU["can_sua"]}
    thang = max(1.5, (sau or 0) * 1.06)                       # thước dài tới 150% (hoặc hơn nếu đơn mới vượt xa)
    w = lambda x: f"{x / thang * 100:.2f}%"
    vung = (f'<div class="vung-ok" style="width:{w(1)}"></div><div class="vung-de_y" style="width:{w(0.3)}"></div>'
            f'<div class="vung-can_sua" style="width:{w(thang - 1.3)}"></div>')

    def thuoc(ti_le, mau_tt):
        return f'<div class="thuoc">{vung}<div class="thuoc-da" style="width:{w(min(ti_le, thang))};background:{mau_tt}"></div></div>'
    moc = (f'<div class="moc" style="left:{w(1)};color:{MAU["de_y"]}">Ngân sách</div><div class="vach" style="left:{w(1)};color:{MAU["de_y"]}"></div>'
           f'<div class="moc" style="left:{w(1.3)};color:{MAU["can_sua"]}">Mức chặn</div><div class="vach" style="left:{w(1.3)};color:{MAU["can_sua"]}"></div>')
    thanh_da = f'<div class="chu-thich">Đã chi: {esc(tien(da_chi))} ({so_vn(ty * 100)}%)</div>{thuoc(ty, mau[tr])}'
    thanh_sau = ""
    dong = ""
    if don:
        trs = trang_thai_ngan_sach(sau)
        thanh_sau = (f'<div class="chu-thich">Nếu duyệt đơn tối nay: {esc(tien(da_chi + don["tong"]))} ({so_vn(sau * 100)}%)</div>'
                     f'{thuoc(sau, mau[trs])}')
        dong = f'<span>Nếu duyệt, ngân sách tuần ở mức</span>{nhan(trs, MUC_NHAN[trs])}'
    ghi = (f'Ngân sách = {tt["nguon"].split(" doanh thu")[0]} doanh thu dự kiến tuần này (theo cùng kỳ năm trước).'
           if "cùng kỳ năm trước" in tt["nguon"] else f'Ngân sách = {tt["nguon"]}.')
    ve(f'<div class="the"><div class="dong-dau">{nhan(tr, MUC_NHAN[tr])}<span class="noi-dung">Đã chi</span>'
       f'<span class="so">{esc(tien(da_chi))}</span><span class="noi-dung">/ {esc(tien(ngan_sach))} ({so_vn(ty * 100)}%)</span></div>'
       f'<div class="thuoc-khung">{moc}{thanh_da}{thanh_sau}</div>'
       f'<div class="thuoc-chu"><span>Nền xanh: trong ngân sách · nền vàng: vượt đến 130% · nền hồng: bị chặn</span>{dong}</div>'
       f'<div class="chu-thich">{esc(ghi)}</div></div>')


def loi_khuyen(hom_nay) -> dict:
    return tu_van.tu_van(hom_nay, chung.du_bao_7_ngay(hom_nay + timedelta(days=1)))


ICON_KHUYEN = {"me": "croissant", "nguoi": "chef", "mon": "gio", "gia": "vi", "tien": "xu_huong"}


def khoi_ngay_mai(t):
    """Câu hỏi chủ quán cần trả lời mỗi tối: mai làm bánh gì, mấy cái. So với đúng thứ đó tuần trước cho dễ hình dung."""
    mai, me = t["tu"], t["me"].fillna(0)
    sl = me[mai].round().astype(int).sort_values(ascending=False)
    b = doc("BanHang")
    b = b[pd.to_datetime(b["ngay"]).dt.date == mai - timedelta(days=7)]
    truoc = num(b.set_index("ma_mon")["so_luong"]).fillna(0)
    ban_ngay = mai == cau_hinh.hom_nay()
    ve(tieu_muc("", "Hôm nay làm bánh gì" if ban_ngay else "Ngày mai làm bánh gì", f"{THU_DAY[mai.weekday()]} {ngay_ngan(mai)}", "ngay-mai"))
    if not sl.sum():
        return ve(f'<div class="the"><div class="noi-dung">{"Hôm nay" if ban_ngay else "Ngày mai"} dự kiến không bán, không cần làm bánh.</div></div>')
    co_so = truoc.sum() > 0
    chinh = {m: v for (n, m), v in du_bao.chinh_tay().items() if n == mai}

    def so_sanh(ma, q):
        if ma in chinh:
            them, ly_do = chinh[ma]
            return f'<b>Anh/chị đã {"thêm" if them > 0 else "bớt"} {so_vn(abs(them))}</b>: {esc(ly_do.lower())}'
        if not co_so:
            return ""
        cu = int(truoc.get(ma, 0))
        doi = "như cũ" if q == cu else f"thêm {so_vn(q - cu)}" if q > cu else f"bớt {so_vn(cu - q)}"
        return f'{THU_NGAN[mai.weekday()]} trước bán {so_vn(cu)}, {doi}'
    dong = "".join(f'<div class="lam"><div>{ic(ten_icon(t["mon"].at[m, "ten"]), 34)}</div><div class="hang-than"><div class="hang-ten">{esc(t["mon"].at[m, "ten"])}</div>'
                   f'<div class="chu-thich">{so_sanh(m, q)}</div></div><div class="lam-so">{so_vn(q)}<span> cái</span></div></div>' for m, q in sl.items())
    ve(f'<div class="the"><div class="dong-dau"><span class="noi-dung">Nên làm tổng cộng</span><span class="so">{so_vn(t["theo_ngay"][mai])} cái</span></div>'
       f'<div class="lam-luoi">{dong}</div><div class="chu-thich">Bằng số dự kiến bán trong ngày{", đã cộng phần anh/chị chỉnh" if chinh else ""}.</div></div>')
    lay("Đoán và bán", khoi_doan_trung, ton_kho.ngay_chot(cau_hinh.hom_nay()))
    if chung.vai() == "chu" and os.getenv("SHELFMATE_CHAT") == "1":
        if ban_ngay:                         # bánh hôm nay đã làm rồi, chỉ còn chỉnh được ngày mai
            mai += timedelta(days=1)
            chinh = {m: v for (n, m), v in du_bao.chinh_tay().items() if n == mai}
        _form_chinh(t, mai, chinh)


@st.cache_data(ttl=300, show_spinner=False)
def _doan_va_ban(hom_nay, so_dong, ma_phong):
    return so_sach.doan_va_ban(hom_nay)


def khoi_doan_trung(hom_nay):
    """Số trên đáng tin tới đâu: đoán và bán của ngày vừa rồi, kèm món lệch nhiều nhất để không khoe riêng con số tổng."""
    cac = _doan_va_ban(hom_nay, len(doc("BanHang")), phong.ma())
    if not cac:
        return
    c, m = cac[-1], cac[-1]["mon"]
    x = (m["doan"] - m["ban"]).abs().idxmax()
    ten = doc("DanhMucMon").set_index("ma_mon")["ten_mon"][x]
    ngay = "Hôm nay" if c["ngay"] == cau_hinh.hom_nay() else f"Ngày {ngay_ngan(c['ngay'])}"
    lech = sum(abs(d["doan"] - d["ban"]) for d in cac) / (sum(d["ban"] for d in cac) or 1)
    ve(f'<div class="nhac"><b>{ngay} em đoán {so_vn(c["doan"])} cái, bán thật {so_vn(c["ban"])} cái.</b> Lệch nhiều nhất là {esc(ten.lower())}: '
       f'đoán {so_vn(m.at[x, "doan"])}, bán {so_vn(m.at[x, "ban"])}.' + (f' {len(cac)} ngày gần đây, tổng số bánh mỗi ngày lệch trung bình {lech * 100:.0f}%.' if len(cac) > 1 else "") + '</div>')


def _form_chinh(t, mai, chinh):
    """Chủ quán biết điều máy không biết (khách đặt riêng, khuyến mãi). Đơn chờ duyệt được tính lại ngay theo số mới."""
    ten = t["mon"]["ten"]
    ngay, cau = st.session_state.get("bao_chinh", (None, ""))
    ve(f'<div class="nhac">{nhan("on", "Đã chỉnh")} {esc(cau)}</div>' if ngay == mai else '<div class="cach-nho"></div>')      # để lại tới hết ngày, khung chat tải lại trang cũng còn
    with st.expander("Có khách đặt riêng, khuyến mãi? Chỉnh số ngày mai"), st.form("form_chinh", border=False):
        a, b, c = st.columns([1.3, 1, 1.3])
        mon = a.selectbox("Món", list(ten.index), format_func=ten.get)
        them = b.number_input("Thêm (số âm là bớt)", -10_000, 10_000, 0, step=5)
        ly_do = c.selectbox("Lý do", so_sach.LY_DO_CHINH)
        if st.form_submit_button("Chỉnh và tính lại đơn", type="primary"):
            if not them and mon not in chinh:
                st.error("Anh/chị nhập số cái muốn thêm hoặc bớt.")
                return
            so_sach.ghi_chinh(mai, mon, int(them), ly_do)
            from bot import xu_ly
            don = doc("DonDeXuat")
            toi_nay = don[don["ma_don"] == f"D{cau_hinh.hom_nay():%Y%m%d}"] if len(don) else don
            cau = "Tối nay lập đơn, nguyên liệu tính theo số mới."
            if xu_ly._don_toi_nay_cho():
                xu_ly._chay_ngay()
                cau = "Đơn tối nay đã tính lại theo số mới, anh/chị xem rồi duyệt."
            elif len(toi_nay) and toi_nay["trang_thai"].isin(["da_duyet", "da_gui"]).any():
                cau = "Đơn tối nay đã duyệt trước đó nên không tự đặt thêm nguyên liệu."
            st.session_state["bao_chinh"] = mai, (f"Đã bỏ phần chỉnh của {ten[mon].lower()}. " if not them else f"{ten[mon]}: {'thêm' if them > 0 else 'bớt'} {so_vn(abs(them))} cái. ") + cau
            chung.doc.clear()
            chung.du_bao_7_ngay.clear()
            st.rerun()


def _bang_tuan(t) -> str:
    """Món × ngày: ô càng đậm là ngày đó món ấy bán càng nhiều so với chính nó."""
    me = t["me"].fillna(0)
    dong = lambda ten, r, lop="": (f'<tr{lop}><th>{esc(ten)}</th>' + "".join(
        f'<td style="background:rgba(224,140,62,{0.42 * v / (r.max() or 1) if not lop else 0:.2f})">{so_vn(v)}</td>' for v in r) + f'<td class="ca">{so_vn(r.sum())}</td></tr>')
    dau = "".join(f"<th>{THU_NGAN[d.weekday()]}<br><span>{ngay_ngan(d)}</span></th>" for d in me.columns)
    return (f'<div class="bang-me"><table class="lich-me"><thead><tr><th>Món</th>{dau}<th>Cả tuần</th></tr></thead><tbody>'
            + "".join(dong(t["mon"].at[m, "ten"], r) for m, r in me.iterrows()) + dong("Cộng", me.sum(), ' class="cong"') + "</tbody></table></div>")


def khoi_ca_tuan(t):
    """Một phần duy nhất cho tuần tới: bán bao nhiêu mỗi ngày, và vì vậy phải chuẩn bị gì."""
    tr = tu_van.tien
    ve(tieu_muc("", "Cả tuần tới", f"{ngay_ngan(t['tu'])} đến {ngay_ngan(t['den'])}", "ca-tuan"))
    th = t["theo_ngay"]
    cao, dn = th.max() or 1, th.idxmax()
    cot = "".join(f'<div class="cot{" cot-max" if d == dn else ""}"><div class="cot-gt">{so_vn(v)}</div>'
                  f'<div class="cot-thanh" style="height:{max(v / cao * 100, 3):.0f}px"></div><div class="cot-nhan">{THU_NGAN[d.weekday()]}</div></div>' for d, v in th.items())
    ke = lambda ds: "".join(f'<div class="khuyen">{o_icon(ICON_KHUYEN[k["loai"]], "bot", 28, 50)}<div class="khuyen-viec">{esc(k["viec"])}</div>'
                            f'<div class="noi-dung">{esc(k["vi_sao"])}</div></div>' for k in ds)
    chinh = [k for k in t["khuyen"] if k["loai"] in ("me", "nguoi", "mon")]
    ve(f'<div class="the"><div class="dong-dau"><span class="noi-dung">Dự kiến bán</span><span class="so">{so_vn(t["tong"])} cái</span></div>'
       f'<div class="cot-7">{cot}</div><div class="tieu-the" style="margin-top:20px">Việc cần chuẩn bị</div>{ke(chinh)}'
       f'<details class="gap"><summary>Xem từng món, từng ngày</summary>{_bang_tuan(t)}</details></div>')
    if chung.vai() != "chu":                 # nhân viên cần biết nướng gì, không cần biết quán lời bao nhiêu
        return
    lo = t["loi_nhuan"] < 0
    o = [("Doanh thu", t["doanh_thu"]), ("Nguyên liệu", t["nguyen_lieu"]), ("Thuê, lương, điện", t["co_dinh"]), ("Lỗ" if lo else "Lợi nhuận", abs(t["loi_nhuan"]))]
    ghi = "" if t["chi_phi_da_nhap"] else " Tiền thuê, lương, điện đang là <b>mức giả định</b>, sửa ở trang Sổ sách, mục Cài đặt."
    k = t["khoang"]
    tieu_de = "Tiền dự kiến và gợi ý về giá" if any(x["loai"] == "gia" for x in t["khuyen"]) else "Tiền dự kiến tuần tới"
    ve(f'<details class="gap the" style="margin-top:14px"><summary>{tieu_de}</summary><div class="tien-4">'
       + "".join(f'<div{" class=chot" if i == 3 else ""}><div class="chu-thich">{esc(a)}</div><div class="so-nho" style="font-size:22px">{esc(tr(b))}</div></div>' for i, (a, b) in enumerate(o))
       + f'</div><div class="noi-dung" style="margin-top:14px">Lợi nhuận có thể từ <b>{esc(tr(t["loi_thap"]))}</b> tới <b>{esc(tr(t["loi_cao"]))}</b>.'
       + (f' Hòa vốn khi bán <b>{so_vn(t["hoa_von"])} cái mỗi ngày</b>.' if t["hoa_von"] else "") + '</div>'
       f'<div class="chu-thich" style="margin:6px 0 10px">Khoảng này lấy từ mức đoán lệch thật khi thử lại dữ liệu cũ{f", đúng {k["trung_lap"]}% số tuần" if k["trung_lap"] else ""}. Chưa trừ thuế, bao bì.{ghi}</div>'
       + ke([k for k in t["khuyen"] if k not in chinh]) + "</details>")


# ------------------------------------------------------------------ trang
def hien_thi():
    st.markdown("<style>.block-container{max-width:1000px !important;margin-left:auto;margin-right:auto}</style>",
                unsafe_allow_html=True)
    hom_nay = cau_hinh.hom_nay()
    xem = st.session_state.get("xem_ngay")
    if xem and xem < hom_nay and cau_hinh.DANG_DEMO and chung.vai() == "chu":
        import xem_lai
        return xem_lai.hien_thi(xem, hom_nay)
    st.session_state.pop("xem_ngay", None)
    ncc = _ten_ncc()
    cho = lay("Đơn chờ duyệt", don_cho_duyet)
    don = phan_tich_don(cho, ncc) if cho is not None else None
    if don:
        don["ma_nl_set"] = set(cho["ma_nl"]) if "ma_nl" in cho.columns else set()
    kho = lay("Kho", kho_hom_nay, hom_nay)
    tt = lay("Tiền tuần này", tien_tuan, hom_nay)
    ban_ngay = ton_kho.dang_ban_ngay(hom_nay)
    db = lay("Dự báo 7 ngày", loi_khuyen, ton_kho.ngay_chot(hom_nay))

    da_gui = lay("Đơn đã gửi", da_gui_ncc, hom_nay) or set()

    hanh = lay("Đơn đặt hàng", so_sach.hanh_trinh, hom_nay, cho if xem_thu() else None) or []
    hanh = [h for h in hanh if h["cho_duyet"] or h["ngay_giao"] >= hom_nay]          # đơn cũ hơn thì xem ở Sổ sách

    khoi_hero(hom_nay)
    if not xem_thu() and cau_hinh.DANG_DEMO:
        ve(dai_ca(ban_ngay, gon=True))
    loi_tat([m for m, co in ((("toi-nay", "Việc ban ngày" if ban_ngay else "Tối nay"), True), (("ngay-mai", "Hôm nay làm" if ban_ngay else "Ngày mai làm"), db), (("don", "Đơn đặt"), hanh),
                             (("kho", "Kho"), kho is not None), (("tien", "Tiền"), tt and chung.vai() != "nv"),
                             (("ca-tuan", "Cả tuần tới"), db)) if co])
    if ban_ngay:
        khoi_ca_ngay(hanh, hom_nay)
        if hanh:                             # ban ngày thì hàng về là việc chính, xếp lên đầu
            lay("Đơn đặt hàng", khoi_don, hanh, kho, hom_nay, ncc, cho)
    else:
        khoi_quyet_dinh(don, kho, tt, da_gui, lay("Đơn chưa gửi được", chua_gui_duoc, hom_nay) or 0)
    if db:
        lay("Ngày mai làm bánh gì", khoi_ngay_mai, db)
    if hanh and not ban_ngay:
        lay("Đơn đặt hàng", khoi_don, hanh, kho, hom_nay, ncc, cho)
    if kho is not None:
        dat_bu = set(kho.loc[num(kho["dang_ve"]).fillna(0) > 0, "ma_nl"]) | da_gui | (don["ma_nl_set"] if don else set())
        khoi_kho(kho, hom_nay, dat_bu, bool(don))
    if tt and chung.vai() != "nv":
        khoi_tien(tt, don)
    if db:
        lay("Cả tuần tới", khoi_ca_tuan, db)
    ve(chan_trang("AI đoán số bán, đọc ảnh, hiểu tin nhắn. Tiền và số lượng đơn do Python tính."))
    neo = st.session_state.pop("nhay_toi", None)
    if neo:
        cuon_toi(neo)
