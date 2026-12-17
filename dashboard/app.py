"""DASHBOARD 1 TRANG – ShelfMate. Chạy: streamlit run dashboard/app.py

4 ô: (1) Tồn kho hôm nay · (2) Đơn chờ duyệt · (3) Dự báo 7 ngày · (4) Agent vs Kinh nghiệm.
Chỉ ĐỌC dữ liệu (qua luu_tru.doc_bang), không ghi gì. Số liệu do Python tính, không gọi AI.
"""
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

# Streamlit chạy file này từ thư mục dashboard/ → thêm thư mục gốc để import được cau_hinh, luu_tru
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cau_hinh  # noqa: E402
import luu_tru   # noqa: E402

MAU_AGENT = "#3B8C88"      # xanh ngọc dịu
MAU_KINH_NGHIEM = "#D9A05B"  # cam đất dịu
SO_NGAY_SAP_HET = 2        # đủ dùng ≤ 2 ngày → "sắp hết"
NHAN_MUC = {"on": "✅ Ổn", "canh_bao": "⚠️ Cảnh báo", "chan": "⛔ Chặn"}

st.set_page_config(page_title="ShelfMate", page_icon="🥐", layout="wide")
st.markdown("""
<style>
html, body, [class*="css"] { font-size: 18px; }
.stApp { background: #F6F4EE; }
.stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label, .stApp li { color: #33413F; }
div[data-testid="stMetricValue"] { font-size: 2.8rem; color: #2F6F6B; }
div[data-testid="stMetricLabel"] p { font-size: 1.05rem; color: #5B6B69; }
div[data-testid="stVerticalBlockBorderWrapper"] { background: #FFFFFF; border-radius: 16px; }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ đọc dữ liệu (nhớ 60 giây cho nhanh)
@st.cache_data(ttl=60, show_spinner=False)
def doc(ten: str) -> pd.DataFrame:
    return luu_tru.doc_bang(ten)


@st.cache_data(ttl=300, show_spinner=False)
def doc_du_bao(ngay):
    from agents.du_bao import du_bao      # import trong hàm: agent chưa xong thì chỉ ô 3 báo, trang vẫn mở
    return du_bao(ngay)


def vnd(x) -> str:
    return f"{int(round(float(x))):,}".replace(",", ".") + "đ"


def so(x, le=1) -> str:
    return f"{float(x):,.{le}f}".replace(",", " ").rstrip("0").rstrip(".") if le else f"{float(x):.0f}"


def num(chuoi) -> pd.Series:
    return pd.to_numeric(chuoi, errors="coerce")


def an_toan(ten_o: str, ham, *args):
    """Ô nào lỗi thì báo nhẹ nhàng (vàng), không làm sập cả trang."""
    try:
        ham(*args)
    except Exception as e:
        st.warning(f"Chưa hiển thị được ô “{ten_o}”: {e}")


# ------------------------------------------------------------------ Ô 1: tồn kho hôm nay
def o_ton_kho(hom_nay):
    st.subheader("📦 Tồn kho hôm nay")
    d = doc("TonKhoBanDau").copy()
    han = doc("NguyenLieu")[["ma_nl", "han_dung_ngay"]]
    d = d.merge(han, on="ma_nl", how="left")

    # Nếu bảng TonKhoTheoNgay đã có ngày mới hơn thì lấy tồn cuối ngày đó (chính sách Agent)
    tk = doc("TonKhoTheoNgay")
    if {"ngay", "chinh_sach", "ma_nl", "ton_cuoi_ngay"} <= set(tk.columns):
        ngay_tk = pd.to_datetime(tk["ngay"], errors="coerce")
        t = tk[(tk["chinh_sach"] == "Agent") & (ngay_tk <= pd.Timestamp(hom_nay))]
        if not t.empty:
            ngay_cuoi = pd.to_datetime(t["ngay"]).max()
            moi = t[pd.to_datetime(t["ngay"]) == ngay_cuoi].set_index("ma_nl")["ton_cuoi_ngay"]
            d["ton_hien_tai"] = d["ma_nl"].map(moi).fillna(d["ton_hien_tai"])

    dung = num(d["dung_tb_ngay_theo_don_vi_mua"])
    d["du_ngay"] = num(d["ton_hien_tai"]) / dung.where(dung > 0)     # đủ dùng bao nhiêu ngày

    def tinh_trang(r):
        if pd.notna(r["du_ngay"]) and r["du_ngay"] <= SO_NGAY_SAP_HET:
            return "🔴 Sắp hết"
        if pd.notna(r["du_ngay"]) and pd.notna(r["han_dung_ngay"]) and r["du_ngay"] > r["han_dung_ngay"]:
            return "🟡 Nguy cơ hết hạn"        # tồn nhiều hơn mức dùng hết trong hạn dùng
        return "🟢 Ổn"

    d["tinh_trang"] = d.apply(tinh_trang, axis=1)
    d = d.sort_values("du_ngay", na_position="last")
    n_het = int((d["tinh_trang"] == "🔴 Sắp hết").sum())
    n_han = int((d["tinh_trang"] == "🟡 Nguy cơ hết hạn").sum())

    c1, c2 = st.columns(2)
    c1.metric(f"Sắp hết (đủ dùng ≤ {SO_NGAY_SAP_HET} ngày)", f"{n_het} nguyên liệu")
    c2.metric("Nguy cơ hết hạn", f"{n_han} nguyên liệu")

    bang = pd.DataFrame({
        "Nguyên liệu": d["ten_nl"],
        "Còn lại": [f"{so(t)} {u}" for t, u in zip(d["ton_hien_tai"], d["don_vi_mua"])],
        "Đủ dùng": [("—" if pd.isna(x) else f"{x:.1f} ngày") for x in d["du_ngay"]],
        "Đang về": [so(x) if num(pd.Series([x])).iloc[0] else "—" for x in d["dang_ve"]],
        "Hạn dùng": [("—" if pd.isna(h) else f"{int(h)} ngày") for h in d["han_dung_ngay"]],
        "Tình trạng": d["tinh_trang"],
    })
    st.dataframe(bang, hide_index=True)
    st.caption(f"Tồn cuối ngày {hom_nay:%d/%m/%Y}. “Nguy cơ hết hạn” = tồn nhiều hơn lượng dùng hết trong hạn dùng "
               "(chưa có dữ liệu hạn theo từng lô).")


# ------------------------------------------------------------------ Ô 2: đơn chờ duyệt
def o_don_cho_duyet():
    st.subheader("📝 Đơn chờ duyệt")
    don = doc("DonDeXuat")
    if "trang_thai" in don.columns:
        cho = don[don["trang_thai"] == "cho_duyet"].copy()
    else:
        cho = don.iloc[0:0].copy()

    tong = num(cho["thanh_tien"]).fillna(0).sum() if "thanh_tien" in cho.columns else 0
    so_don = cho["ma_don"].nunique() if "ma_don" in cho.columns else 0
    c1, c2 = st.columns(2)
    c1.metric("Tổng tiền chờ duyệt", vnd(tong))
    c2.metric("Số đơn", f"{so_don} đơn · {len(cho)} dòng")

    if cho.empty:
        st.success("Không có đơn nào đang chờ duyệt.")
        return
    ncc = doc("NhaCungCap")[["ma_ncc", "ten_ncc"]].drop_duplicates("ma_ncc").set_index("ma_ncc")["ten_ncc"]
    bang = pd.DataFrame({
        "Mã đơn": cho["ma_don"],
        "Nhà cung cấp": [ncc.get(m, m) for m in cho["ma_ncc"]],
        "Nguyên liệu": cho["ten_nl"],
        "Số lượng": [f"{so(s)} {u}" for s, u in zip(cho["so_luong"], cho["don_vi"])],
        "Thành tiền": [vnd(t) for t in num(cho["thanh_tien"]).fillna(0)],
        "Kiểm soát": [NHAN_MUC.get(m, m) for m in cho.get("muc", pd.Series([""] * len(cho), index=cho.index))],
    })
    st.dataframe(bang, hide_index=True)
    if "muc" in cho.columns and "ly_do_soat" in cho.columns:
        vande = cho[cho["muc"].isin(["canh_bao", "chan"])]
        if not vande.empty:
            with st.expander(f"Xem lý do cảnh báo / chặn ({len(vande)} dòng)"):
                for _, r in vande.iterrows():
                    st.write(f"{NHAN_MUC.get(r['muc'], r['muc'])} — {r['ly_do_soat']}")
    st.caption("Chủ quán duyệt / sửa / bỏ qua Telegram.")


# ------------------------------------------------------------------ Ô 3: dự báo 7 ngày
def o_du_bao(hom_nay):
    st.subheader("📈 Dự báo bán 7 ngày tới")
    ngay_dau = hom_nay + timedelta(days=1)
    df = doc_du_bao(ngay_dau)
    ten = doc("DanhMucMon").set_index("ma_mon")["ten_mon"]

    tong_mon = df.groupby("ma_mon")["du_bao"].sum().sort_values(ascending=False)
    st.metric(f"Tổng dự kiến {ngay_dau:%d/%m} – {ngay_dau + timedelta(days=6):%d/%m}", f"{so(tong_mon.sum(), 0)} cái")

    bieu_do = pd.DataFrame({"Dự báo 7 ngày (cái)": tong_mon.round(0).values},
                           index=[ten.get(m, m) for m in tong_mon.index])
    st.bar_chart(bieu_do, color=MAU_AGENT)

    with st.expander("Xem chi tiết theo ngày"):
        ct = df.pivot_table(index="ngay", columns="ma_mon", values="du_bao", aggfunc="sum").round(0)
        ct.columns = [ten.get(m, m) for m in ct.columns]
        ct.index = [pd.Timestamp(i).strftime("%d/%m (%a)") for i in ct.index]
        st.dataframe(ct)


# ------------------------------------------------------------------ Ô 4: Agent vs Kinh nghiệm
def chuan_hoa_ket_qua(kq: pd.DataFrame) -> pd.DataFrame:
    """KetQuaMoPhong có vài dòng trống phía trên → tìm dòng tiêu đề (có chữ chinh_sach) rồi lấy từ đó."""
    if "chinh_sach" in kq.columns:
        return kq
    for i in range(len(kq)):
        hang = [str(x).strip() for x in kq.iloc[i].tolist()]
        if "chinh_sach" in hang:
            moi = kq.iloc[i + 1:].copy()
            moi.columns = hang
            return moi.dropna(subset=["chinh_sach"]).reset_index(drop=True)
    return pd.DataFrame()


def tien_mo_phong() -> pd.DataFrame:
    """Tiền mua / tiền hủy / giá trị tồn TB mỗi ngày của từng chính sách, tính từ TonKhoTheoNgay × BangGia."""
    tk = doc("TonKhoTheoNgay").copy()
    bg = doc("BangGia")
    gia = bg.set_index(["ma_nl", "ma_ncc"])["don_gia_vnd"]
    tk["gia"] = [gia.get((a, b), 0) for a, b in zip(tk["ma_nl"], tk["ma_ncc"])]
    dong = []
    for cs, g in tk.groupby("chinh_sach"):
        ton_tb = (num(g["ton_cuoi_ngay"]) * g["gia"]).groupby(g["ngay"]).sum().mean()
        dong.append({"Chính sách": cs,
                     "Tiền mua hàng": vnd((num(g["dat_hang_toi_nay"]) * g["gia"]).sum()),
                     "Tiền hàng hủy": vnd((num(g["huy_het_han"]) * g["gia"]).sum()),
                     "Tồn kho TB/ngày": vnd(ton_tb)})
    return pd.DataFrame(dong)


def o_so_sanh():
    st.subheader("⚖️ Agent so với cách đặt hàng theo kinh nghiệm")
    kq = chuan_hoa_ket_qua(doc("KetQuaMoPhong"))
    if kq.empty:
        st.info("Chưa có kết quả mô phỏng.")
        return
    kq["ngay_thieu"] = num(kq["ngay_thieu"]).fillna(0)
    tong = kq.groupby("chinh_sach")["ngay_thieu"].sum()
    a, k = int(tong.get("Agent", 0)), int(tong.get("Kinh nghiệm", 0))
    st.metric("Ngày thiếu nguyên liệu của Agent (13 tuần)", f"{a} ngày",
              delta=f"{a - k:+d} ngày so với Kinh nghiệm ({k} ngày)", delta_color="inverse")

    pv = kq.pivot_table(index="ten_nl", columns="chinh_sach", values="ngay_thieu", aggfunc="sum")
    pv = pv[[c for c in ["Agent", "Kinh nghiệm"] if c in pv.columns]]
    mau = [MAU_AGENT if c == "Agent" else MAU_KINH_NGHIEM for c in pv.columns]
    try:
        st.bar_chart(pv, color=mau, stack=False)       # cột đứng cạnh nhau
    except TypeError:                                  # Streamlit bản cũ chưa có stack=
        st.bar_chart(pv, color=mau)
    st.caption("Số ngày thiếu nguyên liệu theo từng loại: cột thấp hơn là tốt hơn.")

    try:
        st.dataframe(tien_mo_phong(), hide_index=True)
    except Exception as e:
        st.caption(f"Chưa tính được bảng tiền: {e}")


# ------------------------------------------------------------------ Khung trang
hom_nay = cau_hinh.hom_nay()
tieu_de, nut = st.columns([6, 1])
tieu_de.title(f"🥐 {cau_hinh.TEN_QUAN} – tình hình hôm nay")
tieu_de.caption(f"Ngày của quán: {hom_nay:%d/%m/%Y} · cập nhật lúc {cau_hinh.bay_gio():%H:%M:%S}")
if nut.button("🔄 Làm mới"):
    st.cache_data.clear()
    st.rerun()

hang1 = st.columns(2, gap="large")
with hang1[0].container(border=True):
    an_toan("Tồn kho", o_ton_kho, hom_nay)
with hang1[1].container(border=True):
    an_toan("Đơn chờ duyệt", o_don_cho_duyet)

hang2 = st.columns(2, gap="large")
with hang2[0].container(border=True):
    an_toan("Dự báo 7 ngày", o_du_bao, hom_nay)
with hang2[1].container(border=True):
    an_toan("So sánh", o_so_sanh)