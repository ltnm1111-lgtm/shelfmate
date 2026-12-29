"""TRANG MỞ ĐẦU · VÀO TIỆM. Tiệm bánh 3D diễn đúng việc của đội agent; bấm vào ai thì tới mục đó ở trang Chủ quán.

Tiệm có việc đang dở (đơn chờ duyệt, hàng chờ hóa đơn) thì cảnh dừng đúng ở bước đó. Không có thì diễn lại đêm gần nhất, chưa có đêm nào thì diễn một đêm chạy thử.
Chỉ ĐỌC dữ liệu. Số liệu do Python tính, không gọi AI.
"""
import streamlit as st

import canh_3d
import cau_hinh
import chung
import trang_chu_quan
from chung import KEY_DON_GIAN, KEY_SHELF, an_toan, doc_hoac_rong, esc, ngay_ngan, so_gon, so_vn, tien
from giao_dien import chan_trang, o_icon, ve

DEM_MAU = "2022-07-13"        # đêm trước lễ 14/7: khách tăng vọt, dễ thấy đội agent làm được gì


def _ten_ncc_gon() -> dict:
    ncc = doc_hoac_rong("NhaCungCap")
    if "ma_ncc" not in ncc.columns:
        return {}
    return ncc.set_index("ma_ncc")["ten_ncc"].str.replace(r"\s*\(.*\)", "", regex=True).to_dict()


def sang_chu_quan(neo: str, co_don_cho: bool) -> None:
    """Mở trang Chủ quán và cuộn tới đúng mục."""
    if chung.TRANG_CHU_QUAN is not None:
        st.session_state["nhay_toi"] = neo
        if neo == "toi-nay" and co_don_cho:                  # có đơn chờ thì mở sẵn khung chat: nút Duyệt nằm ở đó
            st.session_state["chat_dang_mo"] = True
        st.switch_page(chung.TRANG_CHU_QUAN)


def _chon_dem() -> tuple:
    """(dữ liệu một đêm, câu nói rõ đêm này ở đâu ra). Khách chưa nhập mã thì không thấy việc thật của tiệm."""
    nay = cau_hinh.hom_nay()
    if chung.vai():
        r = an_toan("Việc đang dở của tiệm", canh_3d.dem_nay, nay)
        if r:
            return r, "Việc đang dở của tiệm, lấy từ sổ sách"
        r = an_toan("Đêm thật của tiệm", canh_3d.dem_that, nay)
        if r:
            return r, f"Diễn lại đêm {ngay_ngan(r['ngay'])}, lấy từ sổ sách của tiệm"
    r = next(x for x in chung.nhat_ky_89_dem() if x["ngay"] == DEM_MAU)
    return r, f"Diễn lại đêm {ngay_ngan(DEM_MAU)}, một đêm trong đợt chạy thử"


def _nam_the(r) -> str:
    """Máy không vẽ được 3D: năm thẻ chữ thay thế, mỗi thẻ một agent."""
    don, ten = r["don"], _ten_ncc_gon()
    luu_y = [d["ten_nl"] for d in don if d["muc"] != "on"]
    cuoi = ("Chờ hóa đơn", "hàng đã tới tiệm") if r.get("dung") == "kho" else (f"{len(r['nhan'])} món", "đã nhận và cộng kho") if r["nhan"] else ("Chờ hàng", "chưa có hàng mới")
    the = [("xu_huong", "Dự báo", so_vn(r["du_bao"]) + " cái", "đoán sẽ bán ngày mai"),
           ("gio", "Mua hàng", f"{len(don)} món" if don else "Không đặt", tien(sum(d["thanh_tien"] for d in don)) if don else "kho còn đủ"),
           ("khien", "Kiểm soát", f"{len(luu_y)} lưu ý" if luu_y else "Ổn", ", ".join(luu_y) or "không có gì bất thường"),
           ("thu", "Liên lạc", "Chờ duyệt" if r.get("dung") in ("soat", "chu") else f"{len(r['tin'])} nhà cung cấp" if don else "Không nhắn", ", ".join(ten.get(m, m) for m in r["tin"]) or "không có đơn"),
           ("ke_kho", "Thủ kho", *cuoi)]
    return '<div class="nam-o">' + "".join(f'<div class="bo">{o_icon(i, "bot", 26, 46)}<div class="tieu-the">{esc(vai)}</div><div class="bo-so">{esc(so)}</div><div class="chu-thich">{esc(chu)}</div></div>'
                                           for i, vai, so, chu in the) + "</div>"


def _duoc_gi(ms) -> None:
    sf, dg = ms["cs"][KEY_SHELF], ms["cs"][KEY_DON_GIAN]
    luot = lambda c: f'{sum(c["luot_nl"].values()):.0f}'
    ba = [("croissant", "Bớt cảnh hết bánh giữa ngày", luot(dg), luot(sf), "lượt nguyên liệu bị thiếu"),
          ("bao_bot", "Bớt tiền nằm trong kho", so_gon(dg["ton_cuoi"] / 1e6, 1), so_gon(sf["ton_cuoi"] / 1e6, 1) + " triệu", "hàng tồn cuối kỳ")]
    ve('<div class="ba-o">' + "".join(f'<div class="the">{o_icon(i, "hat_de", 30, 54)}<div class="hang-ten td-ten">{esc(t)}</div><div class="td-so"><s>{esc(a)}</s><span>{esc(b)}</span></div>'
                                      f'<div class="chu-thich">{esc(c)}</div></div>' for i, t, a, b, c in ba)
       + f'<div class="the">{o_icon("chef", "hong", 30, 54)}<div class="hang-ten td-ten">Quyền quyết vẫn là của chủ quán</div><div class="noi-dung">Chưa bấm Duyệt thì không có tin nào gửi cho nhà cung cấp. Đơn vô lý thì bị chặn trước khi tới tay.</div></div></div>')
    ve(f'<div class="chu-thich can-giua">Số gạch ngang là cách đặt “bằng tuần trước, thêm 10%”. Chạy thử {ms["so_ngay"]} ngày trên số bán thật của một tiệm bánh ở Pháp, giá nguyên liệu là giả định.</div>')


def hien_thi():
    st.markdown("<style>.block-container{max-width:1112px !important;margin-left:auto;margin-right:auto}</style>", unsafe_allow_html=True)
    ve('<div class="loi td-loi">Đơn nguyên liệu ngày mai, soạn sẵn mỗi tối</div>'
       '<div class="loi-phu td-phu">Ban ngày nhận hàng và sửa kho, 21h mới soạn đơn mới. Chủ quán chỉ việc duyệt.</div>')
    r, nguon = _chon_dem()
    cho = r.get("dung") in ("chu", "soat")
    bam = canh_3d.ve_tiem(r, _ten_ncc_gon())
    if bam is None:
        ve(_nam_the(r))
        with st.container(key="sang_trang", horizontal=True, horizontal_alignment="center"):
            if st.button("Vào trang Chủ quán ›", key="vao_chu_quan", type="primary"):
                sang_chu_quan("toi-nay", cho)
    elif bam:
        sang_chu_quan(bam, cho)
    ve(trang_chu_quan.dai_ca(r.get("ca") == "ngay") if chung.vai() and cau_hinh.DANG_DEMO else trang_chu_quan.dai_ca(None))
    ve(f'<div class="chu-thich can-giua">{esc(nguon)}. Bấm vào từng người để mở việc của họ, kéo để xoay tiệm.</div>')
    ms = an_toan("Số liệu chạy thử", chung.mo_phong)
    if ms and "loi" in ms:
        _duoc_gi(ms)
        with st.container(key="nut_phu", horizontal=True, horizontal_alignment="center"):
            if chung.TRANG_KET_QUA is not None and st.button("Xem cách tính và chỗ nào là giả định ›", key="sang_ket_qua"):
                st.switch_page(chung.TRANG_KET_QUA)
    ve(chan_trang("AI đoán số bán, đọc ảnh, hiểu tin nhắn. Tiền và số lượng đơn do Python tính."))
