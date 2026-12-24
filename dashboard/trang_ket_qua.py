"""TRANG 2 · KẾT QUẢ & ĐỘI AGENT. Kể như một buổi thuyết trình: 5 màn, mỗi màn MỘT ý, bấm "Tiếp" để qua màn sau.

    1 Bài toán → 2 Một ngày → 3 Chạy thử → 4 Kết quả → 5 Có tin được?

Mỗi màn: một câu kết luận to · một hình chứng minh · chi tiết để trong mục gập. Một con số chỉ xuất hiện ở một màn.
Chỉ ĐỌC dữ liệu. Mọi con số lấy từ các file do mo_phong/xuat_dashboard.py và mo_phong/kiem_lai.py ghi ra, không gõ tay.
"""
import json
import re
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import canh_3d
import cau_hinh
import chung
from agents import kiem_soat
from chung import (KEY_DON_GIAN, KEY_SHELF, MAU, TEN_DON_GIAN_NGAN, TEN_SHELF, VAI_TRO, an_toan, cau_ngan,
                   doc_hoac_rong, esc, khung_bieu_do, ngay_day_du, ngay_ngan, nhan, so_gon, so_vn, tien, ve_bieu_do)
from giao_dien import CHU_O_NGAY, TEN_THU, chan_trang, ic, o_icon, o_ngay, ve

BUOC_GIAY = 1.1      # mỗi bước khi bấm "Xem từng bước"
NB = "\u00a0"        # dấu cách không ngắt dòng: giữ nguyên tên nguyên liệu trong tiêu đề biểu đồ
MAN = {1: "Bài toán", 2: "Một ngày", 3: "Chạy thử", 4: "Kết quả", 5: "Có tin được?"}
DEM_MAU = "2022-07-13"        # đêm trước lễ 14/7: khách tăng vọt, dễ thấy đội agent làm được gì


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


# ------------------------------------------------------------------ màn 1: bài toán
def man_1(ms):
    dg = ms["cs"][KEY_DON_GIAN]
    loi("Tối nào chủ quán bánh cũng phải đoán: mai cần mua bao nhiêu?", "Đoán sai kiểu nào cũng mất tiền.")
    ve(f'<div class="hai-ve"><div class="ve-the ve-xau">{ic("banh_mi", 64)}<div><div class="ve-ten">Đoán thiếu: hết bánh, khách đi chỗ khác</div>'
       f'<div class="so">{esc(tien(dg["mat"]))}</div><div class="noi-dung">doanh thu mất vì hết nguyên liệu</div></div></div>'
       f'<div class="ve-the ve-xau">{ic("bao_bot", 64)}<div><div class="ve-ten">Đoán dư: hàng chất kho, tiền nằm im</div>'
       f'<div class="so">{esc(tien(dg["ton_cuoi"]))}</div><div class="noi-dung">nguyên liệu còn nằm kho cuối kỳ</div></div></div></div>'
       f'<div class="chu-thich can-giua">Một quán đặt theo thói quen “bằng tuần trước, thêm 10%”, chạy thử {len(ms["tuan"])} tuần ({ngay_ngan(ms["d1"])} đến {ngay_day_du(ms["d2"])}).</div>')
    ba = [("tich", f"{TEN_SHELF} là gì", "Đội 5 trợ lý lo trọn việc đặt nguyên liệu, từ đoán số bán tới nhắn nhà cung cấp."),
          ("chef", "Dành cho ai", "Quán bánh, quán cà phê nhỏ, chủ quán tự đi đặt hàng mỗi tối."),
          ("thu", "Khác gì phần mềm kho", "Phần mềm kho báo “sắp hết”. ShelfMate soạn luôn đơn, chủ quán chỉ việc duyệt.")]
    ve('<div class="ba-o">' + "".join(f'<div class="the">{o_icon(i, "hat_de", 30, 54)}<div class="hang-ten" style="font-size:18px">{esc(t)}</div>'
                                      f'<div class="noi-dung">{esc(c)}</div></div>' for i, t, c in ba) + "</div>")


# ------------------------------------------------------------------ màn 2: một ngày
def man_2(cac):
    r = next(x for x in cac if x["ngay"] == DEM_MAU)
    toi, mai = pd.Timestamp(r["ngay"]), pd.Timestamp(r["ngay"]) + pd.Timedelta(days=1)
    luu_y = sum(d["muc"] != "on" for d in r["don"])
    ten = _ten_ncc_gon()
    loi("Mỗi ngày chủ quán chỉ làm hai việc: duyệt đơn và chụp hóa đơn", f"Còn lại đội agent lo. Ví dụ đêm {ngay_ngan(toi)}, trước một ngày lễ.")
    hm = '<span class="nhan nhan-on">AI học máy</span>'
    py, ai, chu = '<span class="nhan nhan-trung">Python tính</span>', '<span class="nhan nhan-on">AI đọc hiểu</span>', '<span class="nhan nhan-chu">Chủ quán</span>'
    buoc = [
        ("21h", "xu_huong", "Dự báo", f"Đoán ngày mai bán {so_vn(r['du_bao'])} cái, học từ lịch sử bán.", hm),
        ("", "gio", "Mua hàng", f"Soạn đơn {len(r['don'])} món, {tien(sum(d['thanh_tien'] for d in r['don']))}. Đặt theo nhịp quán thật: hàng khô mỗi tuần, bơ trứng vài ngày, đồ tươi sát ngày.", py),
        ("", "khien", "Kiểm soát", f"Soát 4 luật: số lượng, ngân sách, hạn dùng, giá. Có {luu_y} món nhắc để ý." if luu_y else "Soát 4 luật: số lượng, ngân sách, hạn dùng, giá. Ổn.", py),
        ("Sau 21h", "chef", "Bấm Duyệt", "Xem đơn trên điện thoại, sửa nếu muốn. Chưa duyệt thì không gửi cho ai.", chu),
        ("", "thu", "Liên lạc NCC", f"Nhắn {', '.join(ten.get(m, m) for m in r['tin'])}. Họ trả lời “bơ hết rồi chị ơi” thì hiểu và tìm chỗ khác.", ai),
        ("Sáng sau", "xe_giao", "Chụp hóa đơn", "Hàng tới thì chụp một tấm gửi vào khung chat.", chu),
        ("", "ke_kho", "Thủ kho", "Đọc hóa đơn, cộng kho, báo ngay nếu giao thiếu hoặc tăng giá.", ai),
    ]
    ve('<div class="the dong-ho">' + "".join(
        f'<div class="dh{" dh-chu" if c is chu else ""}"><div class="dh-gio">{esc(g)}</div><div class="dh-cham">{o_icon(i, "hong" if c is chu else "bot", 26, 46)}</div>'
        f'<div class="dh-than"><div class="hang-ten">{esc(t)}</div><div class="noi-dung">{esc(n)}</div></div><div class="dh-nhan">{c}</div></div>'
        for g, i, t, n, c in buoc) + "</div>")
    ve('<div class="nhac"><b>Vì sao gọi là 5 agent?</b> Mỗi vai có việc riêng, luật riêng, và có thể bác vai trước: Kiểm soát chặn được đơn của Mua hàng. '
       'AI làm phần cần đoán và cần hiểu. Tiền và số lượng thì Python tính, để không bao giờ bịa số.</div>')


# ------------------------------------------------------------------ màn 3: chạy thử
def _lich_89(cac, chon) -> str:
    """Lịch 89 đêm kiểu ô vuông: cột = tuần, hàng = thứ. Nhìn một cái là thấy bao nhiêu đêm ổn."""
    dau = pd.Timestamp(cac[0]["ngay"])
    goc = dau - pd.Timedelta(days=dau.weekday())
    o = ""
    for r in cac:
        n = pd.Timestamp(r["ngay"])
        cot, hang = (n - goc).days // 7 + 2, n.weekday() + 2
        loai = "hut" if r["thieu"] else "nghi" if not r["ban_that"] else "on"
        chu = f"Đêm {ngay_ngan(n)}: " + {"on": "hôm sau không hụt món nào", "nghi": "hôm sau tiệm nghỉ",
                                         "hut": "hôm sau hụt " + ", ".join(x["ten"] for x in r["thieu"])}[loai]
        o += f'<div class="lo lo-{loai}{" lo-chon" if r["ngay"] == chon else ""}" style="grid-column:{cot};grid-row:{hang}" title="{esc(chu)}"></div>'
    thu = "".join(f'<div class="lo-chu" style="grid-column:1;grid-row:{i + 2}">{t}</div>' for i, t in enumerate(TEN_THU))
    thang, truoc = "", None
    for r in cac:
        n = pd.Timestamp(r["ngay"])
        if n.month != truoc and (n.day <= 7 or truoc is None):
            thang += f'<div class="lo-chu" style="grid-column:{(n - goc).days // 7 + 2 + (1 if truoc and n.weekday() else 0)} / span 3;grid-row:1">Tháng {n.month}</div>'
            truoc = n.month
    return f'<div class="lich-89">{thang}{thu}{o}</div>'


def _chon_dem(ngay):
    st.session_state["dem_xem"] = ngay


def _dem_hut_ke_tiep(cac):
    hut = [r["ngay"] for r in cac if r["thieu"]]
    sau = [n for n in hut if n > st.session_state.get("dem_xem", "")]
    _chon_dem((sau or hut or [cac[0]["ngay"]])[0])


def _the_buoc(r) -> list:
    """5 thẻ ứng với 5 agent của một đêm: (icon, vai, số to, câu nhỏ, tông màu)."""
    don, ten = r["don"], _ten_ncc_gon()
    luu_y = [d["ten_nl"] for d in don if d["muc"] != "on"]
    kq = "hụt " + ", ".join(f"{d['ten']} {so_gon(d['sl'])} {d['dv']}" for d in r["thieu"]) if r["thieu"] else "không hụt món nào"
    ban = (so_vn(r["ban_that"]) + " cái", f"bán thật hôm sau, {kq}") if r["ban_that"] else ("Tiệm nghỉ", "hôm sau không bán")
    return [("xu_huong", "Dự báo", so_vn(r["du_bao"]) + " cái", "đoán sẽ bán ngày mai", ""),
            ("gio", "Mua hàng", f"{len(don)} món" if don else "Không đặt", tien(sum(d["thanh_tien"] for d in don)) if don else "kho còn đủ", ""),
            ("khien", "Kiểm soát", f"{len(luu_y)} lưu ý" if luu_y else "Ổn", ", ".join(luu_y) or "không có gì bất thường", ""),
            ("thu", "Liên lạc NCC", f"{len(r['tin'])} tin nhắn" if don else "Không nhắn", ", ".join(ten.get(m, m) for m in r["tin"]) or "không có đơn", ""),
            ("ke_kho", "Thủ kho", *ban, "hut" if r["thieu"] else "on")]


def _html_buoc(the: list, toi: int) -> str:
    return '<div class="nam-o">' + "".join(
        f'<div class="bo{" bo-" + tone if tone else ""}{" bo-mo" if i > toi else ""}">{o_icon(ic_, "bot", 26, 46)}<div class="tieu-the">{esc(vai)}</div>'
        f'<div class="bo-so">{esc(so)}</div><div class="chu-thich">{esc(chu)}</div></div>' for i, (ic_, vai, so, chu, tone) in enumerate(the)) + "</div>"


def _bang_don(r):
    """Đơn của đêm đó kèm ô ngày đủ dùng; lý do và tin nhắn thật nằm trong mục gập."""
    ten = _ten_ncc_gon()
    toi = pd.Timestamp(r["ngay"])

    def doi(cau):
        for ma, t in ten.items():
            cau = cau.replace(ma, t)
        return re.sub(r"(\d)\.(\d{1,2})(?!\d)", r"\1,\2", cau)
    dong = "".join(f'<div class="dong-don"><div class="noi-dung">{esc(d["ten_nl"])}</div><div class="sl">{so_gon(d["so_luong"])} {esc(d["don_vi"])}</div>'
                   f'{o_ngay([(toi + pd.Timedelta(days=k + 1), t) for k, t in enumerate(d["o"])])}</div>' for d in r["don"])
    ly = "".join(f'<tr><td>{esc(d["ten_nl"])}</td><td>{esc(doi(d["ly_do"]))}</td></tr>' for d in r["don"])
    tin = "".join(f'<div class="noi-dung" style="margin-top:12px"><b>{esc(ten.get(m, m))}</b><br>{esc(t).replace(chr(10), "<br>")}</div>' for m, t in r["tin"].items())
    ve(f'<div class="the"><div class="tieu-the">Đơn đêm {ngay_ngan(toi)}: đủ dùng tới hôm nào</div>{dong}{CHU_O_NGAY}'
       f'<details class="gap"><summary>Vì sao đặt chừng đó</summary><table class="bang"><tbody>{ly}</tbody></table></details>'
       f'<details class="gap"><summary>Tin nhắn đã soạn cho nhà cung cấp</summary>{tin}</details></div>')


def man_3(cac):
    on = sum(not r["thieu"] for r in cac)
    loi(f"Cho đội chạy thử {len(cac)} đêm: {'không đêm nào hụt món gì' if on == len(cac) else f'{on} đêm không hụt món nào'}",
        "Mỗi đêm agent chỉ được nhìn số bán tới tối đó, rồi mới mở số bán thật hôm sau ra chấm.")
    theo_ngay = {r["ngay"]: r for r in cac}
    if st.session_state.get("dem_xem") not in theo_ngay:
        st.session_state["dem_xem"] = DEM_MAU
    trai, phai = st.columns([1.15, 1], gap="large", vertical_alignment="center")
    with phai:
        chon = st.select_slider("Kéo để chọn một đêm", list(theo_ngay), key="dem_xem", format_func=ngay_ngan)
        with st.container(key="nut_phu", horizontal=True):
            st.button("Đêm trước lễ 14/7", on_click=_chon_dem, args=(DEM_MAU,))
            if on < len(cac):
                st.button("Đêm bị hụt kế tiếp", on_click=_dem_hut_ke_tiep, args=(cac,))
    with trai:
        ve(_lich_89(cac, chon) + '<div class="chu-thich lo-chu-thich"><span class="lo lo-on"></span> không hụt <span class="lo lo-hut"></span> có món bị hụt '
           '<span class="lo lo-nghi"></span> tiệm nghỉ</div>')
    r = theo_ngay[chon]
    the = _the_buoc(r)
    n = pd.Timestamp(chon)
    with st.container(key="dau_dem", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        ve(f'<div class="muc-ten">Đêm {TEN_THU[n.weekday()]} {ngay_ngan(n)}, đội agent đã làm gì</div>')
        cho_nut = st.empty()
    chay = False
    if not canh_3d.ve_tiem(r, _ten_ncc_gon()):              # máy không vẽ được 3D: năm thẻ chữ hiện dần thay thế
        chay = cho_nut.button("▶ Xem từng bước", key="chay_doi")
    khung = st.empty()
    ve_ra = lambda i: khung.markdown(_html_buoc(the, i), unsafe_allow_html=True)
    if chay:
        for i in range(len(the)):
            ve_ra(i)
            time.sleep(BUOC_GIAY)
    ve_ra(len(the))
    if r["don"]:
        _bang_don(r)
    ve('<div class="chu-thich can-giua">Giả định: chủ quán duyệt mọi đơn, nhà cung cấp giao đủ và đúng hẹn.</div>')
    vua_chay = chung.ngay_co_nhat_ky()
    if vua_chay:
        with st.expander("Nhật ký đêm vừa chạy trên máy này"):
            k = st.selectbox("Chọn đêm", vua_chay, format_func=lambda x: f"Đêm {ngay_day_du(x)}")
            sk = chung.su_kien_dem(k)
            st.markdown(html_nhat_ky(sk, len(sk), ngay_ngan(k)), unsafe_allow_html=True)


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


# ------------------------------------------------------------------ màn 4: kết quả
def _so_sanh(ten: str, a: float, b: float, chu, phu: str = "") -> str:
    """Hai thanh ngang: ShelfMate và đặt đơn giản. Số ghi ngay trên thanh, không cần chú giải."""
    lon = max(a, b) or 1
    thanh = lambda v, lop, ai: (f'<div class="ss-hang"><div class="ss-ai">{esc(ai)}</div><div class="ss-ray"><div class="ss-thanh {lop}" style="width:{max(v / lon * 100, 1.5):.1f}%"></div></div>'
                                f'<div class="ss-so {lop}-chu">{esc(chu(v))}</div></div>')
    return (f'<div class="ss"><div class="ss-ten"><div class="hang-ten" style="font-size:18px">{esc(ten)}</div><div class="chu-thich">{esc(phu)}</div></div>'
            f'<div>{thanh(a, "ss-sf", TEN_SHELF)}{thanh(b, "ss-dg", TEN_DON_GIAN_NGAN)}</div></div>')


def man_4(ms):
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
                             textangle=0, constraintext="none", textfont=dict(size=13, color=chu), cliponaxis=False, hovertemplate="Tuần %{x}: %{y:.1f} triệu<extra>" + ten + "</extra>"))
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


# ------------------------------------------------------------------ màn 5: có tin được?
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


def man_5(ms, cac):
    cx, kl, s = _json("do_chinh_xac.json"), _json("kiem_lai.json"), soat_nhieu_dem()
    loi("Đoán sát hơn, có người duyệt, và nói rõ chỗ nào là giả định")
    ve('<div class="cach"></div>')
    _the_bieu_do("bd_dem", lambda: an_toan("Dự báo và bán thật", bd_du_bao_89, cac))
    muc, ly = an_toan("Thử đơn sai", _thu_don_sai) or ("", "")
    ba = [("xu_huong", f'Đoán lệch {so_vn(cx["agent"], 1)}%', f'Tính từng món, từng ngày. Lấy đại số bán cùng ngày tuần trước thì lệch {so_vn(cx["tuan_truoc"], 1)}%.'),
          ("chef", "Người quyết định cuối cùng là chủ quán", "Mọi đơn đều phải được chủ quán duyệt. Tiền và số lượng do Python tính; số AI đọc từ ảnh hóa đơn phải được chủ quán bấm Đúng."),
          ("khien", "Đơn sai bị chặn" if muc == "chan" else "Đơn sai bị nhắc", f'Thử đặt 900 kg bột: {ly[:1].lower() + ly[1:]}. Trong {len(cac)} đêm chạy thử, Kiểm soát nhắc {s["canh_bao"]} trên {so_vn(s["dong"])} dòng đơn.')]
    ve('<div class="ba-o">' + "".join(f'<div class="the">{o_icon(i, "hat_de", 30, 54)}<div class="hang-ten" style="font-size:18px">{esc(t)}</div>'
                                      f'<div class="noi-dung">{esc(c)}</div></div>' for i, t, c in ba) + "</div>")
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
    ve('<div class="the"><div class="tieu-the">Cái gì thật, cái gì giả định</div>' + "".join(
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
                           xanchor="right", font=dict(size=13, color=mau))
    khung_bieu_do(fig, f"Số bánh mỗi ngày: đoán lệch {so_vn(lech * 100, 1)}%", cao=340, ngat=110)
    fig.update_xaxes(tickformat="%d/%m", dtick=14 * 86400000, tick0=ngay[0])
    fig.update_yaxes(rangemode="tozero")
    ve_bieu_do(fig)


# ------------------------------------------------------------------ trang
def _sang(man):
    st.session_state["man"] = man


def hien_thi():
    st.markdown("<style>.block-container{max-width:1120px !important;margin-left:auto;margin-right:auto}.st-key-chat_mo{display:none !important}</style>", unsafe_allow_html=True)
    ms = an_toan("Số liệu mô phỏng", chung.mo_phong)
    if not ms or "loi" not in ms:
        return
    cac = chung.nhat_ky_89_dem()
    if "man" not in st.session_state:                       # mở thẳng một màn bằng link ...?man=4
        m = st.query_params.get("man", "1")
        st.session_state["man"] = int(m) if m in {str(k) for k in MAN} else 1
    with st.container(key="thanh_man"):
        man = st.segmented_control("Màn", list(MAN), key="man", required=True, label_visibility="collapsed",
                                   format_func=lambda k: f"{k} · {MAN[k]}")
    {1: lambda: man_1(ms), 2: lambda: man_2(cac), 3: lambda: man_3(cac), 4: lambda: man_4(ms), 5: lambda: man_5(ms, cac)}[man]()
    with st.container(key="chuyen_man", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        if man > 1:
            st.button(f"‹ {MAN[man - 1]}", key="man_truoc", on_click=_sang, args=(man - 1,))
        else:
            ve('<div class="chu-thich">Chưa tới 3 phút là xem hết 5 màn.</div>')
        if man < len(MAN):
            st.button(f"Tiếp: {MAN[man + 1]} ›", key="man_sau", on_click=_sang, args=(man + 1,))
        # khóa phải khác "man_sau": trùng thì bấm "Tiếp" ở màn 4 sẽ nhảy luôn qua trang chủ quán
        elif chung.TRANG_CHU_QUAN is not None and st.button("Xem trang của chủ quán ›", key="sang_chu_quan"):
            st.switch_page(chung.TRANG_CHU_QUAN)
    ve(chan_trang("AI đoán số bán, đọc ảnh, hiểu tin nhắn. Tiền và số lượng đơn do Python tính."))
