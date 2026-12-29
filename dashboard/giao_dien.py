"""GIAO DIỆN: bộ icon tiệm bánh (SVG tự vẽ) và các khối HTML dùng chung (thẻ, nhãn, thanh, sóng chân trang).

Không đọc dữ liệu, không gọi AI. Chỉ nhận chữ và số rồi trả về HTML để st.markdown(..., unsafe_allow_html=True) vẽ.
Mọi màu lấy từ chung.MAU nên đổi màu ở .streamlit/config.toml và bảng MAU là cả trang đổi theo.
"""
import html as _html

esc = _html.escape

import json
import re

import streamlit as st

import chung

# Màu mặc định cho icon (đúng bảng màu tiệm bánh)
NET, CHINH, SANG, HONG = "#4A2C21", "#D98A3D", "#F6DCC4", "#C9485B"


# ------------------------------------------------------------------ icon: mỗi hàm trả phần ruột SVG (khung 48×48)
def _croissant(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<ellipse cx="7" cy="33" rx="4" ry="6.5" transform="rotate(-62 7 33)" fill="{b}"/>'
            f'<ellipse cx="41" cy="33" rx="4" ry="6.5" transform="rotate(62 41 33)" fill="{b}"/>'
            f'<ellipse cx="14" cy="27" rx="6" ry="9" transform="rotate(-38 14 27)" fill="{b}"/>'
            f'<ellipse cx="34" cy="27" rx="6" ry="9" transform="rotate(38 34 27)" fill="{b}"/>'
            f'<ellipse cx="24" cy="23" rx="7.5" ry="11" fill="{b}"/></g>'
            f'<path d="M21 14c-1 4-1 9 0 13M27 14c1 4 1 9 0 13" stroke="{c}" stroke-width="1.6" fill="none" stroke-linecap="round"/>')


def _cupcake(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M12 27h24l-3 15H15z" fill="{d}"/>'
            f'<path d="M18 27l1.5 15M24 27v15M30 27l-1.5 15" fill="none"/>'
            f'<ellipse cx="24" cy="26" rx="13" ry="5" fill="{c}"/>'
            f'<ellipse cx="24" cy="20.5" rx="10" ry="4.8" fill="{c}"/>'
            f'<ellipse cx="24" cy="15.5" rx="7" ry="4.3" fill="{c}"/></g>'
            f'<circle cx="24" cy="9.5" r="3.2" fill="{d}" stroke="{a}" stroke-width="1.4"/>')


def _banh_lat(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M7 24h27v14H7z" fill="{b}"/><path d="M34 24l8-8v14l-8 8z" fill="{a}" fill-opacity=".55"/>'
            f'<path d="M7 24l8-8h27l-8 8z" fill="{c}"/>'
            f'<path d="M7 29.5h27M7 34h27" stroke="{c}" fill="none"/></g>'
            f'<circle cx="28" cy="12" r="3.4" fill="{d}" stroke="{a}" stroke-width="1.4"/>')


def _banh_mi(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M6 33c0-10 8-17 18-17s18 7 18 17v4a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3z" fill="{b}"/></g>'
            f'<path d="M16 22l4 6M24 20l4 7M32 22l3 6" stroke="{c}" stroke-width="2.2" stroke-linecap="round" fill="none"/>')


def _baguette(a, b, c, d):
    return (f'<g transform="rotate(-32 24 24)" stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<rect x="2" y="16.5" width="44" height="15" rx="7.5" fill="{b}"/>'
            f'<path d="M12 19l4 10M21 19l4 10M30 19l4 10" stroke="{c}" stroke-width="2.2" fill="none"/></g>')


def _lua_mi(a, b, c, d):
    ha = "".join(f'<ellipse cx="{x}" cy="{y}" rx="2.6" ry="4.6" transform="rotate({r} {x} {y})" fill="{b}" stroke="{a}" stroke-width="1.3"/>'
                 for x, y, r in [(19, 14, -30), (29, 14, 30), (18.5, 23, -30), (29.5, 23, 30), (19.5, 32, -30), (28.5, 32, 30)])
    return (f'<path d="M24 42V8" stroke="{a}" stroke-width="1.8" stroke-linecap="round" fill="none"/>{ha}'
            f'<ellipse cx="24" cy="7" rx="2.6" ry="4.4" fill="{b}" stroke="{a}" stroke-width="1.3"/>')


def _chef(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M14 30c-5 0-8-3-8-7 0-4 3-7 7-7 1-4 5-6 9-5 4-1 8 1 9 5 4 0 7 3 7 7s-3 7-8 7z" fill="{c}"/>'
            f'<path d="M14 30h20v10H14z" fill="{b}"/><path d="M19 34v3M24 34v3M29 34v3" fill="none"/></g>')


def _gio(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M8 20h32l-4 20H12z" fill="{b}"/><path d="M15 20c0-8 4-12 9-12s9 4 9 12" fill="none"/>'
            f'<path d="M17 25l1 10M24 25v10M31 25l-1 10" stroke="{c}" fill="none"/></g>')


def _khien(a, b, c, d):
    return (f'<path d="M24 6l15 5v11c0 9-6 16-15 20C15 38 9 31 9 22V11z" fill="{c}" stroke="{a}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<path d="M17 24l5 5 9-10" stroke="{b}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')


def _thu(a, b, c, d):
    return (f'<rect x="6" y="11" width="36" height="26" rx="4" fill="{c}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M7 14l17 13 17-13" stroke="{a}" stroke-width="1.6" fill="none" stroke-linejoin="round"/>'
            f'<circle cx="37" cy="12" r="4.5" fill="{d}"/>')


def _xe_giao(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M4 14h24v20H4z" fill="{c}"/><path d="M28 21h9l6 7v6H28z" fill="{b}"/>'
            f'<circle cx="13" cy="35" r="4" fill="{a}"/><circle cx="35" cy="35" r="4" fill="{a}"/></g>'
            f'<circle cx="13" cy="35" r="1.4" fill="{c}"/><circle cx="35" cy="35" r="1.4" fill="{c}"/>')


def _ke_kho(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M6 8v34M42 8v34M6 24h36M6 41h36" fill="none"/>'
            f'<rect x="10" y="12" width="11" height="12" rx="1.5" fill="{b}"/><rect x="24" y="16" width="14" height="8" rx="1.5" fill="{c}"/>'
            f'<rect x="10" y="29" width="14" height="12" rx="1.5" fill="{c}"/><rect x="27" y="31" width="10" height="10" rx="1.5" fill="{b}"/></g>')


def _xu_huong(a, b, c, d):
    return (f'<path d="M6 40h36" stroke="{a}" stroke-width="1.6" stroke-linecap="round"/>'
            f'<rect x="9" y="28" width="6" height="12" rx="1.5" fill="{c}"/><rect x="21" y="21" width="6" height="19" rx="1.5" fill="{c}"/>'
            f'<rect x="33" y="14" width="6" height="26" rx="1.5" fill="{c}"/>'
            f'<path d="M7 24l10-7 9 4 14-13" stroke="{b}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')


def _vi(a, b, c, d):
    return (f'<rect x="5" y="12" width="38" height="27" rx="5" fill="{c}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M5 20h38" stroke="{a}" stroke-width="1.6"/><rect x="29" y="25" width="14" height="9" rx="3" fill="{b}" stroke="{a}" stroke-width="1.6"/>'
            f'<circle cx="34" cy="29.5" r="1.6" fill="{a}"/>')


def _lich(a, b, c, d):
    return (f'<rect x="7" y="10" width="34" height="31" rx="5" fill="{c}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M7 19h34M15 6v8M33 6v8" stroke="{a}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<circle cx="17" cy="27" r="2" fill="{b}"/><circle cx="24" cy="27" r="2" fill="{b}"/><circle cx="31" cy="27" r="2" fill="{b}"/>'
            f'<circle cx="17" cy="34" r="2" fill="{b}"/><circle cx="24" cy="34" r="2" fill="{b}"/>')


def _canh_bao(a, b, c, d):
    return (f'<path d="M24 7l18 32H6z" fill="{c}" stroke="{a}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<path d="M24 18v10" stroke="{b}" stroke-width="3.2" stroke-linecap="round"/><circle cx="24" cy="34" r="2" fill="{b}"/>')


def _tich(a, b, c, d):
    return (f'<circle cx="24" cy="24" r="17" fill="{c}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M16 25l6 6 11-13" stroke="{b}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')


# nguyên liệu
def _bao_bot(a, b, c, d):
    return (f'<path d="M12 12c-1 8-2 20 0 30h24c2-10 1-22 0-30z" fill="{c}" stroke="{a}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<path d="M12 12l4-6h16l4 6" fill="{b}" stroke="{a}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<path d="M24 38V22M24 26l-4-3M24 26l4-3M24 31l-4-3M24 31l4-3" stroke="{b}" stroke-width="1.8" stroke-linecap="round" fill="none"/>')


def _duong(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round"><path d="M8 18l16-8 16 8-16 8z" fill="{c}"/>'
            f'<path d="M8 18v14l16 8V26z" fill="{b}" fill-opacity=".45"/><path d="M40 18v14l-16 8V26z" fill="{b}" fill-opacity=".8"/></g>')


def _bo(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round"><path d="M6 22l12-7h24l-12 7z" fill="{c}"/>'
            f'<path d="M6 22h24v14H6z" fill="{b}"/><path d="M30 22l12-7v14l-12 7z" fill="{b}" fill-opacity=".6"/></g>'
            f'<path d="M10 27h16" stroke="{c}" stroke-width="2" stroke-linecap="round"/>')


def _socola(a, b, c, d):
    o = "".join(f'<rect x="{12 + 8 * i}" y="{10 + 9 * j}" width="7" height="8" rx="1.5" fill="{b}" stroke="{a}" stroke-width="1.2"/>'
                for i in range(3) for j in range(4))
    return f'<rect x="9" y="7" width="30" height="36" rx="4" fill="{a}"/>{o}'


def _trung(a, b, c, d):
    return (f'<path d="M24 6c8 0 13 11 13 19a13 13 0 0 1-26 0C11 17 16 6 24 6z" fill="{c}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M17 27c0 4 3 7 7 7" stroke="{b}" stroke-width="2.2" stroke-linecap="round" fill="none"/>')


def _sua(a, b, c, d):
    return (f'<path d="M14 18l10-9 10 9v24H14z" fill="{c}" stroke="{a}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<path d="M14 24h20v10H14z" fill="{b}"/><path d="M24 9v9M14 18h20" stroke="{a}" stroke-width="1.4"/>')


def _dau(a, b, c, d):
    h = "".join(f'<ellipse cx="{x}" cy="{y}" rx=".9" ry="1.5" fill="{c}"/>' for x, y in [(19, 24), (25, 22), (31, 25), (22, 30), (28, 31), (24, 36)])
    return (f'<path d="M17 9c3-3 11-3 14 0" stroke="{b}" stroke-width="3" stroke-linecap="round" fill="none"/>'
            f'<path d="M24 41C12 36 9 26 11 19c1-4 5-6 13-6s12 2 13 6c2 7-1 17-13 22z" fill="{d}" stroke="{a}" stroke-width="1.6" stroke-linejoin="round"/>{h}')


def _hu(a, b, c, d):
    return (f'<rect x="12" y="6" width="24" height="7" rx="2.5" fill="{b}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M13 13h22v26a4 4 0 0 1-4 4H17a4 4 0 0 1-4-4z" fill="{c}" stroke="{a}" stroke-width="1.6"/>'
            f'<path d="M18 22h12M18 28h12" stroke="{b}" stroke-width="2" stroke-linecap="round"/>')


def _cha(a, b, c, d):
    return (f'<g stroke="{a}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="M12 15h22a8 8 0 0 1 0 18H12z" fill="{d}"/><ellipse cx="12" cy="24" rx="6" ry="9" fill="{c}"/>'
            f'<path d="M20 15v18M28 15v18" stroke="{c}" fill="none"/></g>')


ICON = {
    "croissant": _croissant, "cha": _cha, "cupcake": _cupcake, "banh_lat": _banh_lat, "banh_mi": _banh_mi, "baguette": _baguette,
    "lua_mi": _lua_mi, "chef": _chef, "gio": _gio, "khien": _khien, "thu": _thu, "xe_giao": _xe_giao, "ke_kho": _ke_kho,
    "xu_huong": _xu_huong, "vi": _vi, "lich": _lich, "canh_bao": _canh_bao, "tich": _tich,
    "bao_bot": _bao_bot, "duong": _duong, "bo": _bo, "socola": _socola, "trung": _trung, "sua": _sua, "dau": _dau, "hu": _hu,
}

# icon theo từ khóa trong tên nguyên liệu / tên món (không phân biệt hoa thường, dấu giữ nguyên tiếng Việt)
_TU_KHOA = [("croissant", "croissant"), ("sừng bò", "croissant"), ("baguette", "baguette"), ("bánh mì dài", "baguette"),
            ("combo", "banh_mi"), ("tart", "dau"), ("bột", "bao_bot"), ("đường", "duong"), ("bơ", "bo"),
            ("sô-cô-la", "socola"), ("socola", "socola"), ("trứng", "trung"), ("sữa", "sua"), ("trái cây", "dau"),
            ("men", "hu"), ("muối", "hu"), ("hạt", "lua_mi"), ("ngũ cốc", "lua_mi"), ("chả", "cha"),
            ("cupcake", "cupcake"), ("muffin", "cupcake"), ("cake", "banh_lat"), ("bánh kem", "banh_lat")]


def ten_icon(ten: str, mac_dinh: str = "banh_mi") -> str:
    t = str(ten).lower()
    for tu, ic in _TU_KHOA:
        if tu in t:
            return ic
    return mac_dinh


def icon(ten: str, kich_co: int = 40, net: str = NET, chinh: str = CHINH, sang: str = SANG, nhan: str = HONG) -> str:
    """SVG của 1 icon: net = nét viền, chinh = màu chính, sang = màu nhạt, nhan = màu điểm nhấn."""
    ham = ICON.get(ten, _banh_mi)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="{kich_co}" height="{kich_co}" '
            f'style="display:block;flex:none" aria-hidden="true">{ham(net, chinh, sang, nhan)}</svg>')


# ------------------------------------------------------------------ khối giao diện dùng chung
def ve(noi_dung: str) -> None:
    """Vẽ HTML (có SVG). Markdown coi dòng thụt lề / dòng trống là mã nên gộp HTML thành 1 dòng."""
    st.markdown("".join(d.strip() for d in noi_dung.splitlines()), unsafe_allow_html=True)


def ic(ten: str, kich_co: int = 40) -> str:
    m = chung.MAU
    return icon(ten, kich_co, net=m["socola"], chinh=m["caramel"], sang=m["bot"], nhan="#C9485B")


def o_icon(ten: str, tone: str = "bot", kich_co: int = 30, o: int = 54) -> str:
    """Icon trong ô vuông bo tròn có nền nhạt (kiểu thẻ số liệu)."""
    return f'<div class="o-icon t-{tone}" style="width:{o}px;height:{o}px">{ic(ten, kich_co)}</div>'


def loi_tat(cac: list) -> None:
    """Thanh lối tắt dính dưới thanh menu. cac = [(neo, tên)], neo trùng id của phần trong trang."""
    with st.container(key="loi_tat"):
        ve('<nav class="loi-tat" aria-label="Lối tắt trong trang">' + "".join(f'<a href="#{esc(n)}" target="_self">{esc(t)}</a>' for n, t in cac) + "</nav>")


def cuon_toi(neo: str) -> None:
    """Vừa bấm từ tiệm 3D sang: cuộn tới đúng mục. Trang vẽ dần nên thử lại vài lần cho tới khi mục đó hiện và đứng yên."""
    st.components.v1.html(f"""<script>
const w = window.parent, neo = {json.dumps(neo)}; let lan = 0, cu = null;
const h = setInterval(() => {{ const o = w.document.getElementById(neo) || (lan > 25 && w.document.getElementById("toi-nay")); lan++;
  if (o) {{ const y = o.getBoundingClientRect().top; if (cu === null || Math.abs(y - cu) > 4) o.scrollIntoView({{block: "start"}}); cu = o.getBoundingClientRect().top; }}
  if (lan > 40) clearInterval(h); }}, 120);
for (const s of ["wheel", "touchstart", "keydown", "pointerdown"]) w.addEventListener(s, () => clearInterval(h), {{once: true, passive: true}});
</script>""", height=0)


def tieu_muc(so: str, ten: str, phu: str = "", neo: str = "") -> str:
    """Tiêu đề phần: số thứ tự nhỏ · tên (chữ có chân) · đường kẻ mảnh. neo = id để thanh lối tắt nhảy tới."""
    dinh = f' id="{esc(neo)}"' if neo else ""
    phu_html = f'<span class="muc-phu">{esc(phu)}</span>' if phu else ""
    return (f'<div class="muc-tieu"{dinh}>{f'<span class="muc-so">{esc(so)}</span>' if so else ""}<span class="muc-ten">{esc(ten)}</span>'
            f'<span class="muc-dong"></span>{phu_html}</div>')


def thanh(pct: float, mau: str) -> str:
    return f'<div class="thanh"><div style="width:{max(0.0, min(pct, 1.0)) * 100:.1f}%;background:{mau}"></div></div>'


TEN_THU = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
CHU_O_NGAY = ('<div class="chu-o"><span class="on-du">T2</span> đủ dùng <span class="on-sau">T2</span> đơn tối sau sẽ lo '
              '<span class="on-thieu">T2</span> thiếu, không kịp hàng</div>')


def o_ngay(ds) -> str:
    """Dãy ô thứ trong tuần: xanh = đủ, nhạt = đơn các tối sau vẫn kịp, đỏ = thiếu thật. ds = [(ngày, trạng thái)]."""
    return '<span class="o-ngay">' + "".join(f'<span class="on-{t}">{TEN_THU[n.weekday()]}</span>' for n, t in ds) + "</span>"


def hero(mat_nho: str, tieu_de: str, dong_phu: str, hinh: list) -> str:
    """Tiêu đề đầu trang: chữ bên trái, 2-3 vòm cửa chứa icon bánh bên phải (như trang Hitchin)."""
    vom = "".join(f'<div class="vom" style="height:{cao}px">{ic(ten, kich)}</div>' for ten, cao, kich in hinh)
    return (f'<div class="hero"><div class="hero-chu"><div class="mat-nho">{esc(mat_nho)}</div>'
            f'<div class="hero-tieu-de">{tieu_de}</div><div class="hero-phu">{dong_phu}</div></div>'
            f'<div class="hero-hinh">{vom}</div></div>')


def chan_trang(dong: str) -> str:
    """Chân trang màu socola có viền sóng (như chân trang Hitchin)."""
    m = chung.MAU
    return (f'<div class="chan-tr"><svg viewBox="0 0 1440 48" preserveAspectRatio="none" style="display:block;width:100%;height:34px">'
            f'<path d="M0 26C120 4 240 4 360 22S600 44 720 26 960 2 1080 20 1320 40 1440 18V48H0z" fill="{m["socola"]}"/></svg>'
            f'<div class="chan-chu"><div class="chan-tieu-de">{esc(chung.TEN_SHELF)}</div><div>{dong}</div></div></div>')
