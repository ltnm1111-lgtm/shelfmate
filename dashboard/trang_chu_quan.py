"""TRANG 1 · CHỦ QUÁN. Giúp chủ quán quyết định duyệt đơn tối nay trong vài giây.

Thứ tự: kết luận (nên duyệt hay không) → vì sao (kho → dự báo → đề xuất → ngân sách) → chi tiết từng phần.
Chỉ ĐỌC dữ liệu (qua chung.doc → luu_tru.doc_bang). Số liệu do Python tính, không gọi AI.
"""
import os
import re
from collections import Counter
from datetime import timedelta

import pandas as pd
import streamlit as st

import cau_hinh
import chung
from agents import kiem_soat, tu_van
from chung import MAU, THU_DAY, THU_NGAN, cau_ngan, doc, doc_hoac_rong, esc, ngay_day_du, ngay_ngan, nhan, nhan_muc, num, \
    so_gon, so_vn, tien
from giao_dien import CHU_O_NGAY, chan_trang, hero, ic, o_icon, o_ngay, tieu_muc, thanh, ten_icon, ve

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
        return _tinh_ton(hom_nay, nhap.to_csv(), don.to_csv()).set_index("ma_nl")
    except Exception as loi:
        print("⚠️ Dashboard chưa tính được tồn mới, đang hiện tồn đầu kỳ:", loi)
        return None


@st.cache_data(show_spinner=False, max_entries=5)
def _tinh_ton(hom_nay, nhap, don):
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
        db = chung.du_bao_7_ngay(hom_nay + timedelta(days=1))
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


def du_bao_tuan(hom_nay) -> dict:
    ngay_dau = hom_nay + timedelta(days=1)
    df = chung.du_bao_7_ngay(ngay_dau)
    theo_ngay = df.groupby(pd.to_datetime(df["ngay"]))["du_bao"].sum()
    ten = doc("DanhMucMon").set_index("ma_mon")["ten_mon"]
    tong_mon = df.groupby("ma_mon")["du_bao"].sum().sort_values(ascending=False)
    return {"ngay_dau": ngay_dau, "theo_ngay": theo_ngay, "tong": float(theo_ngay.sum()),
            "mon": [(ten.get(m, m), float(v)) for m, v in tong_mon.items()]}


def trang_thai_ngan_sach(ty_le: float) -> str:
    return "on" if ty_le < 1 else ("de_y" if ty_le <= 1.3 else "can_sua")


# ------------------------------------------------------------------ vẽ từng khối
def khoi_hero(hom_nay):
    gia_lap = " (ngày giả lập)" if getattr(cau_hinh, "NGAY_GIA_LAP", "") else ""
    ve(hero("Sổ tay chủ tiệm", esc(cau_hinh.TEN_QUAN),
            f"Ngày của quán: {ngay_day_du(hom_nay)}{gia_lap} · cập nhật {cau_hinh.bay_gio():%H:%M}",
            [("croissant", 104, 54), ("cupcake", 136, 62), ("banh_lat", 104, 54)]))
    if xem_thu():
        ve('<div class="the" style="margin:14px 0"><div class="noi-dung"><b>ShelfMate</b> là đội 5 trợ lý lo việc đặt nguyên liệu cho quán bánh, quán cà phê nhỏ. '
           'Mỗi tối đội đoán ngày mai bán bao nhiêu, soạn sẵn đơn, chủ quán chỉ cần xem và duyệt. Trang này là thứ chủ quán nhìn thấy.</div></div>')
    elif cau_hinh.DANG_DEMO:
        may_thoi_gian(hom_nay)
    elif st.button("Làm mới"):
        st.cache_data.clear()
        st.rerun()


def _da_chay_toi_nay(hom_nay) -> bool:
    """Đội agent đã chạy tối nay chưa (kể cả tối kho đủ, không có đơn nào)."""
    nk = doc("NhatKy")
    return bool(len(nk)) and bool(((nk["ai"] == "kiem_soat") & nk["luc"].astype(str).str.startswith(str(hom_nay))).any())


def may_thoi_gian(hom_nay):
    """Chỉ hiện khi --demo: cho quán sống tiếp từng ngày trên số bán thật, agent tự lập đơn mỗi tối."""
    if chung.vai() != "chu":
        if chung.vai() is None:
            ve('<div class="chu-thich">Mở khung chat và nhập mã chủ quán để tua ngày.</div>')
        return
    from bot import xu_ly
    from mo_phong import dong_ho
    loi = None                          # None = chưa bấm gì
    with st.container(key="tua_ngay"):
        a, b, c, d = st.columns([1.25, 1, 0.65, 1.3], vertical_alignment="bottom", gap="small")
        het = hom_nay >= dong_ho.NGAY_CUOI
        if not _da_chay_toi_nay(hom_nay):
            if a.button("🌙 Tới 21h", key="toi_21h"):
                with st.spinner("Đội agent đang soạn đơn..."):
                    dong_ho.vong_21h.chay_vong(hom_nay)
                st.session_state["chat_dang_mo"] = True      # mở sẵn khung chat: tin đơn kèm nút Duyệt nằm ở đó
                loi = ""
        elif a.button("☀️ Sang ngày mai", disabled=het):
            with st.spinner("Đội agent đang làm..."):
                loi = dong_ho.sang_ngay_moi()
        dich = b.date_input("Tua tới", value=min(hom_nay + timedelta(days=7), dong_ho.NGAY_CUOI), min_value=hom_nay,
                            max_value=dong_ho.NGAY_CUOI, format="DD/MM/YYYY", key=f"tua_{hom_nay}", disabled=het)
        if c.button("⏩ Tua", disabled=het):
            thanh_tua = st.progress(0.0, "Đang tua...")
            loi = dong_ho.tua_toi(dich, lambda p, n: thanh_tua.progress(min(p, 1.0), f"Đang chạy tối {n:%d/%m}"))
        if d.button("🧪 Thử đơn sai 900 kg"):
            loi = xu_ly.xu_ly_chu("thử đơn lỗi")
    if loi:
        import thong_bao
        thong_bao.vao_hop_thu("bot", loi)
    if loi is not None:
        chung.doc.clear()
        st.rerun()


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
    cta = '<div class="cta">Mở ' + KENH + ' để Duyệt / Sửa / Bỏ</div>' if don else ""
    if don and xem_thu():
        cta = '<div class="chu-thich" style="margin-top:14px">Bản xem thử: đơn này do đội agent vừa tính. Ở quán thật, chủ quán bấm Duyệt ngay trong khung chat.</div>'
    loai = {"chan": "can_sua", "canh_bao": "de_y"}.get(muc, muc)
    ve(f'<div class="qd qd-{loai}"><div class="tieu-the">Quyết định tối nay</div>{nhan(loai, MUC_NHAN[loai])}'
       f'<div class="qd-tieu-de">{esc(tieu_de)}</div><div class="noi-dung">{esc(phu)}</div>'
       f'<div class="qd-chips">{chips}</div>{viec}{cta}</div>')
    return pct_sau


def khoi_chuoi_logic(don, kho, tt, dbao, pct_sau):
    ve(tieu_muc("", "Vì sao có đề xuất này", "từ dữ liệu đến quyết định").replace('<span class="muc-so"></span>', ""))
    b = []
    # 1. kho
    if kho is not None:
        n_het = int((kho["tinh_trang"] == "het").sum())
        n_hu = int((kho["tinh_trang"] == "hu").sum())
        loai = "de_y" if n_het or (kho["tinh_trang"] == "hu").any() else "on"
        b.append(("1 · KHO", "ke_kho", "hat_de", str(n_het or n_hu), "món sắp hết" if n_het or not n_hu else "món sắp hư", nhan(loai, MUC_NHAN[loai])))
    # 2. dự báo
    if dbao:
        dn = dbao["theo_ngay"].idxmax()
        b.append(("2 · DỰ BÁO", "xu_huong", "bot", so_vn(dbao["tong"]), f"cái bán trong 7 ngày, đông nhất {THU_NGAN[dn.weekday()]}",
                  nhan("on", "Từ lịch sử bán")))
    # 3. đề xuất
    if don:
        loai = "can_sua" if don["n_chan"] else ("de_y" if don["n_cb"] else "on")
        b.append(("3 · ĐỀ XUẤT ĐẶT", "gio", "hong", tien(don["tong"]), f"{don['so_dong']} dòng · {don['so_ncc']} nhà cung cấp",
                  nhan(loai, MUC_NHAN[loai])))
    else:
        b.append(("3 · ĐỀ XUẤT ĐẶT", "gio", "hong", "—", "chưa có đơn nào chờ duyệt", nhan("on", "Ổn")))
    # 4. ngân sách
    if tt:
        p = pct_sau if pct_sau is not None else tt["da_chi"] / tt["ngan_sach"]
        loai = trang_thai_ngan_sach(p)
        b.append(("4 · NGÂN SÁCH", "vi", "kem", f"{so_vn(p * 100)}%", "ngân sách tuần" + (" nếu duyệt" if pct_sau is not None else " đã dùng"),
                  nhan(loai, MUC_NHAN[loai])))
    html = "".join(f'<div class="buoc"><div class="buoc-so">{esc(n)}</div>{o_icon(i, t, 30, 56)}'
                   f'<div class="so-nho">{esc(so)}</div><div class="chu-thich">{esc(chu)}</div><div>{chip}</div></div>'
                   for n, i, t, so, chu, chip in b)
    ve(f'<div class="the"><div class="chuoi">{html}</div></div>')


def khoi_don(cho, kho, hom_nay, ncc):
    """Từng món trong đơn và số ngày đủ dùng nếu duyệt (cùng dự báo với agent Mua hàng)."""
    from agents.mua_hang import o_ngay as tinh_o
    ve(tieu_muc("", "Đơn tối nay", "duyệt đơn này thì đủ dùng tới hôm nào").replace('<span class="muc-so"></span>', ""))
    o = tinh_o(chung.du_bao_7_ngay(hom_nay + timedelta(days=1)), kho, cho.to_dict("records"), hom_nay)
    ra = ""
    for ma_ncc, nhom in cho.groupby("ma_ncc", sort=False):
        ten = re.sub(r"\s*\(.*\)", "", ncc.get(ma_ncc, "Nhà cung cấp"))
        ra += f'<div class="buoc-so" style="margin-top:14px">{esc(ten)} · {esc(tien(num(nhom["thanh_tien"]).sum()))}</div>'
        for r in nhom.to_dict("records"):
            co = "" if r.get("muc", "on") == "on" else f'<span style="color:{MAU["can_sua" if r["muc"] == "chan" else "de_y"]}"> ●</span>'
            ra += (f'<div class="dong-don"><div class="noi-dung">{esc(r["ten_nl"])}{co}</div>'
                   f'<div class="sl">{so_gon(r["so_luong"])} {esc(r["don_vi"])}</div>{o_ngay(o.get(r["ma_nl"], []))}</div>')
    ve(f'<div class="the">{ra}{CHU_O_NGAY}</div>')


def khoi_kho(kho, hom_nay, dat_bu, co_don=False):
    ve(tieu_muc("01", "Kho: món cần để ý", f"tồn cuối ngày {ngay_day_du(hom_nay)}"))
    ca = kho[kho["tinh_trang"].isin(["het", "hu"])]

    def dong(r):
        bu = r["ma_nl"] in dat_bu
        tt = r["tinh_trang"]
        chi_tiet = f"còn {so_gon(r['ton'])} {esc(r['don_vi_mua'])}"
        if pd.notna(r["du_ngay"]):
            chi_tiet += f" · đủ {so_gon(r['du_ngay'], 1)} ngày"
        if tt == "het":
            chip = nhan("on", "Sắp hết · đã đặt bù") if bu else nhan("de_y", "Sắp hết · chưa đặt" if co_don else "Sắp hết · chờ đơn tối nay")
        elif tt == "hu":
            chip = nhan("de_y", "Sắp hư")
            chi_tiet += f" · {so_gon(r['sap_hu'], 1)} {esc(r['don_vi_mua'])} sẽ hết hạn trước khi kịp dùng"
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


def khoi_tien(tt, don):
    ve(tieu_muc("02", "Tiền tuần này", "tuần từ thứ Hai đến Chủ nhật"))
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


def khoi_loi_khuyen(hom_nay):
    """Dự báo xong thì phải nói được: vậy tuần này làm gì, lời bao nhiêu."""
    t, tr = loi_khuyen(hom_nay), tu_van.tien
    ve(tieu_muc("03", "Tuần tới nên làm gì", f"{ngay_ngan(t['tu'])} đến {ngay_ngan(t['den'])}"))
    viec = "".join(f'<div class="khuyen">{o_icon(ICON_KHUYEN[k["loai"]], "bot", 28, 50)}<div class="khuyen-viec">{esc(k["viec"])}</div>'
                   f'<div class="noi-dung">{esc(k["vi_sao"])}</div></div>' for k in t["khuyen"] if chung.vai() == "chu" or k["loai"] in ("me", "nguoi"))
    ve(f'<div class="the">{viec}</div>')
    if chung.vai() != "chu":                 # nhân viên cần biết nướng gì, không cần biết quán lời bao nhiêu
        return
    lo = t["loi_nhuan"] < 0
    o = [("Doanh thu", t["doanh_thu"]), ("Nguyên liệu", t["nguyen_lieu"]), ("Thuê, lương, điện", t["co_dinh"]), ("Lỗ" if lo else "Lợi nhuận", abs(t["loi_nhuan"]))]
    ghi = "" if t["chi_phi_da_nhap"] else " Tiền thuê, lương, điện đang là <b>mức giả định</b>, sửa ở trang Sổ sách, mục Cài đặt."
    k = t["khoang"]
    ve('<div class="the" style="margin-top:14px"><div class="tieu-the">Tiền dự kiến tuần tới</div><div class="tien-4">'
       + "".join(f'<div{" class=chot" if i == 3 else ""}><div class="chu-thich">{esc(a)}</div><div class="so-nho" style="font-size:22px">{esc(tr(b))}</div></div>' for i, (a, b) in enumerate(o))
       + f'</div><div class="noi-dung" style="margin-top:14px">Lợi nhuận có thể từ <b>{esc(tr(t["loi_thap"]))}</b> tới <b>{esc(tr(t["loi_cao"]))}</b>.'
       + (f' Hòa vốn khi bán <b>{so_vn(t["hoa_von"])} cái mỗi ngày</b>.' if t["hoa_von"] else "") + '</div>'
       f'<div class="chu-thich" style="margin-top:6px">Khoảng này lấy từ mức đoán lệch thật khi thử lại dữ liệu cũ{f", đúng {k["trung_lap"]}% số tuần" if k["trung_lap"] else ""}. Chưa trừ thuế, bao bì.{ghi}</div></div>')


def khoi_me_banh(hom_nay):
    t = loi_khuyen(hom_nay)
    dong = [[esc(t["mon"].at[m, "ten"])] + [so_vn(v) for v in r] + [f"<b>{so_vn(r.sum())}</b>"] for m, r in t["me"].iterrows()]
    dong.append(["<b>Cộng</b>"] + [f"<b>{so_vn(v)}</b>" for v in t["me"].sum()] + [f"<b>{so_vn(t['tong'])}</b>"])
    ve('<details class="gap the" style="margin-top:14px"><summary>Mỗi ngày nướng mấy cái</summary><div class="bang-me">'
       + chung.bang_html(["Món"] + [f"{THU_NGAN[d.weekday()]} {ngay_ngan(d)}" for d in t["me"].columns] + ["Cả tuần"], dong) + "</div></details>")


def khoi_du_bao(db):
    ve(tieu_muc("04", "Tuần tới: bán bao nhiêu",
                f"{ngay_ngan(db['ngay_dau'])} đến {ngay_ngan(db['ngay_dau'] + timedelta(days=6))}"))
    th = db["theo_ngay"]
    dn = th.idxmax()
    cao = th.max() or 1
    cot = "".join(f'<div class="cot{" cot-max" if d == dn else ""}"><div class="cot-gt">{so_vn(v)}</div>'
                  f'<div class="cot-thanh" style="height:{max(v / cao * 100, 3):.0f}px"></div><div class="cot-nhan">{THU_NGAN[d.weekday()]}</div></div>'
                  for d, v in th.items())
    mon = db["mon"]
    vom = "".join(f'<div class="vom-mon"><div class="ico">{ic(ten_icon(t), 46)}</div><div class="vom-ten">{esc(t)}</div>'
                  f'<div class="vom-so">{so_vn(v)}</div><div class="chu-thich">cái / 7 ngày</div></div>' for t, v in mon[:5])
    tong_mon = sum(v for _, v in mon) or 1
    bang = "".join(f'<tr><td>{esc(t)}<div style="margin-top:6px">{thanh(v / mon[0][1], MAU["caramel"])}</div></td>'
                   f'<td>{so_vn(v)}</td><td>{so_vn(v / tong_mon * 100)}%</td></tr>' for t, v in mon)
    ve(f'<div class="the"><div class="dong-dau"><span class="noi-dung">Dự kiến bán</span><span class="so">{so_vn(db["tong"])} cái</span>'
       f'<span class="noi-dung">— đông nhất {THU_DAY[dn.weekday()]} {ngay_ngan(dn)} ({so_vn(th.max())})</span></div>'
       f'<div class="cot-7">{cot}</div>'
       f'<div class="tieu-the" style="margin-top:20px">Bán chạy nhất tuần tới</div><div class="dac-biet">{vom}</div>'
       f'<details class="gap"><summary>Xem theo từng món ({len(mon)} món)</summary><table class="bang"><thead><tr><th>Món</th>'
       f'<th>7 ngày</th><th>Tỉ lệ</th></tr></thead><tbody>{bang}</tbody></table></details></div>')


# ------------------------------------------------------------------ trang
def hien_thi():
    st.markdown("<style>.block-container{max-width:820px !important;margin-left:auto;margin-right:auto}</style>",
                unsafe_allow_html=True)
    hom_nay = cau_hinh.hom_nay()
    ncc = _ten_ncc()
    cho = lay("Đơn chờ duyệt", don_cho_duyet)
    don = phan_tich_don(cho, ncc) if cho is not None else None
    if don:
        don["ma_nl_set"] = set(cho["ma_nl"]) if "ma_nl" in cho.columns else set()
    kho = lay("Kho", kho_hom_nay, hom_nay)
    tt = lay("Tiền tuần này", tien_tuan, hom_nay)
    db = lay("Dự báo 7 ngày", du_bao_tuan, hom_nay)

    da_gui = lay("Đơn đã gửi", da_gui_ncc, hom_nay) or set()

    khoi_hero(hom_nay)
    pct_sau = khoi_quyet_dinh(don, kho, tt, da_gui, lay("Đơn chưa gửi được", chua_gui_duoc, hom_nay) or 0)
    if don and kho is not None:
        lay("Đơn tối nay", khoi_don, cho, kho, hom_nay, ncc)
    khoi_chuoi_logic(don, kho, tt, db, pct_sau)
    if kho is not None:
        dat_bu = set(kho.loc[num(kho["dang_ve"]).fillna(0) > 0, "ma_nl"]) | da_gui | (don["ma_nl_set"] if don else set())
        khoi_kho(kho, hom_nay, dat_bu, bool(don))
    if tt and chung.vai() != "nv":
        khoi_tien(tt, don)
    if db:
        lay("Lời khuyên tuần tới", khoi_loi_khuyen, hom_nay)
        khoi_du_bao(db)
        lay("Mẻ nướng", khoi_me_banh, hom_nay)
    ve(chan_trang("AI đoán số bán, đọc ảnh, hiểu tin nhắn. Tiền và số lượng đơn do Python tính."))
