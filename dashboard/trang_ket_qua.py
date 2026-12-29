"""TRANG KẾT QUẢ CHẠY THỬ: bằng chứng cho người muốn soi (thầy cô, chủ quán kỹ tính). Một trang, đọc từ trên xuống:

    được gì so với cách đặt quen tay → vì sao, nói thẳng → đoán có sát không → cái gì thật, cái gì giả định

Chỉ ĐỌC dữ liệu. Mọi con số lấy từ các file do mo_phong/xuat_dashboard.py và mo_phong/kiem_lai.py ghi ra, không gõ tay.
"""
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import cau_hinh
import chung
from agents import kiem_soat
from chung import (KEY_DON_GIAN, KEY_SHELF, MAU, TEN_DON_GIAN_NGAN, TEN_SHELF, an_toan, cau_ngan,
                   doc_hoac_rong, esc, khung_bieu_do, ngay_ngan, nhan, so_gon, so_vn, tien, ve_bieu_do)
from giao_dien import chan_trang, tieu_muc, ve

NB = "\u00a0"        # dấu cách không ngắt dòng: giữ nguyên tên nguyên liệu trong tiêu đề biểu đồ


def loi(cau: str, phu: str = "") -> None:
    """Câu kết luận của màn: chữ to, người ngồi xa vẫn đọc được."""
    ve(f'<div class="loi">{esc(cau)}</div>' + (f'<div class="loi-phu">{esc(phu)}</div>' if phu else ""))


def _json(ten: str) -> dict:
    return json.loads((cau_hinh.THU_MUC_GOC / "mo_phong" / ten).read_text(encoding="utf-8"))


def _the_bieu_do(khoa: str, ham):
    with st.container(key=f"the_{khoa}"):
        ham()


def _ten_ncc_gon() -> dict:
    ncc = doc_hoac_rong("NhaCungCap")
    if "ma_ncc" not in ncc.columns:
        return {}
    return ncc.set_index("ma_ncc")["ten_ncc"].str.replace(r"\s*\(.*\)", "", regex=True).to_dict()


# ------------------------------------------------------------------ được gì
def _so_sanh(ten: str, a: float, b: float, chu, phu: str = "") -> str:
    """Hai thanh ngang: ShelfMate và đặt đơn giản. Số ghi ngay trên thanh, không cần chú giải."""
    lon = max(a, b) or 1
    thanh = lambda v, lop, ai: (f'<div class="ss-hang"><div class="ss-ai">{esc(ai)}</div><div class="ss-ray"><div class="ss-thanh {lop}" style="width:{max(v / lon * 100, 1.5):.1f}%"></div></div>'
                                f'<div class="ss-so {lop}-chu">{esc(chu(v))}</div></div>')
    return (f'<div class="ss"><div class="ss-ten"><div class="hang-ten" style="font-size:18px">{esc(ten)}</div><div class="chu-thich">{esc(phu)}</div></div>'
            f'<div>{thanh(a, "ss-sf", TEN_SHELF)}{thanh(b, "ss-dg", TEN_DON_GIAN_NGAN)}</div></div>')


def khoi_duoc_gi(ms):
    sf, dg = ms["cs"][KEY_SHELF], ms["cs"][KEY_DON_GIAN]
    luot = lambda c: sum(c["luot_nl"].values())
    loi("Đỡ hụt hàng khi khách tăng vọt, mà không phải chôn vốn vào kho",
        f"Cùng một dòng khách trong {len(ms['tuan'])} tuần, so với quán đặt “bằng tuần trước, thêm 10%”.")
    ve('<div class="the cach">' + _so_sanh("Lượt nguyên liệu bị thiếu", luot(sf), luot(dg), lambda v: f"{v:.0f} lượt", f"trong {ms['so_ngay']} ngày")
       + _so_sanh("Doanh thu mất vì hết hàng", sf["mat"], dg["mat"], tien, "ước tính từ phần bánh không làm được")
       + _so_sanh("Hàng còn nằm kho", sf["ton_cuoi"], dg["ton_cuoi"], tien, "vốn chôn trong kho, ngày cuối kỳ")
       + _so_sanh("Hàng hư phải bỏ", sf["huy"], dg["huy"], tien, "gần như ngang nhau") + "</div>")
    ve('<div class="cach-nho"></div>')
    _the_bieu_do("bd_b", lambda: an_toan("Doanh thu mất theo tuần", bd_theo_tuan, ms))
    chenh = [a - b for a, b in zip(dg["mat_tuan"], sf["mat_tuan"])]
    dinh = max(range(len(chenh)), key=lambda i: chenh[i])
    con_lai = sum(c for i, c in enumerate(chenh) if i != dinh)
    ve(f'<div class="nhac"><b>Nói thẳng:</b> gần như toàn bộ lợi thế nằm ở tuần {ngay_ngan(ms["tuan"][dinh])}, lúc khách tăng vọt dịp lễ. '
       f'Các tuần còn lại cộng lại, {"hai cách giữ được doanh thu gần như nhau" if abs(con_lai) < 1e6 else "ShelfMate hơn " + tien(con_lai) if con_lai > 0 else "ShelfMate thua " + tien(-con_lai)}. '
       f'Nhưng để được vậy, cách đặt đơn giản phải ôm lượng hàng tồn gấp {so_gon(dg["ton_cuoi"] / sf["ton_cuoi"], 0)} lần.</div>')
    with st.expander("Tính ra tiền thì sao?"):
        o = lambda t, s: f'<div class="pt-o"><div class="chu-thich">{esc(t)}</div><div class="so-nho">{esc(s)}</div></div>'
        ve(f'<div class="pt" style="margin-top:0">{o("Doanh thu giữ lại", tien(ms["giu_lai"]))}<span class="pt-toan">−</span>'
           f'{o("Nguyên liệu dùng thêm và hủy", tien(ms["chi_them"]))}<span class="pt-toan">=</span>'
           f'{o("Lời thêm" if ms["loi"] >= 0 else "Lỗ thêm", tien(abs(ms["loi"])))}</div>'
           f'<div class="chu-thich" style="margin-top:12px">Bằng {so_vn(abs(ms["ty_le_loi"]) * 100, 1)}% doanh thu {len(ms["tuan"])} tuần. Đây là ước tính: giá nguyên liệu do nhóm giả định, '
           'và coi như khách không mua món khác khi hết bánh.</div>')
    with st.expander("Thiếu món nào nhiều nhất?"):
        an_toan("So sánh theo nguyên liệu", bd_dumbbell, ms)


def bd_theo_tuan(ms):
    """Cột đôi từng tuần. Chỉ ghi số ở tuần có mất doanh thu để không rối."""
    sf = [v / 1e6 for v in ms["cs"][KEY_SHELF]["mat_tuan"]]
    dg = [v / 1e6 for v in ms["cs"][KEY_DON_GIAN]["mat_tuan"]]
    x = [ngay_ngan(t) for t in ms["tuan"]]
    fig = go.Figure()
    for y, mau, chu, ten in ((dg, MAU["don_gian"], MAU["phu"], TEN_DON_GIAN_NGAN), (sf, MAU["shelf"], MAU["shelf"], TEN_SHELF)):
        fig.add_trace(go.Bar(x=x, y=y, marker_color=mau, text=[so_gon(v, 1) if v >= 0.05 else "" for v in y], textposition="outside",
                             textangle=0, constraintext="none", textfont=dict(size=14, color=chu), cliponaxis=False, hovertemplate="Tuần %{x}: %{y:.1f} triệu<extra>" + ten + "</extra>"))
    for k, (chu, mau) in enumerate(((f"■ {TEN_DON_GIAN_NGAN}", MAU["phu"]), (f"■ {TEN_SHELF}", MAU["shelf"]))):
        fig.add_annotation(xref="paper", yref="paper", x=0.99, y=0.98 - k * 0.11, text=f"<b>{chu}</b>", showarrow=False, xanchor="right", font=dict(size=14, color=mau))
    khung_bieu_do(fig, "Doanh thu mất từng tuần (triệu đồng)", cao=320, ngat=110)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.05)
    fig.update_yaxes(range=[0, max(dg + sf) * 1.15], showticklabels=False, showgrid=False)
    fig.update_xaxes(type="category")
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
                             textfont=dict(size=14, color=MAU["phu"]), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[r[1] for r in dong], y=ten, mode="markers+text", marker=dict(size=11, color=MAU["shelf"]),
                             text=[str(r[1]) if r[2] != r[1] else f"{r[1]} (bằng nhau)" for r in dong],
                             textposition=["middle left" if r[1] < r[2] else "middle right" for r in dong],
                             textfont=dict(size=14, color=MAU["shelf"]), hoverinfo="skip"))
    # tên ghi thẳng cạnh 2 chấm của hàng đầu (không dùng legend)
    t0, a0, b0 = dong[0]
    fig.add_annotation(x=a0, y=t0, text=TEN_SHELF, showarrow=False, yshift=20, font=dict(size=14, color=MAU["shelf"]))
    if b0 != a0:
        fig.add_annotation(x=b0, y=t0, text=TEN_DON_GIAN_NGAN, showarrow=False, yshift=20, font=dict(size=14, color=MAU["phu"]))
    k = sum(1 for r in dong if r[1] < r[2])
    hai = [r[0].replace(" ", NB) for r in dong[:2]]
    khung_bieu_do(fig, f"Thiếu ít hơn ở {k}/{len(dong)} nguyên liệu, rõ nhất là {hai[0]} và {hai[1]}", cao=380, ngat=48, le_phai=40)
    fig.update_xaxes(showgrid=False, rangemode="tozero", visible=False)          # không lưới dọc; số ghi trực tiếp cạnh chấm
    fig.update_yaxes(autorange="reversed", showgrid=True, gridcolor=MAU["luoi"], tickfont=dict(size=14, color=MAU["chu"]))
    ve_bieu_do(fig)


# ------------------------------------------------------------------ có tin được không
@st.cache_data(ttl=600, show_spinner=False)
def soat_nhieu_dem() -> dict:
    """Đếm kết quả Kiểm soát trên mọi đơn ShelfMate đã lập trong lần chạy 89 đêm."""
    don = pd.read_csv(chung.TEP_DON)
    return {"dem": int(don["ma_don"].nunique()), "dong": len(don), "canh_bao": int((don["muc"] == "canh_bao").sum()),
            "chan": int((don["muc"] == "chan").sum())}


def _thu_don_sai() -> tuple:
    """Đưa đơn 900 kg bột cho Kiểm soát soát ngay lúc này. Trả (mức, câu lý do)."""
    don = json.loads((cau_hinh.THU_MUC_GOC / "du_lieu" / "don_bat_thuong.json").read_text(encoding="utf-8"))
    d = kiem_soat.soat(don)[0]
    return d["muc"], (cau_ngan(d["ly_do_soat"], d.get("ten_nl", ""), _ten_ncc_gon()) or [""])[0]


def khoi_tin_duoc(ms, cac):
    cx, kl, s = _json("do_chinh_xac.json"), _json("kiem_lai.json"), soat_nhieu_dem()
    ve(tieu_muc("", "Đoán có sát không"))
    _the_bieu_do("bd_dem", lambda: an_toan("Dự báo và bán thật", bd_du_bao_89, cac))
    muc, ly = an_toan("Thử đơn sai", _thu_don_sai) or ("", "")
    ve(f'<div class="nhac">Tính từng món, từng ngày thì khó hơn: lệch <b>{so_vn(cx["agent"], 1)}%</b>, còn lấy đại số bán cùng ngày tuần trước thì lệch {so_vn(cx["tuan_truoc"], 1)}%. '
       f'Đoán sai vẫn còn hàng rào phía sau: thử đặt 900 kg bột thì {"<b>đơn sai bị chặn</b>" if muc == "chan" else "đơn sai bị nhắc"}, vì {esc(ly[:1].lower() + ly[1:])}. '
       f'Trong {len(cac)} đêm, Kiểm soát nhắc {s["canh_bao"]} trên {so_vn(s["dong"])} dòng đơn.</div>')
    ve(tieu_muc("", "Cái gì thật, cái gì giả định"))
    luot = sum(ms["cs"][KEY_SHELF]["luot_nl"].values())
    dau, cuoi = pd.Timestamp(kl["dau"]), pd.Timestamp(kl["cuoi"])
    dong = [("Thật", "on", "Số bán từng ngày", "Của một tiệm bánh ở Pháp, dữ liệu mở trên Kaggle. Vì vậy ngày lễ cũng là lễ của Pháp."),
            ("Thật", "on", "Quyết định của agent", "Chạy lại từng đêm bằng đúng đoạn code đang dùng, không sửa tay."),
            ("Kiểm lại", "de_y", f"Thử trên giai đoạn khác, {ngay_ngan(dau)} đến {ngay_ngan(cuoi)}",
             f'Lượt thiếu {kl["shelfmate"]["luot_thieu"]} so với {kl["don_gian"]["luot_thieu"]}. Đổi lại, hàng hư {tien(kl["shelfmate"]["huy"])} so với {tien(kl["don_gian"]["huy"])}.'),
            ("Nói thẳng", "de_y", "Phần lớn kết quả đến từ luật đặt hàng, không phải từ AI",
             f'Giữ nguyên luật, thay AI bằng cách nhẩm trung bình 14 ngày: hụt {kl["bo_ai_13_tuan"]["luot_thieu"]} lượt so với {luot} của ShelfMate; '
             f'giai đoạn kia là {kl["bo_ai"]["luot_thieu"]} so với {kl["shelfmate"]["luot_thieu"]}. AI đáng giá hơn ở việc đọc hóa đơn và hiểu tin nhắn nhà cung cấp.'),
            ("Giả định", "trung", "Giá bán, giá nguyên liệu, công thức, nhà cung cấp", "Nhóm đặt theo giá tham khảo ở Việt Nam, tên nhà cung cấp là tên giả."),
            ("Giả định", "trung", "Chủ quán duyệt hết, nhà cung cấp giao đủ", "Đời thật sẽ khó hơn. Bước tiếp theo là thử ở một quán thật.")]
    ve('<div class="the">' + "".join(
        f'<div class="that"><div>{nhan(l, a)}</div><div><div class="hang-ten">{esc(b)}</div><div class="noi-dung">{esc(c)}</div></div></div>' for a, l, b, c in dong) + "</div>")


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
    for k, (chu, mau) in enumerate((("Bán thật", MAU["phu"]), ("Agent đoán", MAU["shelf"]), *([("● Ngày bị hụt hàng", MAU["can_sua"])] if hut else []), ("Chạm 0 = tiệm nghỉ", MAU["phu"]))):
        fig.add_annotation(xref="paper", yref="paper", x=0.99, y=0.98 - k * 0.09, text=f"<b>{chu}</b>", showarrow=False,
                           xanchor="right", font=dict(size=14, color=mau))
    khung_bieu_do(fig, f"Số bánh mỗi ngày: đoán lệch {so_vn(lech * 100, 1)}%", cao=340, ngat=110)
    fig.update_xaxes(tickformat="%d/%m", dtick=14 * 86400000, tick0=ngay[0])
    fig.update_yaxes(rangemode="tozero")
    ve_bieu_do(fig)


# ------------------------------------------------------------------ trang
def hien_thi():
    st.markdown("<style>.block-container{max-width:1000px !important;margin-left:auto;margin-right:auto}</style>", unsafe_allow_html=True)
    ms = an_toan("Số liệu mô phỏng", chung.mo_phong)
    if not ms or "loi" not in ms:
        return
    khoi_duoc_gi(ms)
    khoi_tin_duoc(ms, chung.nhat_ky_89_dem())
    ve(chan_trang("AI đoán số bán, đọc ảnh, hiểu tin nhắn. Tiền và số lượng đơn do Python tính."))
