"""TRANG 2 · KẾT QUẢ & ĐỘI AGENT. Rộng toàn màn: kết luận · 4 con số · đội làm việc · 3 biểu đồ · an toàn.

Chỉ ĐỌC dữ liệu. Mọi con số do Python tính (chung.mo_phong, kiem_soat.soat); AI không tạo con số nào.
"""
import json
import re
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import cau_hinh
import chung
from agents import kiem_soat
from chung import (KEY_DON_GIAN, KEY_SHELF, MAU, TEN_DON_GIAN, TEN_DON_GIAN_NGAN, TEN_SHELF, VAI_TRO, an_toan,
                   cau_ngan, doc_hoac_rong, esc, khung_bieu_do, ngay_day_du, ngay_ngan, nhan,
                   nhan_muc, num, rgba, so_gon, so_vn, tien, ve_bieu_do)
from giao_dien import chan_trang, hero, ic, o_icon, tieu_muc, ve

BUOC_GIAY = 1.2      # mỗi bước khi chạy tự động
NB = "\u00a0"        # dấu cách không ngắt dòng: giữ nguyên tên nguyên liệu trong tiêu đề biểu đồ


# ------------------------------------------------------------------ đầu trang + kết luận
def tieu_de_trang(ms):
    d1, d2 = ms["d1"], ms["d2"]
    ve(hero("Kết quả thử nghiệm", f'{TEN_SHELF} · {len(ms["tuan"])} tuần',
            f'{d1.day}/{d1.month}–{d2.day}/{d2.month}/{d2.year} · cùng dòng khách thật của tiệm, so 2 cách đặt hàng: '
            f'{TEN_SHELF} và {esc(TEN_DON_GIAN)}.', [("baguette", 104, 54), ("cupcake", 136, 62), ("lua_mi", 104, 54)]))


def ket_luan(ms):
    """Kết luận trước, con số sau: chi thêm bao nhiêu, giữ lại bao nhiêu, lời thêm bao nhiêu."""
    sf, dg = ms["cs"][KEY_SHELF], ms["cs"][KEY_DON_GIAN]
    n_tuan, loi = len(ms["tuan"]), ms["loi"]
    co_loi = loi >= 0
    tieu_de = (f"{TEN_SHELF} lời thêm {tien(loi)} sau {n_tuan} tuần" if co_loi
               else f"{TEN_SHELF} chưa có lợi: lỗ thêm {tien(-loi)} sau {n_tuan} tuần")
    chi = (f"Chi thêm {tien(ms['chi_them'])} nguyên liệu" if ms["chi_them"] >= 0 else f"Chi bớt {tien(-ms['chi_them'])} nguyên liệu")
    it_hon = sf["ngay_thieu"] < dg["ngay_thieu"]
    vi_sao = (f"{chi} (đã dùng + hủy), đổi lại đủ hàng bán hơn: doanh thu mất vì hết hàng giảm từ {tien(dg['mat'])} "
              f"xuống {tien(sf['mat'])}." if it_hon else
              f"{chi}; số ngày thiếu nguyên liệu là {sf['ngay_thieu']} so với {dg['ngay_thieu']}.")
    o = lambda tieu, so: f'<div class="pt-o"><div class="chu-thich">{esc(tieu)}</div><div class="so-nho">{esc(so)}</div></div>'
    ve(f'<div class="qd qd-{"on" if co_loi else "can_sua"}"><div class="tieu-the">Kết luận</div>'
       f'{nhan("on", "Có lợi") if co_loi else nhan("can_sua", "Chưa có lợi")}'
       f'<div class="qd-tieu-de">{esc(tieu_de)}</div><div class="noi-dung">{esc(vi_sao)}</div>'
       f'<div class="pt">{o("Doanh thu giữ lại", tien(ms["giu_lai"]))}<span class="pt-toan">−</span>'
       f'{o("Chi thêm nguyên liệu", tien(ms["chi_them"]))}<span class="pt-toan">=</span>'
       f'{o("Lời thêm" if co_loi else "Lỗ thêm", tien(abs(loi)))}</div></div>')


# ------------------------------------------------------------------ khối 1: 4 thẻ số
def _the_kpi(tieu: str, so: str, phu: str, ten_ic: str, tone: str, dau: bool = False, chip: str = "", nho: bool = False) -> str:
    lop_so = "so" if dau else "so-nho"
    kieu_so = ' style="font-size:24px"' if nho else ""
    return (f'<div class="the kpi{" kpi-dau" if dau else ""}">{o_icon(ten_ic, tone, 32, 58)}<div class="kpi-than">'
            f'<div class="tieu-the">{esc(tieu)}</div><div class="{lop_so}"{kieu_so}>{esc(so)}</div>{chip}'
            f'<div class="chu-thich">{esc(phu)}</div></div></div>')


def khoi_1_the_so(ms):
    sf, dg = ms["cs"][KEY_SHELF], ms["cs"][KEY_DON_GIAN]
    n_tuan = len(ms["tuan"])
    ve(tieu_muc("01", "Bốn con số chính", "tính từ dữ liệu 13 tuần"))
    ca = [
        _the_kpi("Lời thêm" if ms["loi"] >= 0 else "Chênh lệch", tien(ms["loi"]),
                 f'{"+" if ms["ty_le_loi"] >= 0 else ""}{so_vn(ms["ty_le_loi"] * 100, 1)}% doanh thu {n_tuan} tuần', "vi", "hat_de", dau=True),
        _the_kpi("Ngày có nguyên liệu bị thiếu", f'{sf["ngay_thieu"]} vs {dg["ngay_thieu"]}',
                 f'trên {ms["so_ngay"]} ngày · {"ít" if sf["ngay_thieu"] <= dg["ngay_thieu"] else "nhiều"} hơn '
                 f'{abs(dg["ngay_thieu"] - sf["ngay_thieu"])} ngày', "lich", "bot"),
        _the_kpi("Doanh thu giữ lại", tien(ms["giu_lai"]), "nhờ ít hết hàng hơn", "banh_mi", "hong"),
        _the_kpi("Hàng còn nằm kho", f'{so_gon(sf["ton_cuoi"] / 1e6, 1)} vs {so_gon(dg["ton_cuoi"] / 1e6, 1)} tr',
                 f'ngày cuối kỳ · hủy {tien(sf["huy"])} so với {tien(dg["huy"])}', "bao_bot", "kem"),
    ]
    ve(f'<div class="luoi-4">{"".join(ca)}</div><div class="chu-thich" style="margin-top:12px">Doanh thu mất là ước tính: '
       'phần nguyên liệu thiếu quy ra phần bánh không làm được. Số ShelfMate đứng trước, đặt đơn giản đứng sau. '
       'Giá nguyên liệu là giá giả định của nhóm.</div>')


# ------------------------------------------------------------------ khối 2: đội agent
NUT = ["du_bao", "mua_hang", "kiem_soat", "chu_quan", "lien_lac_ncc", "nha_cung_cap", "thu_kho"]
TEN_NUT = {"du_bao": "Dự báo", "mua_hang": "Mua hàng", "kiem_soat": "Kiểm soát", "chu_quan": "Chủ quán duyệt (Telegram)",
           "lien_lac_ncc": "Liên lạc NCC", "nha_cung_cap": "Nhà cung cấp giao", "thu_kho": "Thủ kho"}
CONG_CU = {"du_bao": "Python", "mua_hang": "Python", "kiem_soat": "Python", "chu_quan": "Python + AI",
           "lien_lac_ncc": "Python + AI", "nha_cung_cap": "Bên ngoài", "thu_kho": "Python + AI"}
ICON_NUT = {"du_bao": "xu_huong", "mua_hang": "gio", "kiem_soat": "khien", "chu_quan": "chef",
            "lien_lac_ncc": "thu", "nha_cung_cap": "xe_giao", "thu_kho": "ke_kho"}
# vị trí (cột, hàng) trên lưới 7 cột: ô · mũi tên · ô · mũi tên · ô · mũi tên · ô — hàng 2 chạy ngược lại (rắn)
VI_TRI = {"du_bao": (1, 1), "mua_hang": (3, 1), "kiem_soat": (5, 1), "chu_quan": (7, 1),
          "lien_lac_ncc": (7, 3), "nha_cung_cap": (5, 3), "thu_kho": (3, 3)}
MUI_TEN = [("→", 2, 1), ("→", 4, 1), ("→", 6, 1), ("↓", 7, 2), ("←", 6, 3), ("←", 4, 3)]


def trang_thai_o(agent: str, su_kien: list, buoc: int) -> str:
    """dang = đang làm · xong = đã làm · chua = chưa tới."""
    if buoc < 0 or not any(s["agent"] == agent for s in su_kien):
        return "chua"
    if buoc >= len(su_kien):
        return "xong"
    if su_kien[buoc]["agent"] == agent:
        return "dang"
    dau = min(i for i, s in enumerate(su_kien) if s["agent"] == agent)
    return "xong" if dau <= buoc else "chua"


def html_doi_agent(su_kien: list, buoc: int) -> str:
    cac_o = []
    for nut, (cot, hang) in VI_TRI.items():
        tt = trang_thai_o(nut, su_kien, buoc)
        tone = {"dang": "hat_de", "xong": "bot", "chua": "kem"}[tt]
        nhan_cc = nhan("on" if "AI" in CONG_CU[nut] else "trung", CONG_CU[nut])
        cac_o.append(f'<div class="nut nut-{tt}" style="grid-column:{cot};grid-row:{hang}">{o_icon(ICON_NUT[nut], tone, 30, 50)}'
                     f'<div class="nut-ten">{esc(TEN_NUT[nut])}</div><div>{nhan_cc}</div></div>')
    for ky_hieu, cot, hang in MUI_TEN:
        cac_o.append(f'<div class="mui-ten" style="grid-column:{cot};grid-row:{hang}">{ky_hieu}</div>')
    return f'<div class="so-do">{"".join(cac_o)}</div>'


def ve_doi_agent(su_kien: list, buoc_hien_tai: int, khung=None) -> None:
    """Vẽ 7 ô theo luồng. `khung` là st.empty() nếu muốn vẽ đè lên bước trước (khi chạy tự động)."""
    html = "".join(d.strip() for d in html_doi_agent(su_kien, buoc_hien_tai).splitlines())
    (khung if khung is not None else st).markdown(html, unsafe_allow_html=True)


def html_nhat_ky(su_kien: list, buoc: int, ngay_hien: str) -> str:
    dong = []
    for i, s in enumerate(su_kien):
        if i == buoc:
            nen, dam, mau = MAU["on_nen"], "600", MAU["chu"]
        elif i < buoc:
            nen, dam, mau = "transparent", "400", MAU["chu"]
        else:
            nen, dam, mau = "transparent", "400", MAU["phu"]
        dong.append(
            f'<div style="padding:8px 10px;border-bottom:1px solid {MAU["luoi"]};background:{nen};font-weight:{dam};color:{mau};border-radius:6px">'
            f'<div style="font-size:16px;line-height:1.45;overflow-wrap:anywhere">{esc(s["gio"])} · {esc(VAI_TRO.get(s["agent"], s["agent"]))} · {esc(s["viec"])}</div>'
            f'<div style="font-size:13px;color:{MAU["phu"]};font-weight:400;overflow-wrap:anywhere">{esc(s["ket_qua"])}</div></div>')
    return (f'<div class="noi-dung" style="font-weight:600;margin-bottom:6px">Nhật ký đêm {esc(ngay_hien)}</div>'
            + "".join(dong))


def _chon_dem(ngay):
    st.session_state["dem_xem"] = ngay


def _dem_hut_ke_tiep(cac):
    hut = [r["ngay"] for r in cac if r["thieu"]]
    sau = [n for n in hut if n > st.session_state.get("dem_xem", "")]
    _chon_dem((sau or hut or [cac[0]["ngay"]])[0])


def khoi_2_doi_agent():
    cac = chung.nhat_ky_89_dem()
    ve(tieu_muc("02", f"Đội agent chạy thật {len(cac)} đêm", "chọn đêm bất kỳ, xem từng bước"))
    ve('<div class="chu-thich" style="font-size:14px">Mỗi đêm agent chỉ được nhìn số bán tới tối đó, sau đó mới mở số bán thật của ngày mai ra chấm. '
       'Số bán lấy từ một tiệm bánh ở Pháp (Kaggle). Giả định chủ quán duyệt mọi đơn và nhà cung cấp giao đủ.</div>')
    vua_chay = chung.ngay_co_nhat_ky()
    nguon = "da_chay"
    if vua_chay:
        nguon = st.radio("Xem", ["da_chay", "vua_chay"], horizontal=True, key="nguon_dem", label_visibility="collapsed",
                         format_func={"da_chay": f"{len(cac)} đêm đã chạy", "vua_chay": "Đêm vừa chạy trên máy này"}.get)
    if nguon == "vua_chay":
        chon = st.selectbox("Chọn đêm", vua_chay, format_func=lambda k: f"Đêm {ngay_day_du(k)}")
        su_kien, r = chung.su_kien_dem(chon), None
    else:
        theo_ngay = {r["ngay"]: r for r in cac}
        st.session_state.setdefault("dem_xem", cac[0]["ngay"])
        chon = st.select_slider("Kéo để chọn đêm", list(theo_ngay), key="dem_xem", format_func=ngay_ngan)
        a, b, c = st.columns(3)
        a.button("Đêm đầu tiên 03/07", on_click=_chon_dem, args=(cac[0]["ngay"],))
        b.button("Đêm trước lễ 14/07", on_click=_chon_dem, args=("2022-07-13",))
        c.button("Đêm bị hụt hàng kế tiếp ›", on_click=_dem_hut_ke_tiep, args=(cac,))
        r = theo_ngay[chon]
        su_kien = chung.su_kien_da_chay(r)
    n = len(su_kien)
    khoa = f"buoc_{nguon}_{chon}"
    st.session_state.setdefault(khoa, n)         # mở trang: hiện bản đã xong, bấm nút để xem lại từng bước

    cot_trai, cot_phai = st.columns(2, gap="large")
    khung_nhat_ky = cot_phai.empty()
    with cot_trai:
        b1, b2 = st.columns(2)
        chay = b1.button("Xem đội làm việc", key="chay_doi")
        tung = b2.button("Từng bước ›", key="tung_buoc")
        khung_so_do = st.empty()
        khung_chu = st.empty()

    def ve_buoc(b: int):
        ve_doi_agent(su_kien, b, khung_so_do)
        cau = su_kien[b] if b < n else su_kien[-1]
        khung_chu.markdown(f'<div class="noi-dung"><b>{esc(VAI_TRO.get(cau["agent"], cau["agent"]))}</b>: {esc(cau["viec"])}. {esc(cau["ket_qua"])}</div>',
                           unsafe_allow_html=True)
        khung_nhat_ky.markdown(html_nhat_ky(su_kien, b, ngay_ngan(chon)), unsafe_allow_html=True)

    if chay:
        for b in range(n):
            ve_buoc(b)
            time.sleep(BUOC_GIAY)
        st.session_state[khoa] = n
    elif tung:
        hien = st.session_state[khoa]
        st.session_state[khoa] = 0 if hien >= n else hien + 1
    ve_buoc(st.session_state[khoa])
    if r and r["don"]:
        _vi_sao(r)
    if nguon == "da_chay":
        _the_bieu_do("bd_dem", lambda: an_toan("Dự báo và bán thật", bd_du_bao_89, cac))


def _vi_sao(r):
    """Lý do từng món do agent Mua hàng tự viết, và tin nhắn thật mà agent Liên lạc soạn."""
    ten = doc_hoac_rong("NhaCungCap").set_index("ma_ncc")["ten_ncc"].str.replace(r"\s*\(.*\)", "", regex=True).to_dict()

    def doi(cau):
        for ma, t in ten.items():
            cau = cau.replace(ma, t)
        return re.sub(r"(\d)\.(\d{1,2})(?!\d)", r"\1,\2", cau)
    dong = "".join(f'<tr><td>{esc(d["ten_nl"])}</td><td style="white-space:nowrap">{so_gon(d["so_luong"])} {esc(d["don_vi"])}</td>'
                   f'<td>{esc(doi(d["ly_do"]))}</td></tr>' for d in r["don"])
    tin = "".join(f'<div class="noi-dung" style="margin-top:10px"><b>{esc(ten.get(m, m))}</b><br>{esc(t).replace(chr(10), "<br>")}</div>'
                  for m, t in r["tin"].items())
    ve(f'<div class="the" style="margin:14px 0"><details class="gap" style="margin-top:0;border-top:none;padding-top:0"><summary>Vì sao agent đặt {len(r["don"])} món này</summary>'
       f'<table class="bang"><thead><tr><th>Món</th><th>Đặt</th><th>Agent giải thích</th></tr></thead><tbody>{dong}</tbody></table></details>'
       f'<details class="gap"><summary>Tin nhắn gửi {len(r["tin"])} nhà cung cấp</summary>{tin}</details></div>')


def bd_du_bao_89(cac):
    ngay = [pd.Timestamp(r["ngay"]) + pd.Timedelta(days=1) for r in cac]
    that, doan = [r["ban_that"] for r in cac], [r["du_bao"] for r in cac]
    lech = sum(abs(a - b) for a, b in zip(that, doan)) / sum(that)
    hut = [i for i, r in enumerate(cac) if r["thieu"]]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ngay, y=that, mode="lines", line=dict(color=MAU["don_gian"], width=3),
                             hovertemplate="%{x|%d/%m}: bán thật %{y} cái<extra></extra>"))
    fig.add_trace(go.Scatter(x=ngay, y=doan, mode="lines", line=dict(color=MAU["shelf"], width=2.5),
                             hovertemplate="%{x|%d/%m}: agent đoán %{y} cái<extra></extra>"))
    fig.add_trace(go.Scatter(x=[ngay[i] for i in hut], y=[that[i] for i in hut], mode="markers",
                             marker=dict(size=11, color=MAU["can_sua"], line=dict(color=MAU["the"], width=2)),
                             text=[", ".join(d["ten"] for d in cac[i]["thieu"]) for i in hut],
                             hovertemplate="%{x|%d/%m}: hụt %{text}<extra></extra>"))
    # Nhãn đặt trong vùng trống phía trên, bên phải (sau tháng 8 số bán thấp dần)
    for k, (chu, mau) in enumerate((("Bán thật", MAU["phu"]), ("Agent đoán", MAU["shelf"]), ("● Ngày bị hụt hàng", MAU["can_sua"]), ("Chạm 0 = tiệm nghỉ", MAU["phu"]))):
        fig.add_annotation(xref="paper", yref="paper", x=0.99, y=0.98 - k * 0.09, text=f"<b>{chu}</b>", showarrow=False,
                           xanchor="right", font=dict(size=13, color=mau))
    khung_bieu_do(fig, f"Mỗi ngày agent đoán lệch trung bình {so_vn(lech * 100, 1)}%, và {len(cac) - len(hut)}/{len(cac)} ngày không hụt món nào",
                  cao=380, ngat=110)
    fig.update_xaxes(tickformat="%d/%m", dtick=14 * 86400000, tick0=ngay[0])
    fig.update_yaxes(rangemode="tozero")
    ve_bieu_do(fig)


# ------------------------------------------------------------------ khối 3: 3 biểu đồ
def _the_bieu_do(khoa: str, ve):
    with st.container(key=f"the_{khoa}"):
        ve()


def bd_thac_nuoc(ms):
    chi, giu, loi = ms["chi_them"] / 1e6, ms["giu_lai"] / 1e6, ms["loi"] / 1e6
    nhan_loi = "Lời thêm" if loi >= 0 else "Lỗ thêm"
    fig = go.Figure(go.Bar(
        x=["Chi thêm nguyên liệu", "Doanh thu giữ lại", nhan_loi],
        y=[-chi, giu, loi], base=[0, -chi, 0],
        marker=dict(color=[MAU["de_y"], MAU["shelf"], MAU["shelf"]], opacity=[1, 0.55, 1]),
        text=[f"-{so_gon(chi, 1)} triệu", f"+{so_gon(giu, 1)} triệu", f"{so_gon(loi, 1)} triệu"],
        textposition="outside", cliponaxis=False, textfont=dict(size=13, color=MAU["chu"]), hoverinfo="skip"))
    fig.add_hline(y=0, line_color=MAU["vien"], line_width=1)
    fig.update_yaxes(range=[-chi * 1.7, max(giu, loi) * 1.2])
    khung_bieu_do(fig, f"Chi thêm {tien(ms['chi_them'])}, giữ lại {tien(ms['giu_lai'])}, "
                       f"{nhan_loi.lower().replace(' ', NB)} {tien(abs(ms['loi'])).replace(' ', NB)}", cao=360, ngat=44)
    ve_bieu_do(fig)


def bd_duong_tuan(ms):
    sf = [v / 1e6 for v in ms["cs"][KEY_SHELF]["mat_tuan"]]
    dg = [v / 1e6 for v in ms["cs"][KEY_DON_GIAN]["mat_tuan"]]
    nhan_tuan = [ngay_ngan(t) for t in ms["tuan"]]
    chenh = [a - b for a, b in zip(dg, sf)]
    n_it = sum(1 for a, b in zip(sf, dg) if round(a, 1) < round(b, 1))     # so ở độ chính xác 0,1 triệu
    thu_tu = sorted(range(len(chenh)), key=lambda i: -chenh[i])
    top2 = thu_tu[:2]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=nhan_tuan, y=dg, mode="lines+markers", line=dict(color=MAU["don_gian"], width=2.5),
                             marker=dict(size=6), hovertemplate="%{x}: %{y:.1f} triệu<extra></extra>"))
    fig.add_trace(go.Scatter(x=nhan_tuan, y=sf, mode="lines+markers", line=dict(color=MAU["shelf"], width=3),
                             marker=dict(size=7), fill="tonexty", fillcolor=rgba(MAU["shelf"], 0.12),
                             hovertemplate="%{x}: %{y:.1f} triệu<extra></extra>"))
    cuoi = nhan_tuan[-1]
    len_ = 10 if sf[-1] >= dg[-1] else -10          # đường nào cao hơn thì nhãn nằm trên, khỏi chồng chữ
    fig.add_annotation(x=cuoi, y=sf[-1], text=TEN_SHELF, showarrow=False, xanchor="left", xshift=12, yshift=len_,
                       font=dict(size=12, color=MAU["shelf"]))
    fig.add_annotation(x=cuoi, y=dg[-1], text=TEN_DON_GIAN_NGAN, showarrow=False, xanchor="left", xshift=12, yshift=-len_,
                       font=dict(size=12, color=MAU["phu"]))
    for i in top2:
        fig.add_annotation(x=nhan_tuan[i], y=dg[i], text=f"Tuần {nhan_tuan[i]}: giữ lại {so_gon(chenh[i], 1)} triệu",
                           showarrow=True, arrowcolor=MAU["phu"], arrowwidth=1, arrowhead=0, ax=0, ay=-30,
                           font=dict(size=12, color=MAU["chu"]))
    i_nhan = thu_tu[2] if len(thu_tu) > 2 else thu_tu[0]
    if chenh[i_nhan] > 0.1 * max(dg + sf):
        fig.add_annotation(x=nhan_tuan[i_nhan], y=(dg[i_nhan] + sf[i_nhan]) / 2, text="phần giữ lại được", showarrow=False,
                           xanchor="left", xshift=8, font=dict(size=12, color=MAU["shelf"]))

    tuan_dong = sorted(range(len(ms["dt_tuan"])), key=lambda i: -ms["dt_tuan"][i])[:4]
    if all(i in tuan_dong for i in top2):
        cuoi_tieu_de = "giữ lại nhiều nhất ở các tuần cao điểm"
    else:
        cuoi_tieu_de = f"giữ lại nhiều nhất ở tuần {nhan_tuan[top2[0]]} ({tien(chenh[top2[0]] * 1e6)})"
    khung_bieu_do(fig, f"Hết hàng ít hơn ở {n_it}/{len(sf)} tuần — {cuoi_tieu_de}", cao=380, ngat=110, le_phai=130)
    fig.update_yaxes(range=[0, max(dg + sf) * 1.3], ticksuffix=" tr")
    ve_bieu_do(fig)


def bd_dumbbell(ms):
    sf_nl, dg_nl = ms["cs"][KEY_SHELF]["luot_nl"], ms["cs"][KEY_DON_GIAN]["luot_nl"]
    ma_het = sorted(set(ms["ten_nl"]) | set(sf_nl) | set(dg_nl))
    dong = [(ms["ten_nl"].get(m, m), sf_nl.get(m, 0), dg_nl.get(m, 0)) for m in ma_het]
    dong.sort(key=lambda r: -(r[2] - r[1]))            # chênh lệch lớn nhất lên trên
    ten = [r[0] for r in dong]
    fig = go.Figure()
    for t, a, b in dong:
        fig.add_trace(go.Scatter(x=[a, b], y=[t, t], mode="lines", line=dict(color=MAU["vien"], width=3), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[r[2] for r in dong], y=ten, mode="markers+text", marker=dict(size=11, color=MAU["don_gian"]),
                             text=[str(r[2]) if r[2] != r[1] else "" for r in dong], textposition="middle right",
                             textfont=dict(size=12, color=MAU["phu"]), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[r[1] for r in dong], y=ten, mode="markers+text", marker=dict(size=11, color=MAU["shelf"]),
                             text=[str(r[1]) if r[2] != r[1] else f"{r[1]} (bằng nhau)" for r in dong],
                             textposition=["middle left" if r[1] < r[2] else "middle right" for r in dong],
                             textfont=dict(size=12, color=MAU["shelf"]), hoverinfo="skip"))
    # tên ghi thẳng cạnh 2 chấm của hàng đầu (không dùng legend)
    t0, a0, b0 = dong[0]
    fig.add_annotation(x=a0, y=t0, text=TEN_SHELF, showarrow=False, yshift=20, font=dict(size=12, color=MAU["shelf"]))
    if b0 != a0:
        fig.add_annotation(x=b0, y=t0, text=TEN_DON_GIAN_NGAN, showarrow=False, yshift=20, font=dict(size=12, color=MAU["phu"]))
    k = sum(1 for r in dong if r[1] < r[2])
    hai = [r[0].replace(" ", NB) for r in dong[:2]]
    khung_bieu_do(fig, f"Thiếu ít hơn ở {k}/{len(dong)} nguyên liệu, rõ nhất là {hai[0]} và {hai[1]}", cao=380, ngat=48, le_phai=40)
    fig.update_xaxes(showgrid=False, rangemode="tozero", visible=False)          # không lưới dọc; số ghi trực tiếp cạnh chấm
    fig.update_yaxes(autorange="reversed", showgrid=True, gridcolor=MAU["luoi"], tickfont=dict(size=12, color=MAU["chu"]))
    ve_bieu_do(fig)


def khoi_3_bieu_do(ms):
    ve(tieu_muc("03", "So sánh hai cách đặt hàng", "doanh thu mất vì hết hàng, tính theo tuần"))
    a, c = st.columns(2, gap="large")
    with a:
        _the_bieu_do("bd_a", lambda: an_toan("Thác nước", bd_thac_nuoc, ms))
    with c:
        _the_bieu_do("bd_c", lambda: an_toan("So sánh theo nguyên liệu", bd_dumbbell, ms))
    _the_bieu_do("bd_b", lambda: an_toan("Doanh thu mất theo tuần", bd_duong_tuan, ms))


# ------------------------------------------------------------------ khối 4: an toàn
@st.cache_data(ttl=600, show_spinner=False)
def soat_nhieu_dem() -> dict:
    """Đếm kết quả Kiểm soát trên mọi đơn ShelfMate đã lập trong lần chạy 89 đêm."""
    don = pd.read_csv(chung.TEP_DON)
    return {"dem": int(don["ma_don"].nunique()), "dong": len(don), "canh_bao": int((don["muc"] == "canh_bao").sum()),
            "chan": int((don["muc"] == "chan").sum())}


def _don_gui_khi_chua_duyet():
    tin = doc_hoac_rong("TinNhanNCC")
    don = doc_hoac_rong("DonDeXuat")
    if tin.empty or "chieu" not in tin.columns or "ma_don" not in don.columns or "trang_thai" not in don.columns:
        return 0, "hệ thống không bao giờ tự gửi"
    di = tin[tin["chieu"] == "di"]
    chua = set(don.loc[don["trang_thai"].isin(["cho_duyet", "da_bo"]), "ma_don"])
    return int(di["ma_don"].isin(chua).sum()), f"kiểm tra trên {len(di)} tin đã gửi cho nhà cung cấp"


def khoi_4_an_toan():
    ve(tieu_muc("04", "An toàn", "kiểm tra hệ thống không tự làm bậy"))
    ncc = doc_hoac_rong("NhaCungCap")
    ten_ncc = ncc.set_index("ma_ncc")["ten_ncc"].to_dict() if "ma_ncc" in ncc.columns else {}

    so_gui, phu_gui = _don_gui_khi_chua_duyet()
    cac_the = [_the_kpi("Đơn tự gửi khi chưa duyệt", str(so_gui), phu_gui, "thu", "bot")]
    try:
        r = soat_nhieu_dem()
        cac_the.append(_the_kpi(f'Kiểm soát trên {r["dem"]} đêm', f'{r["canh_bao"]} cảnh báo · {r["chan"]} chặn',
                                f'trên {so_vn(r["dong"])} dòng đơn của {TEN_SHELF}', "khien", "hat_de", nho=True))
    except Exception as e:
        cac_the.append(_the_kpi("Kiểm soát nhiều đêm", "—", f"chưa tính được: {e}", "khien", "hat_de"))
    try:
        duong = cau_hinh.THU_MUC_GOC / "du_lieu" / "don_bat_thuong.json"
        d = kiem_soat.soat(json.loads(duong.read_text(encoding="utf-8")))[0]
        ly_do = (cau_ngan(d["ly_do_soat"], d.get("ten_nl", ""), ten_ncc) or ["không có cảnh báo"])[0]
        ten_muc = dict(on="Ổn", canh_bao="Để ý", chan="Chặn")[d["muc"]]
        cac_the.append(
            f'<div class="the kpi">{o_icon("canh_bao", "hong", 32, 58)}<div class="kpi-than"><div class="tieu-the">Thử đơn bất thường</div>'
            f'<div class="noi-dung dam">{esc(so_gon(d["so_luong"]))} {esc(d["don_vi"])} {esc(d["ten_nl"])} → {esc(ten_muc)}</div>'
            f'<div>{nhan_muc(d["muc"])}</div><div class="chu-thich">{esc(ly_do)}</div></div></div>')
    except Exception as e:
        cac_the.append(_the_kpi("Thử đơn bất thường", "—", f"chưa có đơn mẫu: {e}", "canh_bao", "hong"))
    cac_the.append(_the_kpi("Con số do AI tạo", "0", "Python tính toàn bộ", "tich", "kem"))
    ve(f'<div class="luoi-4">{"".join(cac_the)}</div>')


# ------------------------------------------------------------------ trang
def hien_thi():
    st.markdown("<style>.block-container{max-width:1280px !important;margin-left:auto;margin-right:auto}</style>",
                unsafe_allow_html=True)
    ms = an_toan("Số liệu mô phỏng", chung.mo_phong)
    co_so = bool(ms) and "loi" in ms
    if co_so:
        tieu_de_trang(ms)
        ve('<div style="height:18px"></div>')
        an_toan("Kết luận", ket_luan, ms)
        an_toan("Bốn con số chính", khoi_1_the_so, ms)
    an_toan("Đội agent làm việc", khoi_2_doi_agent)
    if co_so:
        an_toan("Biểu đồ so sánh", khoi_3_bieu_do, ms)
    an_toan("An toàn", khoi_4_an_toan)
    ve(chan_trang("Python tính mọi con số · AI chỉ đọc, hiểu, diễn đạt."))
