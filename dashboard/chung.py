"""DÙNG CHUNG cho dashboard: đọc dữ liệu, định dạng, màu, khung biểu đồ, số liệu mô phỏng, sự kiện đêm.

Chỉ ĐỌC dữ liệu qua luu_tru.doc_bang. Không ghi file, không gọi AI.
"""
import json
import html as _html
import re
import sys
import textwrap
import threading
from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cau_hinh  # noqa: E402
import don_vi    # noqa: E402
import luu_tru   # noqa: E402
import phong     # noqa: E402
from agents import kiem_soat  # noqa: E402

# ------------------------------------------------------------------ màu, chữ, tên gọi
def _mau_theme(ten: str, mac_dinh: str) -> str:
    """Đọc 1 màu trong [theme] của .streamlit/config.toml. Không có hoặc sai dạng #RRGGBB thì dùng màu mặc định."""
    try:
        v = st.get_option(f"theme.{ten}")
    except Exception:
        v = None
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else mac_dinh


def pha_trang(ma: str, giu: float) -> str:
    """Nhạt màu bằng cách trộn với trắng (giu = phần màu gốc giữ lại, 0–1)."""
    kenh = [int(ma[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(255 - (255 - c) * giu + 0.5):02X}" for c in kenh)


def rgba(ma: str, do_dac: float) -> str:
    r, g, b = (int(ma[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{do_dac})"


_MAU_NHAN = _mau_theme("primaryColor", "#5E8047")
MAU = {
    # 4 màu CHÍNH: đổi trong .streamlit/config.toml, cả trang đổi theo
    "nen": _mau_theme("backgroundColor", "#FBF4E9"),
    "the": _mau_theme("secondaryBackgroundColor", "#FFFDF9"),
    "chu": _mau_theme("textColor", "#3E2A21"),
    "shelf": _MAU_NHAN, "on": _MAU_NHAN, "on_nen": pha_trang(_MAU_NHAN, 0.2),
    # màu PHỤ: đổi tại đây
    "vien": "#EBDDCB", "phu": "#6B5749", "luoi": "#F2E8DA", "don_gian": "#C9B8A6", "o_nhap": "#A8917C",
    "de_y": "#95500F", "can_sua": "#A82844", "de_y_nen": "#FBEBD3", "can_sua_nen": "#FBE3E8",
    # màu TRANG TRÍ (icon, vòm cửa, nền hero): socola · caramel · bột mì · hồng dâu · hạt dẻ cười · kem
    "socola": "#4A2C21", "caramel": "#D98A3D", "bot": "#F6DCC4", "hong": "#F4C9C2", "hat_de": "#DCE5C0", "kem": "#FFF1DF",
}
FONT = "Be Vietnam Pro, sans-serif"
TRANG_DAU = TRANG_CHU_QUAN = TRANG_KET_QUA = TRANG_SO_SACH = None      # app.py gán, để trang này có nút sang trang kia
TEN_SHELF = "ShelfMate"
TEN_DON_GIAN = "Đặt đơn giản (tuần trước +10%)"
TEN_DON_GIAN_NGAN = "Đặt đơn giản"
KEY_SHELF, KEY_DON_GIAN = "Agent", "Kinh nghiệm"      # tên chính sách trong dữ liệu (không hiện lên giao diện)
TEN_CHINH_SACH = {KEY_SHELF: TEN_SHELF, KEY_DON_GIAN: TEN_DON_GIAN}


def ten_chinh_sach(khoa: str, ngan: bool = False) -> str:
    """Tên hiển thị của chính sách trong dữ liệu: Agent → ShelfMate; Kinh nghiệm → Đặt đơn giản (tuần trước +10%)."""
    ten = TEN_CHINH_SACH.get(khoa, khoa)
    return TEN_DON_GIAN_NGAN if (ngan and khoa == KEY_DON_GIAN) else ten

THU_DAY = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
THU_NGAN = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
NHAN_MUC = {"on": ("on", "Ổn"), "canh_bao": ("de_y", "Để ý"), "chan": ("can_sua", "Cần sửa")}
VAI_TRO = {"du_bao": "Dự báo", "mua_hang": "Mua hàng", "kiem_soat": "Kiểm soát", "chu_quan": "Chủ quán",
           "lien_lac_ncc": "Liên lạc NCC", "nha_cung_cap": "Nhà cung cấp", "thu_kho": "Thủ kho"}
LOAI_TIN = {"xac_nhan": "Xác nhận", "giao_thieu": "Giao thiếu", "het_hang": "Hết hàng", "tang_gia": "Tăng giá",
            "doi_ngay_giao": "Đổi ngày giao", "hoi_lai": "Hỏi lại", "tu_choi": "Từ chối", "khac": "Khác"}

esc = _html.escape


# ------------------------------------------------------------------ chạy thử theo "đêm giả" mà không đụng người dùng khác
# kiem_soat.soat() lấy "hôm nay" từ cau_hinh.hom_nay() và đọc bảng từ luu_tru.doc_bang().
# Để soát lại 87 đêm cũ, cài 1 lớp bọc: chỉ luồng đang tính mới thấy ngày giả; các luồng khác vẫn thấy ngày thật.
_ctx = threading.local()


def _cai_lop_boc():
    if not getattr(cau_hinh.hom_nay, "_shelfmate", False):
        goc_ngay = cau_hinh.hom_nay

        def hom_nay():
            ngay = getattr(_ctx, "ngay", None)
            return ngay if ngay is not None else goc_ngay()
        hom_nay._shelfmate = True
        cau_hinh.hom_nay = hom_nay
    if not getattr(luu_tru.doc_bang, "_shelfmate", False):
        goc_doc = luu_tru.doc_bang

        def doc_bang(ten):
            nho = getattr(_ctx, "nho", None)
            return nho[ten].copy() if nho is not None and ten in nho else goc_doc(ten)
        doc_bang._shelfmate = True
        luu_tru.doc_bang = doc_bang


_cai_lop_boc()


class dem_gia_lap:
    """with dem_gia_lap(ngay, bang_da_doc): ... → trong khối này, hom_nay() = ngay và đọc bảng từ bộ nhớ."""
    def __init__(self, ngay, nho):
        self.ngay, self.nho = ngay, nho

    def __enter__(self):
        _ctx.ngay, _ctx.nho = self.ngay, self.nho

    def __exit__(self, *loi):
        _ctx.ngay, _ctx.nho = None, None


# ------------------------------------------------------------------ đọc dữ liệu
@st.cache_data(ttl=60, show_spinner=False, max_entries=400)
def _doc(ten: str, ma_phong: str) -> pd.DataFrame:
    return luu_tru.doc_bang(ten)


def doc(ten: str) -> pd.DataFrame:
    return _doc(ten, phong.ma())             # bản web: mỗi khách một sổ nên cũng phải nhớ riêng


doc.clear = _doc.clear


def doc_hoac_rong(ten: str) -> pd.DataFrame:
    try:
        return doc(ten)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False, max_entries=200)
def _du_bao_7_ngay(ngay, so_ngay, ma_phong):
    from agents.du_bao import cong_chinh_tay, du_bao      # import trong hàm: agent chưa xong thì chỉ thẻ dự báo báo vàng
    return cong_chinh_tay(du_bao(ngay, so_ngay))


def du_bao_7_ngay(ngay, so_ngay=7):
    return _du_bao_7_ngay(ngay, so_ngay, phong.ma())


du_bao_7_ngay.clear = _du_bao_7_ngay.clear


COOKIE = "shelfmate_so"


def vai():
    """Ai đang dùng: "chu" = chủ quán, "nv" = nhân viên, None = chưa nhập mã. Không đặt MA_WEB (chạy máy riêng) thì là chủ quán."""
    return st.session_state.get("vai") if cau_hinh.MA_WEB else "chu"


def vao_phong():
    """Bản web nhiều người: đưa khách vào đúng sổ của mình. Trên máy quán thì không làm gì."""
    if phong.NHIEU_NGUOI and not phong.vao(st.context.cookies.get(COOKIE, "")):
        st.info("Web đang có nhiều người thử cùng lúc. Anh/chị tải lại trang sau ít phút giúp em nha.")
        st.stop()


def nho_phong():
    """Ghi mã phòng vào trình duyệt để tải lại trang vẫn mở đúng sổ đang thử."""
    if phong.NHIEU_NGUOI and st.context.cookies.get(COOKIE) != phong.ma():
        st.html(f'<script>document.cookie="{COOKIE}={phong.ma()};path=/;max-age=86400;SameSite=Lax"+(location.protocol==="https:"?";Secure":"")</script>', unsafe_allow_javascript=True)


def an_toan(ten_o: str, ham, *args, **kw):
    """Ô nào lỗi thì chỉ báo vàng ở ô đó, không làm sập cả trang."""
    try:
        return ham(*args, **kw)
    except Exception as e:
        st.warning(f"Chưa hiển thị được “{ten_o}”: {e}")


def num(chuoi) -> pd.Series:
    return pd.to_numeric(chuoi, errors="coerce")


# ------------------------------------------------------------------ định dạng
def so_vn(x, le=0) -> str:
    """2.546 · 1,3 (dấu chấm ngăn nghìn, dấu phẩy thập phân)."""
    s = f"{float(x):,.{le}f}"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def so_gon(x, le=2) -> str:
    """40 · 0,78 · 1,3 (bỏ số 0 thừa)."""
    s = f"{float(x):.{le}f}"
    if "." in s:                       # chỉ bỏ số 0 thừa sau dấu thập phân (180 giữ nguyên là 180)
        s = s.rstrip("0").rstrip(".")
    return (s or "0").replace(".", ",")


def luong(x, dv="", ten="", kho=False) -> str:
    """Số lượng kèm đơn vị, đọc như người trong bếp: 9 quả · 10 gói 460 g · 25 kg. Xem don_vi.py."""
    return don_vi.luong(x, dv, ten, kho)


def tien(x) -> str:
    """25,4 triệu hoặc 190.000đ."""
    x = float(x)
    if abs(x) >= 1_000_000:
        return f"{x / 1e6:.1f}".replace(".", ",") + " triệu"
    return so_vn(round(x)) + "đ"


def ngay_ngan(d) -> str:
    d = pd.Timestamp(d)
    return f"{d.day:02d}/{d.month:02d}"


def ngay_day_du(d) -> str:
    d = pd.Timestamp(d)
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def nhan(loai: str, chu: str) -> str:
    return f'<span class="nhan nhan-{loai}">{esc(chu)}</span>'


def nhan_muc(muc: str) -> str:
    return nhan(*NHAN_MUC.get(muc, ("on", "Ổn")))


_RE_SO = re.compile(r"^\s*(?:[+−–-]?\s?\d[\d.,]*(?:\s*[^\d\s:/]+){0,3}\s*|[–-]|)$")


def bang_html(tieu_de: list, dong: list) -> str:
    """Bảng chữ tự xuống dòng (không cắt chữ ở màn hình hẹp). Ô là HTML đã escape sẵn; dòng nhóm: ('nhom', 'Tên')."""
    o = [d for d in dong if not (isinstance(d, tuple) and d[0] == "nhom")]
    so = [i > 0 and bool(o) and "Ngày" not in t and any(re.sub("<[^>]+>", "", str(d[i])).strip() for d in o) and all(_RE_SO.match(re.sub("<[^>]+>", "", str(d[i]))) for d in o) for i, t in enumerate(tieu_de)]      # cột toàn số thì dồn phải cho thẳng hàng
    lop = [' class="cot-so"' if x else "" for x in so]
    kq = ['<table class="bang"><thead><tr>' + "".join(f"<th{l}>{esc(t)}</th>" for t, l in zip(tieu_de, lop)) + "</tr></thead><tbody>"]
    for d in dong:
        if isinstance(d, tuple) and d[0] == "nhom":
            kq.append(f'<tr class="nhom"><td colspan="{len(tieu_de)}">{esc(d[1])}</td></tr>')
        else:
            kq.append("<tr>" + "".join(f"<td{l}>{c}</td>" for c, l in zip(d, lop)) + "</tr>")
    kq.append("</tbody></table>")
    return "".join(kq)


_RE_TIEN = re.compile(r"(\d{1,3}(?:\.\d{3}){2,})đ")


def cau_ngan(ly_do: str, ten: str = "", ten_ncc: dict = None) -> list:
    """Rút gọn ly_do_soat của Kiểm soát: bỏ ngoặc, đổi tiền lớn sang 'x,y triệu', bỏ tên món ở đầu câu."""
    s = re.sub(r"\s*\([^)]*\)", "", ly_do or "")
    s = _RE_TIEN.sub(lambda m: tien(int(m.group(1).replace(".", ""))), s)
    s = re.sub(r"(\d)\.(\d{1,2})(?!\d)", r"\1,\2", s)       # 19.0% → 19,0% · 0.8 hộp → 0,8 hộp
    if ten_ncc:
        s = re.sub(r"\bNCC\d+\b", lambda m: re.sub(r"\s*\([^)]*\)", "", ten_ncc.get(m.group(0), m.group(0))), s)
    ten = re.sub(r"\s*\([^)]*\)", "", ten or "")          # câu của Kiểm soát đã bỏ phần trong ngoặc
    kq = []
    for c in re.split(r"\.\s+", s):
        c = c.strip().rstrip(".").strip()
        if ten and c.startswith(ten + ":"):
            c = c[len(ten) + 1:].strip()
        if c:
            kq.append(c[0].upper() + c[1:])
    return kq


# ------------------------------------------------------------------ biểu đồ Plotly: khung chung
def khung_bieu_do(fig, tieu_de: str, cao: int = 340, ngat: int = 46, le_phai: int = 12):
    """Áp mẫu chung: nền trong suốt, chỉ lưới ngang mờ, không legend, không zoom; tiêu đề = câu kết luận."""
    dong_tieu_de = textwrap.wrap(tieu_de, ngat) or [""]
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=12, color=MAU["phu"]),
        title=dict(text="<b>" + "<br>".join(dong_tieu_de) + "</b>", x=0, xref="container", xanchor="left", y=1, yref="container", yanchor="top", pad=dict(t=18, l=6),
                   font=dict(family=FONT, size=16, color=MAU["chu"])),
        height=cao, showlegend=False, dragmode=False, transition=dict(duration=0),
        margin=dict(l=8, r=le_phai, t=44 + 24 * len(dong_tieu_de), b=8),
        hoverlabel=dict(font=dict(family=FONT, size=12)),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, showline=False, fixedrange=True, automargin=True,
                     tickfont=dict(size=12, color=MAU["phu"]))
    fig.update_yaxes(showgrid=True, gridcolor=MAU["luoi"], zeroline=False, showline=False, fixedrange=True,
                     automargin=True, tickfont=dict(size=12, color=MAU["phu"]))
    return fig


def ve_bieu_do(fig):
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False, "scrollZoom": False})


# ------------------------------------------------------------------ số liệu mô phỏng 13 tuần
TEP_SO_LIEU = Path(__file__).resolve().parent.parent / "mo_phong" / "so_lieu_13_tuan.csv"   # xuat_dashboard.py tạo ra
TEP_DON = TEP_SO_LIEU.with_name("don_13_tuan.csv")


def mo_phong() -> dict:
    return _mo_phong(phong.ma())


@st.cache_data(ttl=300, show_spinner=False, max_entries=30)
def _mo_phong(ma_phong) -> dict:
    """So 2 cách đặt hàng trên cùng dòng khách, bằng lần chạy agent THẬT 89 đêm (mo_phong/xuat_dashboard.py).

    Chi nguyên liệu = phần ĐÃ DÙNG + phần HỦY (theo giá thấp nhất trong BangGia), KHÔNG tính hàng còn nằm kho:
    cách đặt đơn giản dồn ~31 triệu hàng tồn cuối kỳ, lấy tiền mua ra so sẽ thổi phồng phần lời của ShelfMate.
    """
    tk = pd.read_csv(TEP_SO_LIEU, parse_dates=["ngay"])
    dm, dl, nl = doc("DanhMucMon"), doc("DinhLuong"), doc("NguyenLieu")
    d1, d2 = tk["ngay"].min(), tk["ngay"].max()

    bh = doc("BanHang").copy()
    bh["ngay"] = pd.to_datetime(bh["ngay"])
    bh = bh[(bh["ngay"] >= d1) & (bh["ngay"] <= d2)].merge(dm[["ma_mon", "gia_ban_vnd"]], on="ma_mon", how="left")
    bh["dt"] = (num(bh["so_luong"]) * num(bh["gia_ban_vnd"])).fillna(0)
    bh["tuan"] = bh["ngay"] - pd.to_timedelta(bh["ngay"].dt.weekday, unit="D")
    tuan = pd.date_range(bh["tuan"].min(), bh["tuan"].max(), freq="7D")

    bg = doc("BangGia")
    tk["gia"] = tk["ma_nl"].map(num(bg["don_gia_vnd"]).groupby(bg["ma_nl"]).min())
    tk["ty_le"] = (tk["thieu"] / tk["nhu_cau"].where(tk["nhu_cau"] > 0)).clip(0, 1).fillna(0)

    kq = {"d1": d1, "d2": d2, "so_ngay": int(bh["ngay"].nunique()), "tong_dt": float(bh["dt"].sum()),
          "tuan": list(tuan), "ten_nl": nl.set_index("ma_nl")["ten_nl"].to_dict(), "cs": {}}
    for cs, g in tk.groupby("chinh_sach"):
        # mức mất của 1 món trong 1 ngày = tỉ lệ thiếu LỚN NHẤT trong các nguyên liệu của món đó
        m = dl[["ma_mon", "ma_nl"]].merge(g[["ngay", "ma_nl", "ty_le"]], on="ma_nl")
        mat = m.groupby(["ngay", "ma_mon"])["ty_le"].max().rename("mat").reset_index()
        x = bh.merge(mat, on=["ngay", "ma_mon"], how="left").fillna({"mat": 0})
        x["mat_vnd"] = x["mat"] * x["dt"]
        co_thieu = g[g["thieu"] > 1e-6]
        kq["cs"][cs] = {
            "mat": float(x["mat_vnd"].sum()),
            "chi": float((g["da_dung"] * g["gia"]).sum() + g["tien_huy"].sum()),
            "huy": float(g["tien_huy"].sum()),
            "ton_cuoi": float((g["ton_hien_tai"] * g["gia"])[g["ngay"] == d2].sum()),
            "ngay_thieu": int(co_thieu["ngay"].nunique()),
            "luot_thieu": int(len(co_thieu)),
            "mat_tuan": x.groupby("tuan")["mat_vnd"].sum().reindex(tuan, fill_value=0.0).tolist(),
            "luot_nl": co_thieu.groupby("ma_nl").size().to_dict(),
        }
    kq["dt_tuan"] = bh.groupby("tuan")["dt"].sum().reindex(tuan, fill_value=0.0).tolist()
    sf, dg = kq["cs"].get(KEY_SHELF), kq["cs"].get(KEY_DON_GIAN)
    if sf and dg:
        kq["giu_lai"] = dg["mat"] - sf["mat"]
        kq["chi_them"] = sf["chi"] - dg["chi"]
        kq["loi"] = kq["giu_lai"] - kq["chi_them"]
        kq["ty_le_loi"] = kq["loi"] / kq["tong_dt"] if kq["tong_dt"] else 0.0
    return kq


# ------------------------------------------------------------------ đội agent: sự kiện của 1 đêm
@st.cache_data(show_spinner=False)
def nhat_ky_89_dem() -> list:
    """89 đêm agent đã chạy thật (mo_phong/xuat_dashboard.py ghi ra), kèm chuyện xảy ra hôm sau."""
    return json.loads((cau_hinh.THU_MUC_GOC / "mo_phong" / "nhat_ky_89_dem.json").read_text(encoding="utf-8"))


_TU_KHOA_VAI = [  # (từ khóa trong cột ai/viec, vai) – xét từ trên xuống
    ("du_bao", "du_bao"), ("dubao", "du_bao"), ("kiem_soat", "kiem_soat"), ("soat", "kiem_soat"),
    ("mua_hang", "mua_hang"), ("lap_don", "mua_hang"), ("thu_kho", "thu_kho"), ("nhap_kho", "thu_kho"),
    ("lien_lac", "lien_lac_ncc"), ("ncc", "lien_lac_ncc"), ("telegram", "chu_quan"), ("thong_bao", "chu_quan"),
    ("bot", "chu_quan"), ("chu_quan", "chu_quan"), ("duyet", "chu_quan"),
]


def _vai(ai: str, viec: str = ""):
    for chuoi in (str(ai).lower(), str(viec).lower()):
        for tu, vai in _TU_KHOA_VAI:
            if tu in chuoi:
                return vai
    return None


def _ngay_cua(luc) -> str:
    return str(luc)[:10]


def _gio_cua(luc) -> str:
    return str(luc)[11:19]


def su_kien_dem(ngay) -> list:
    """Các việc của 1 đêm, theo giờ. Mỗi phần tử: {"gio","agent","viec","ket_qua"}.

    Nguồn: NhatKy + TinNhanNCC + NhapKho (theo ngày ghi) + DonDeXuat (nối qua ma_don của tin gửi NCC).
    Việc không có giờ (suy ra từ DonDeXuat) có gio = "—" và đứng trước các việc có giờ.
    """
    d = pd.Timestamp(ngay).strftime("%Y-%m-%d")
    cac = []   # (khóa sắp xếp, sự kiện)

    nk = doc_hoac_rong("NhatKy")
    if {"luc", "ai", "viec"} <= set(nk.columns):
        for r in nk[nk["luc"].astype(str).str[:10] == d].itertuples():
            if str(r.viec).startswith("goi_ai"):         # dòng kỹ thuật ghi lần gọi AI, không phải việc của agent
                continue
            vai = _vai(r.ai, r.viec)
            if vai:
                cac.append((1, _gio_cua(r.luc), {"gio": _gio_cua(r.luc), "agent": vai,
                            "viec": str(r.viec).replace("_", " ").capitalize(),
                            "ket_qua": str(getattr(r, "chi_tiet", "") or "")[:90]}))

    ncc = doc_hoac_rong("NhaCungCap")
    ten_ncc = ncc.set_index("ma_ncc")["ten_ncc"].to_dict() if "ma_ncc" in ncc.columns else {}
    tin = doc_hoac_rong("TinNhanNCC")
    ma_don_hom_nay = []
    if {"luc", "chieu", "noi_dung"} <= set(tin.columns):
        for r in tin[tin["luc"].astype(str).str[:10] == d].itertuples():
            ma_don_hom_nay.append(str(getattr(r, "ma_don", "")))
            ten = ten_ncc.get(getattr(r, "ma_ncc", ""), getattr(r, "ma_ncc", ""))
            if r.chieu == "di":
                cac.append((1, _gio_cua(r.luc), {"gio": _gio_cua(r.luc), "agent": "lien_lac_ncc",
                            "viec": f"{'Báo lỗi giao hàng cho' if str(getattr(r, 'loai', '')) == 'bao_loi' else 'Gửi tin đặt hàng cho'} {ten}", "ket_qua": f"Đơn {getattr(r, 'ma_don', '')}"}))
            else:
                cac.append((1, _gio_cua(r.luc), {"gio": _gio_cua(r.luc), "agent": "nha_cung_cap",
                            "viec": f"{ten} trả lời", "ket_qua": f"“{str(r.noi_dung)[:80]}”"}))
                loai = str(getattr(r, "loai", "") or "")
                if loai:
                    cac.append((1, _gio_cua(r.luc) + "~", {"gio": _gio_cua(r.luc), "agent": "lien_lac_ncc",
                                "viec": "AI xếp loại tin trả lời", "ket_qua": LOAI_TIN.get(loai, loai)}))

    nhap = doc_hoac_rong("NhapKho")
    if {"luc", "anh"} <= set(nhap.columns):
        for anh, g in nhap[nhap["luc"].astype(str).str[:10] == d].groupby("anh"):
            tc = num(g["do_tin_cay"]).mean() if "do_tin_cay" in g.columns else float("nan")
            kq = f"{len(g)} dòng" + ("" if pd.isna(tc) else f", độ tin cậy {so_gon(tc)}")
            gio = _gio_cua(g["luc"].iloc[0])
            cac.append((1, gio, {"gio": gio, "agent": "thu_kho", "viec": "Đọc ảnh hóa đơn", "ket_qua": kq}))

    # Việc suy từ DonDeXuat (không có giờ) – chỉ thêm khi nhật ký chưa có việc của vai đó
    co_vai = {s["agent"] for _, _, s in cac}
    don = doc_hoac_rong("DonDeXuat")
    if ma_don_hom_nay and "ma_don" in don.columns:
        g = don[don["ma_don"].astype(str).isin(ma_don_hom_nay)]
        if not g.empty:
            tong = num(g["thanh_tien"]).fillna(0).sum()
            if "mua_hang" not in co_vai:
                cac.append((0, "1", {"gio": "—", "agent": "mua_hang", "viec": "Lập đơn đề xuất",
                            "ket_qua": f"{len(g)} dòng, {tien(tong)}"}))
            if "kiem_soat" not in co_vai and "muc" in g.columns:
                n_cb, n_ch = int((g["muc"] == "canh_bao").sum()), int((g["muc"] == "chan").sum())
                kq = "Ổn, không có cảnh báo" if not (n_cb or n_ch) else f"{n_cb} cảnh báo, {n_ch} chặn"
                cac.append((0, "2", {"gio": "—", "agent": "kiem_soat", "viec": "Soát đơn theo 4 luật", "ket_qua": kq}))
            if "chu_quan" not in co_vai and "trang_thai" in g.columns and g["trang_thai"].isin(["da_duyet", "da_gui"]).any():
                cac.append((0, "3", {"gio": "—", "agent": "chu_quan", "viec": "Chủ quán duyệt đơn",
                            "ket_qua": f"Đơn {g['ma_don'].iloc[0]} đã duyệt"}))
    cac.sort(key=lambda t: (t[0], t[1]))
    return [s for _, _, s in cac]


def ngay_co_nhat_ky() -> list:
    """Các ngày (YYYY-MM-DD, mới nhất trước) có ít nhất 1 việc của đội agent trong nhật ký."""
    ung_vien = set()
    for ten, cot in (("NhatKy", "luc"), ("TinNhanNCC", "luc"), ("NhapKho", "luc")):
        b = doc_hoac_rong(ten)
        if cot in b.columns:
            ung_vien |= {str(x)[:10] for x in b[cot].dropna() if len(str(x)) >= 10}
    return sorted((n for n in ung_vien if su_kien_dem(n)), reverse=True)
