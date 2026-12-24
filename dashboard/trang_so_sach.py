"""TRANG 3 · SỔ SÁCH. Chỗ chủ quán và nhân viên nhập tay, và in phiếu.

    Phiếu & báo cáo · Số bán · Kiểm kho · Công nợ · Cài đặt
Không tính gì ở đây: số lấy từ so_sach.py và agents/tu_van.py, PDF và Excel do phieu.py vẽ.
Ai được làm gì: chủ quán thấy hết; nhân viên nhập số bán, kiểm kho, in phiếu nhập xuất, không thấy công nợ và lợi nhuận.
"""
import base64
import io
import os
from datetime import timedelta

import pandas as pd
import streamlit as st
from PIL import Image

import cau_hinh
import chung
import so_sach
import trang_chu_quan
from chung import doc, esc, nhan, so_gon, so_vn, tien
from giao_dien import chan_trang, o_icon, ve
from mo_phong import ton_kho

try:
    import phieu
except ImportError:          # máy chưa cài reportlab: các trang khác vẫn phải chạy
    phieu = None

VIEC = {"phieu": "Phiếu & báo cáo", "ban": "Số bán", "kiem": "Kiểm kho", "no": "Công nợ", "cai": "Cài đặt"}
VIEC_NHAN_VIEN = ("phieu", "ban", "kiem")
LOAI = {"dat": "Phiếu đặt hàng", "nhap": "Phiếu nhập kho", "xuat": "Phiếu xuất kho", "tuan": "Báo cáo tuần", "excel": "Sổ Excel"}
_n = lambda d: f"{d:%d/%m/%Y}"


@st.cache_data(show_spinner=False)
def _logo() -> str:
    with Image.open(cau_hinh.THU_MUC_GOC / "anh" / "logo.png") as a:
        b = io.BytesIO()
        a.convert("RGBA").resize((160, 160), Image.LANCZOS).save(b, "PNG")
    return f'<img src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}" width="76" height="76" alt="logo {esc(cau_hinh.TEN_QUAN)}">'


def _dau(ten: str, phu: str):
    ve(f'<div class="ss-dau"><div class="muc-ten">{esc(ten)}</div><div class="noi-dung">{esc(phu)}</div></div>')


def _bao(loai: str, chu: str):
    """Lời nhắn còn hiện sau khi trang tải lại."""
    st.session_state["so_bao"] = (loai, chu)
    chung.doc.clear()
    st.rerun()


@st.cache_data(show_spinner=False, max_entries=8)
def _anh(pdf: bytes):
    """Trang đầu của PDF thành ảnh để xem trước. Máy chưa cài pypdfium2 thì bỏ qua, vẫn tải được PDF."""
    try:
        import pypdfium2
        return pypdfium2.PdfDocument(pdf)[0].render(scale=1.6).to_pil()
    except Exception:
        return None


# ------------------------------------------------------------------ phiếu
def _cho_tai(du_lieu: bytes, ten_tep: str, loai="application/pdf"):
    a, b = st.columns([1.35, 1], gap="large", vertical_alignment="top")
    with b:
        st.download_button("⬇ Tải Excel" if ten_tep.endswith("xlsx") else "⬇ Tải PDF để in hoặc gửi", du_lieu, ten_tep, loai, key="tai_phieu")
        ve('<div class="chu-thich">Khổ A4, có logo quán và chỗ ký tên. Địa chỉ, số điện thoại sửa ở mục Cài đặt.</div>' if ten_tep.endswith("pdf") else
           '<div class="chu-thich">Bốn sheet: nhập kho, xuất kho, nhập xuất tồn, công nợ. Gửi thẳng cho người làm sổ sách.</div>')
    anh = _anh(du_lieu) if ten_tep.endswith("pdf") else None
    if anh is not None:
        with a, st.container(key="xem_phieu"):
            st.image(anh, width="stretch")


def _phieu(hom_nay, vai):
    _dau("In phiếu và báo cáo", "Số lấy thẳng từ sổ của đội agent, không phải gõ lại.")
    if phieu is None:
        return ve('<div class="nhac">Máy này chưa có thư viện in phiếu. Mở Terminal trong thư mục shelfmate, chạy <b>pip install -r requirements.txt</b> rồi mở lại web.</div>')
    mau = trang_chu_quan.xem_thu()                                   # web công khai: chỉ có đơn mẫu
    don = trang_chu_quan._don_xem_thu(hom_nay) if mau else doc("DonDeXuat")
    don = don[don["trang_thai"].isin(["cho_duyet", "da_duyet", "da_gui"])] if len(don) else don
    cac = [k for k in LOAI if not (vai == "nv" and k in ("tuan", "excel")) and not (mau and k in ("nhap", "xuat", "excel"))]
    loai = st.segmented_control("Loại phiếu", cac, format_func=LOAI.get, default=cac[0], required=True, key="loai_phieu", label_visibility="collapsed")
    ten = so_sach.ncc()["ten"]
    a, b = st.columns(2)
    if loai == "dat":
        if don.empty:
            return ve('<div class="nhac">Chưa có đơn nào. Đội agent soạn đơn lúc 21h, xong là in được.</div>')
        ma = a.selectbox("Đơn", sorted(don["ma_don"].unique(), reverse=True),
                         format_func=lambda m: f"Đơn tối {pd.Timestamp(don.loc[don['ma_don'] == m, 'ngay_lap'].iloc[0]):%d/%m/%Y}")
        d = don[don["ma_don"] == ma]
        n = b.selectbox("Nhà cung cấp", sorted(d["ma_ncc"].unique()), format_func=lambda x: ten.get(x, x))
        return _cho_tai(phieu.dat_hang(d[d["ma_ncc"] == n]), f"Phieu_dat_hang_{ma}_{n}.pdf")
    if loai == "nhap":
        h = so_sach.nhap_hang(hom_nay)
        if h.empty:
            return ve('<div class="nhac">Chưa có hàng về. Duyệt đơn rồi sang ngày mai là có phiếu nhập.</div>')
        ngay = a.selectbox("Ngày nhập", sorted(h["ngay"].unique(), reverse=True), format_func=_n)
        n = b.selectbox("Nhà cung cấp", sorted(h.loc[h["ngay"] == ngay, "ma_ncc"].unique()), format_func=lambda x: ten.get(x, x))
        return _cho_tai(phieu.nhap_kho(ngay, n), f"Phieu_nhap_kho_{ngay:%Y%m%d}_{n}.pdf")
    if loai == "xuat":
        if hom_nay <= ton_kho.MOC:
            return ve('<div class="nhac">Chưa qua ngày bán nào. Sang ngày mai là có phiếu xuất nguyên liệu.</div>')
        cac_ngay = [hom_nay - timedelta(days=i) for i in range(min((hom_nay - ton_kho.MOC).days, 60))]
        ngay = a.selectbox("Ngày xuất", cac_ngay, format_func=_n)
        try:
            return _cho_tai(phieu.xuat_kho(ngay), f"Phieu_xuat_kho_{ngay:%Y%m%d}.pdf")
        except ValueError:
            return ve('<div class="nhac">Ngày này tiệm nghỉ, không xuất kho.</div>')
    if loai == "tuan":
        return _cho_tai(phieu.bao_cao_tuan(hom_nay, trang_chu_quan.loi_khuyen(hom_nay)), f"Bao_cao_tuan_{hom_nay:%Y%m%d}.pdf")
    if hom_nay <= ton_kho.MOC:
        return ve('<div class="nhac">Chưa qua ngày bán nào nên sổ còn trống.</div>')
    dau = ton_kho.MOC + timedelta(days=1)
    tu = a.date_input("Từ ngày", max(dau, hom_nay - timedelta(days=30)), min_value=dau, max_value=hom_nay, format="DD/MM/YYYY")
    den = b.date_input("Đến ngày", hom_nay, min_value=tu, max_value=hom_nay, format="DD/MM/YYYY")
    _cho_tai(phieu.excel(tu, den), f"So_kho_{tu:%Y%m%d}_{den:%Y%m%d}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ------------------------------------------------------------------ số bán
def _so_ban(hom_nay):
    _dau("Hôm nay bán được bao nhiêu?", "Dự báo và tồn kho đều học từ số này. Tải file từ máy tính tiền, hoặc gõ tay.")
    tep = st.file_uploader("File máy tính tiền (Excel hoặc CSV), cần 3 cột: ngày, tên món, số lượng", type=["xlsx", "csv"], key="tep_ban")
    if tep is not None:
        try:
            kq = so_sach.doc_file_ban(tep.name, tep.getvalue())
        except Exception as loi:
            st.error(f"Chưa đọc được file: {loi}")
            return
        hop = {n: s for n, s in kq["ngay"].items() if ton_kho.MOC < n <= hom_nay}
        if kq["la"]:
            st.warning("Không nhận ra món: " + ", ".join(kq["la"]) + ". Các món này sẽ bị bỏ qua.")
        if not hop:
            st.error(f"File không có ngày nào từ {_n(ton_kho.MOC + timedelta(days=1))} tới {_n(hom_nay)}.")
            return
        ve('<div class="the">' + chung.bang_html(["Ngày", "Tổng số bánh"], [[_n(n), so_vn(sum(s.values()))] for n, s in sorted(hop.items())]) + "</div>")
        if st.button(f"Ghi {len(hop)} ngày này vào sổ", key="ghi_file"):
            for n, s in sorted(hop.items()):
                so_sach.ghi_so_ban(n, s)
            _bao("on", f"Đã ghi số bán của {len(hop)} ngày.")
        return
    ngay = st.date_input("Ngày bán", hom_nay, min_value=ton_kho.MOC, max_value=hom_nay, format="DD/MM/YYYY", key="ngay_ban")
    b = so_sach.so_ban(ngay)
    with st.form("form_ban", border=False):
        cot = st.columns(2, gap="large")
        so = {r.ma_mon: cot[i % 2].number_input(r.ten_mon, 0, 100_000, int(r.so_luong), key=f"ban_{ngay}_{r.ma_mon}") for i, r in enumerate(b.itertuples())}
        ve('<div class="chu-thich">Ngày này đã có số trong sổ, sửa rồi bấm Lưu là ghi đè.</div>' if b.attrs["da_co"] else '<div class="chu-thich">Ngày này chưa có số.</div>')
        if st.form_submit_button("Lưu số bán"):
            so_sach.ghi_so_ban(ngay, so)
            _bao("on", f"Đã lưu {so_vn(sum(so.values()))} cái cho ngày {_n(ngay)}. Tồn kho và dự báo tính theo số mới.")


# ------------------------------------------------------------------ kiểm kho
def _kiem_kho(hom_nay):
    _dau("Đếm kho cuối ngày", "Điền số đếm được. Món nào lệch với sổ thì app sửa tồn và nhớ lý do.")
    kho = trang_chu_quan.kho_hom_nay(hom_nay).sort_values("ma_nl")
    with st.form("form_kiem", border=False):
        cot = st.columns(2, gap="large")
        dem = {r.ma_nl: cot[i % 2].number_input(f"{r.ten_nl} ({r.don_vi_mua})", 0.0, 1e6, round(float(r.ton), 2), step=1.0, format="%.2f", key=f"kiem_{hom_nay}_{r.ma_nl}_{r.ton:.2f}",
                                                help=f"Sổ đang ghi {so_gon(r.ton)} {r.don_vi_mua}") for i, r in enumerate(kho.itertuples())}
        a, b = st.columns(2, gap="large")
        ly_do = a.selectbox("Lý do nếu có lệch", so_sach.LY_DO_LECH)
        nguoi = b.text_input("Người đếm", max_chars=40)
        if st.form_submit_button("Lưu kết quả đếm"):
            so = kho.set_index("ma_nl")["ton"].astype(float)
            sua = {m: q for m, q in dem.items() if abs(q - round(so[m], 2)) >= 0.005}      # ô không đụng tới thì giữ số lẻ trong sổ
            lech = so_sach.ghi_kiem_kho(hom_nay, sua, ly_do, nguoi.strip())
            _bao("on", "Kho khớp với sổ, không phải sửa gì." if not lech else
                 "Đã sửa tồn: " + "; ".join(f"{t} từ {so_gon(c)} thành {so_gon(m)} {dv}" for t, c, m, dv in lech) + ".")
    cu = doc("KiemKho")
    if len(cu):
        ten = doc("NguyenLieu").set_index("ma_nl")["ten_nl"]
        with st.expander("Các lần kiểm kho trước"):
            ve(chung.bang_html(["Ngày", "Món", "Theo sổ", "Đếm được", "Lý do", "Người đếm"],
                               [[_n(pd.Timestamp(r.ngay)), esc(ten[r.ma_nl]), so_gon(r.so_sach), so_gon(r.so_dem), esc(r.ly_do), esc(r.nguoi or "")] for r in cu.iloc[::-1].head(30).itertuples()]))


# ------------------------------------------------------------------ công nợ
def _cong_no(hom_nay):
    _dau("Còn nợ ai bao nhiêu?", "Tính theo số hàng giao thật, không theo số đặt.")
    c = so_sach.cong_no(hom_nay)
    if c.empty:
        return ve('<div class="nhac">Chưa mua hàng của ai nên chưa có nợ.</div>')
    ve('<div class="ba-o">' + "".join(
        f'<div class="the">{o_icon("xe_giao", "hat_de", 28, 50)}<div class="hang-ten" style="font-size:18px">{esc(r.ten)}</div><div class="so-nho">{esc(tien(r.no))}</div>'
        f'<div class="chu-thich">{"Mua tiền mặt, trả ngay khi nhận" if r.tien_mat else f"Đã mua {esc(tien(r.mua))}, đã trả {esc(tien(r.tra))}"}</div></div>' for r in c.itertuples()) + "</div>")
    con = c[c["no"] >= 1]
    if len(con):
        ve('<div class="cach-nho"></div>')
        n = st.selectbox("Trả tiền cho", list(con.index), format_func=lambda m: con.at[m, "ten"], key="tra_ncc")
        with st.form("form_tra", border=False):
            a, b = st.columns(2, gap="large")
            q = a.number_input("Số tiền (đồng)", 0, int(con.at[n, "no"]), int(con.at[n, "no"]), step=100_000, key=f"tra_{n}_{int(con.at[n, 'no'])}")
            g = b.text_input("Ghi chú", max_chars=80, placeholder="chuyển khoản, tiền mặt...")
            if st.form_submit_button("Ghi đã trả"):
                if q <= 0:
                    st.error("Số tiền trả phải lớn hơn 0.")
                else:
                    so_sach.ghi_tra_tien(hom_nay, n, q, g.strip())
                    _bao("on", f"Đã ghi trả {con.at[n, 'ten']} {tien(q)}.")
    ve('<div class="chu-thich">App chỉ ghi sổ, không chuyển tiền thay chủ quán.</div>')


# ------------------------------------------------------------------ cài đặt
def _cai_dat():
    cd = so_sach.cai_dat()
    _dau("Chi phí cố định và thông tin quán", "Có số này thì app mới tính được lời thật và số bánh cần bán để hòa vốn.")
    if not cd["da_sua"]:
        ve('<div class="nhac">Ba số dưới đây là <b>mức giả định</b> cho một tiệm nhỏ ở TP.HCM. Thay bằng số thật của quán nha.</div>')
    with st.form("form_cai", border=False):
        a, b, c = st.columns(3)
        thue = a.number_input("Tiền thuê mỗi tháng (triệu)", 0.0, 10_000.0, cd["thue"] / 1e6, step=1.0, format="%.1f")
        luong = b.number_input("Lương cả quán mỗi tháng (triệu)", 0.0, 10_000.0, cd["luong"] / 1e6, step=1.0, format="%.1f")
        dien = c.number_input("Điện, nước, khác (triệu)", 0.0, 10_000.0, cd["dien_khac"] / 1e6, step=0.5, format="%.1f")
        a, b, c = st.columns(3)
        dc = a.text_input("Địa chỉ in trên phiếu", cd["dia_chi"], max_chars=80)
        dt = b.text_input("Điện thoại", cd["dien_thoai"], max_chars=20)
        nl = c.text_input("Người lập phiếu", cd["nguoi_lap"], max_chars=40)
        if st.form_submit_button("Lưu cài đặt"):
            thue, luong, dien = (round(x * 1e6) for x in (thue, luong, dien))
            so_sach.luu_cai_dat(thue=thue, luong=luong, dien_khac=dien, dia_chi=dc.strip(), dien_thoai=dt.strip(), nguoi_lap=nl.strip())
            _bao("on", f"Đã lưu. Chi phí cố định {tien(thue + luong + dien)} mỗi tháng.")


# ------------------------------------------------------------------ trang
def hien_thi():
    st.markdown("<style>.block-container{max-width:980px !important;margin-left:auto;margin-right:auto}</style>", unsafe_allow_html=True)
    hom_nay = cau_hinh.hom_nay()
    ve(f'<div class="ss-hero">{_logo()}<div><div class="loi" style="margin:0;text-align:left">Sổ sách của quán</div>'
       f'<div class="noi-dung">{esc(cau_hinh.TEN_QUAN)} · ngày {_n(hom_nay)}</div></div></div>')
    cong_khai = os.getenv("SHELFMATE_CHAT") != "1"
    if cong_khai:
        ve('<div class="nhac">Bản xem thử: in được phiếu từ đơn mẫu. Chủ quán đăng nhập thì có thêm nhập số bán, kiểm kho, công nợ.</div>')
        _phieu(hom_nay, "chu")
        return ve(chan_trang("Phiếu và sổ lấy từ cùng một nguồn số với đội agent."))
    import khung_chat
    if not khung_chat._dung_ma("so"):
        return
    vai = chung.vai()
    cac = [k for k in VIEC if vai == "chu" or k in VIEC_NHAN_VIEN]
    with st.container(key="thanh_so"):
        viec = st.segmented_control("Việc", cac, format_func=VIEC.get, default=cac[0], required=True, key="viec_so", label_visibility="collapsed")
    if "so_bao" in st.session_state:
        loai, chu = st.session_state.pop("so_bao")
        ve(f'<div class="nhac">{nhan(loai, "Đã lưu")} {esc(chu)}</div>')
    {"phieu": lambda: _phieu(hom_nay, vai), "ban": lambda: _so_ban(hom_nay), "kiem": lambda: _kiem_kho(hom_nay), "no": lambda: _cong_no(hom_nay), "cai": _cai_dat}[viec]()
    ve(chan_trang("Phiếu và sổ lấy từ cùng một nguồn số với đội agent."))
