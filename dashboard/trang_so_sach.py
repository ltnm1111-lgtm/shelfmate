"""TRANG 3 · SỔ SÁCH. Chỗ chủ quán và nhân viên nhập tay, và in phiếu.

    Đơn hàng · Phiếu & báo cáo · Số bán · Kiểm kho · Công nợ · Dòng tiền · Cài đặt
Không tính gì ở đây: số lấy từ so_sach.py và agents/tu_van.py, PDF và Excel do phieu.py vẽ.
Ai được làm gì: chủ quán thấy hết; nhân viên nhập số bán, kiểm kho, in phiếu nhập xuất, không thấy công nợ, dòng tiền và lợi nhuận.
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
import don_vi
import so_sach
import trang_chu_quan
from chung import doc, esc, luong, nhan, so_gon, so_vn, tien
from giao_dien import chan_trang, o_icon, ve
from mo_phong import ton_kho

try:
    import phieu
except ImportError:          # máy chưa cài reportlab: các trang khác vẫn phải chạy
    phieu = None

VIEC = {"don": "Đơn hàng", "phieu": "Phiếu & báo cáo", "ban": "Số bán", "kiem": "Kiểm kho", "no": "Công nợ", "tien": "Dòng tiền", "cai": "Cài đặt"}
VIEC_NHAN_VIEN = ("don", "phieu", "ban", "kiem")
LOAI = {"dat": "Phiếu đặt hàng", "nhap": "Phiếu nhập kho", "xuat": "Phiếu xuất kho", "tuan": "Báo cáo tuần", "tai_chinh": "Báo cáo tài chính", "excel": "Sổ Excel"}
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


# ------------------------------------------------------------------ đơn hàng
def _sang_tra_tien(ma_ncc):
    st.session_state["viec_so"], st.session_state["tra_ncc"] = "no", ma_ncc


def _don_hang(hom_nay, vai):
    """Hồ sơ từng đơn: đang tới bước nào, đặt và nhận bao nhiêu, phiếu của chính đơn đó."""
    cac = so_sach.hanh_trinh(hom_nay)
    _dau("Đơn hàng từ lúc đặt tới lúc trả tiền", "Chọn một đơn để xem đã nhận đúng chưa, lấy phiếu và ghi trả tiền.")
    if not cac:
        return ve('<div class="nhac">Chưa có đơn nào. Đội agent soạn đơn lúc 21h, xong là đơn hiện ở đây.</div>')
    theo = {(h["ma_don"], h["ma_ncc"]): h for h in cac}
    if st.session_state.get("don_so") not in theo:
        st.session_state["don_so"] = next(iter(theo))
    dang = lambda h: next((chu for tt, chu in h["buoc"][:3 if vai == "nv" else 4] if tt in ("loi", "dang")), h["buoc"][2][1])
    h = theo[st.selectbox("Đơn", list(theo), key="don_so", format_func=lambda k: f"{'Giao bù' if theo[k]['giao_bu'] else 'Tối'} {theo[k]['ngay_lap']:%d/%m} · {theo[k]['ten']} · {dang(theo[k])}")]
    chung_buoi = next((c for c in so_sach.gom_chuyen(cac) if h in c["cac"] and len(c["cac"]) > 1), None)
    if chung_buoi:
        with st.container(key="hd_so_tong"):
            ve(trang_chu_quan.bang_chuyen(chung_buoi))
    with st.container(key="hd_so"):
        dong = [[esc(d["ten_nl"]), esc(luong(d["so_luong"], d["don_vi"], d["ten_nl"])) if d["so_luong"] else "–",
                 "–" if d["nhan"] is None or not d["co_hd"] else esc(luong(d["nhan"], d["don_vi"], d["ten_nl"])),
                 f'<span class="hm-loi">{esc(c[0].upper() + c[1:])}</span>' if (c := trang_chu_quan.cau_lech(d, h["co_hd"])) else "Đúng" if h["co_hd"] else ""] for d in h["dong"]]
        ghi = ("Tiền tính theo số thật nhận." if h["co_hd"] else "Chưa có hóa đơn nên kho đang tạm tính theo số đặt." if h["da_ve"] else "")
        ghi += f" Đã nhắn nhà cung cấp. {esc(h['chot'] or 'Phần thiếu tính vào lần đặt sau')}." if h["da_bao"] else ""
        ve(trang_chu_quan.dau_don(h) + chung.bang_html(["Món", "Đặt", "Nhận", "So với đơn"], dong) + (f'<div class="chu-thich" style="margin-top:10px">{ghi.strip()}</div>' if ghi else ""))
        trang_chu_quan.nut_chot(h, "chot_so")
        if vai == "chu" and h["con_no"] >= 1:
            st.button(f"Ghi trả tiền, còn nợ {tien(h['con_no'])}", key="tra_don", on_click=_sang_tra_tien, args=(h["ma_ncc"],))
        ma = f"{h['ma_don']}_{h['ma_ncc']}"
        if phieu is not None:
            a, b = st.columns(2)
            don = doc("DonDeXuat")
            don = don[(don["ma_don"] == h["ma_don"]) & (don["ma_ncc"] == h["ma_ncc"]) & (don["trang_thai"] != "da_bo")]
            a.download_button("Phiếu đặt hàng", phieu.dat_hang(don), f"Phieu_dat_hang_{ma}.pdf", "application/pdf", key="tai_dat")
            if h["da_ve"]:
                b.download_button("Phiếu nhập kho", phieu.nhap_kho(h["ngay_giao"], h["ma_ncc"]), f"Phieu_nhap_kho_{ma}.pdf", "application/pdf", key="tai_nhap")
            ve('<div class="chu-thich">Phiếu in từ app là giấy nội bộ của quán, không thay hóa đơn của nhà cung cấp.</div>')


# ------------------------------------------------------------------ phiếu
def _cho_tai(du_lieu: bytes, ten_tep: str, loai="application/pdf"):
    a, b = st.columns([1.35, 1], gap="large", vertical_alignment="top")
    with b:
        st.download_button("Tải Excel" if ten_tep.endswith("xlsx") else "Tải PDF để in hoặc gửi", du_lieu, ten_tep, loai, key="tai_phieu")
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
    cac = [k for k in LOAI if not (vai == "nv" and k in ("tuan", "tai_chinh", "excel")) and not (mau and k in ("nhap", "xuat", "tai_chinh", "excel"))]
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
        hom_nay = ton_kho.ngay_chot(hom_nay)                      # ca ngày chưa biết dùng bao nhiêu nên chưa có phiếu xuất
        if hom_nay <= ton_kho.MOC:
            return ve('<div class="nhac">Chưa qua ngày bán nào. Sang ngày mai là có phiếu xuất nguyên liệu.</div>')
        cac_ngay = [hom_nay - timedelta(days=i) for i in range(min((hom_nay - ton_kho.MOC).days, 60))]
        ngay = a.selectbox("Ngày xuất", cac_ngay, format_func=_n)
        try:
            return _cho_tai(phieu.xuat_kho(ngay), f"Phieu_xuat_kho_{ngay:%Y%m%d}.pdf")
        except ValueError:
            return ve('<div class="nhac">Ngày này tiệm nghỉ, không xuất kho.</div>')
    if loai == "tuan":
        return _cho_tai(phieu.bao_cao_tuan(ton_kho.ngay_chot(hom_nay), trang_chu_quan.loi_khuyen(ton_kho.ngay_chot(hom_nay))), f"Bao_cao_tuan_{hom_nay:%Y%m%d}.pdf")
    if loai == "tai_chinh":
        hom_nay = ton_kho.ngay_chot(hom_nay)                      # ca ngày chưa biết bán bao nhiêu nên báo cáo dừng ở hôm qua
    if hom_nay <= ton_kho.MOC:
        return ve('<div class="nhac">Chưa qua ngày bán nào nên sổ còn trống.</div>')
    dau = ton_kho.MOC + timedelta(days=1)
    tu = a.date_input("Từ ngày", max(dau, hom_nay - timedelta(days=30)), min_value=dau, max_value=hom_nay, format="DD/MM/YYYY")
    den = b.date_input("Đến ngày", hom_nay, min_value=tu, max_value=hom_nay, format="DD/MM/YYYY")
    if loai == "tai_chinh":
        import trang_dong_tien
        return trang_dong_tien.bao_cao(tu, den, _cho_tai)
    _cho_tai(phieu.excel(tu, den), f"So_kho_{tu:%Y%m%d}_{den:%Y%m%d}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ------------------------------------------------------------------ số bán
@st.cache_data(show_spinner=False, max_entries=20)
def _file_ban_mau(ngay):
    from mo_phong import ngay_bat_ki
    return ngay_bat_ki.file_ban(ngay)


def _ghi_ban(cac_ngay: dict, nay):
    """Ghi rồi nhớ vừa ghi ngày nào, để trang hiện ngay số đó đã đổi những gì và bước tiếp theo."""
    so_sach.ghi_nhieu_ngay(cac_ngay)
    st.session_state["vua_ghi"] = {"ngay": max(cac_ngay), "so_ngay": len(cac_ngay), "nay": nay, "ca_ngay": ton_kho.dang_ban_ngay(nay)}
    chung.doc.clear()
    st.rerun()


def _di_tiep(ham, cho: str):
    """Làm bước tiếp theo rồi sang trang Chủ quán, mở sẵn khung chat."""
    with st.spinner(cho):
        ham()
    st.session_state.pop("vua_ghi", None)
    st.session_state.update(chat_dang_mo=True, nhay_toi="toi-nay")
    chung.doc.clear()
    st.switch_page(chung.TRANG_CHU_QUAN)


def _vua_ghi_ban(nay):
    """Ghi số bán xong thì được gì: bán so với đoán, tiền thu, nguyên liệu bị trừ, và nút làm bước kế."""
    g = st.session_state.get("vua_ghi")
    ca_ngay = ton_kho.dang_ban_ngay(nay)
    if not g or (g["nay"], g["ca_ngay"]) != (nay, ca_ngay):      # đã sang ca khác thì lời này hết đúng
        return
    from bot import xu_ly
    from mo_phong import dong_ho
    n = g["ngay"]
    k, hom_nay, chu = so_sach.sau_khi_ban(n), ca_ngay and n == nay, chung.vai() == "chu"
    don = doc("DonDeXuat")
    toi = don[don["ma_don"] == f"D{nay:%Y%m%d}"] if len(don) else don
    cho = not ca_ngay and len(toi) and toi["trang_thai"].eq("cho_duyet").any()
    lech = "" if not k["doan"] else f'dự báo {so_vn(k["doan"])}, ' + ("đúng bằng dự báo" if k["tong"] == k["doan"] else f'{"bán hơn" if k["tong"] > k["doan"] else "bán ít hơn"} {so_vn(abs(k["tong"] - k["doan"]))}')
    dung = "".join(f'<div>{esc(t.split(" (")[0])}: <b>{luong(q, dv, t, True)}</b></div>' for t, q, dv in k["dung"][:6])
    buoc = ("Kho chưa trừ, vì ngày hôm nay chưa chốt. Bấm nút dưới đây thì app trừ kho theo số này, xem món nào sắp hết rồi soạn đơn cho sáng mai." if hom_nay and chu else
            "Báo chủ quán bấm Tới 21h để app trừ kho và soạn đơn cho sáng mai." if hom_nay else
            f"Đây là số của ngày {n:%d/%m}, kho đã tính lại. Hôm nay là {nay:%d/%m}: có số bán của hôm nay thì tải tiếp ở dưới." if ca_ngay else
            "Kho đã trừ lại theo số này. Đơn tối nay soạn trước khi có số mới, nên soạn lại rồi hãy duyệt." if cho else
            "Kho đã trừ lại theo số này. Đơn tối nay không đổi, lần soạn đơn tới sẽ dùng số mới.")
    ve(f'<div class="the"><div class="dong-dau"><span class="noi-dung">{nhan("on", "Đã lưu")} Số bán {_n(n)}{" và " + str(g["so_ngay"] - 1) + " ngày khác" if g["so_ngay"] > 1 else ""}</span><span class="so">{so_vn(k["tong"])} cái</span></div>'
       f'<div class="noi-dung">Thu về <b>{esc(tien(k["tien"]))}</b>{", " + lech if lech else ""}.</div>'
       f'<div class="tieu-the" style="margin-top:16px">{"Tối nay kho sẽ trừ" if hom_nay else "Kho đã trừ cho ngày này"}</div><div class="noi-dung luoi-2">{dung}</div>'
       f'<div class="tieu-the" style="margin-top:16px">Bước tiếp theo</div><div class="noi-dung">{buoc}</div></div>')
    if chu and hom_nay and cau_hinh.DANG_DEMO:
        if st.button("Tới 21h, chốt ngày và soạn đơn", key="ban_toi_21h", type="primary", icon=":material/bedtime:"):
            _di_tiep(lambda: dong_ho.vong_21h.chay_vong(nay), "Đội agent đang chốt ngày và soạn đơn...")
    elif chu and cho:
        if st.button("Soạn lại đơn tối nay", key="ban_soan_lai", type="primary"):
            _di_tiep(lambda: xu_ly.xu_ly_chu("chạy ngay"), "Đội agent đang soạn lại đơn...")
    elif chu and not ca_ngay and st.button("Xem kho sau khi trừ", key="ban_xem_kho", type="primary"):
        st.session_state["nhay_toi"] = "kho"
        st.switch_page(chung.TRANG_CHU_QUAN)


CACH_BAN = {"tep": "Tải file từ máy tính tiền", "tay": "Gõ tay từng món"}


def _so_ban(hom_nay):
    nay, hom_nay = hom_nay, ton_kho.ngay_chot(hom_nay)
    ca_ngay = nay > hom_nay                                        # đang bán: gửi file của hôm nay trước 21h thì đơn tối tính theo file
    _vua_ghi_ban(nay)
    _dau("Hôm nay bán được bao nhiêu?", "Dự báo và tồn kho đều học từ số này. Chọn một trong hai cách, không cần làm cả hai.")
    cach = st.segmented_control("Cách nhập", list(CACH_BAN), format_func=CACH_BAN.get, default="tep", required=True, key="cach_ban", label_visibility="collapsed")
    if cach == "tep":
        _ban_tu_file(nay)
        if cau_hinh.DANG_DEMO and nay > ton_kho.MOC:
            _file_mau(nay, ca_ngay)
        return
    _ban_go_tay(nay, ca_ngay)


def _o_ngay_ban(nay, ca_ngay, som_nhat=ton_kho.MOC):
    # khóa có ngày của sổ: sổ sang ngày mới thì ô này tự về ngày mới, khỏi kẹt ở ngày cũ
    return st.date_input("Ngày bán", nay, min_value=som_nhat, max_value=nay, format="DD/MM/YYYY", key=f"ngay_ban_{nay}_{ca_ngay}")


def _file_mau(nay, ca_ngay):
    """Chưa có file thì lấy file mẫu theo ngày: chọn ngày, tải về, rồi thả vào ô trên."""
    with st.container(key="the_file_mau"):
        ve('<div class="tieu-the">Chưa có file? Lấy file mẫu để thử</div>')
        a, b = st.columns(2, vertical_alignment="bottom")
        with a:
            ngay = _o_ngay_ban(nay, ca_ngay)
        mau = _file_ban_mau(ngay) if ngay > ton_kho.MOC else None
        if mau:
            b.download_button(f"Tải file mẫu ngày {ngay:%d/%m}", mau, f"ban_hang_{ngay}.xlsx", key="tep_mau", icon=":material/download:", width="stretch")
        elif ngay > ton_kho.MOC:
            ve(f'<div class="nhac">Ngày {_n(ngay)} tiệm đóng cửa, bán 0 cái nên không có file. {"Bấm Tới 21h ở trang Chủ quán để chốt ngày." if ca_ngay and ngay == nay else ""}</div>')
        else:
            ve(f'<div class="chu-thich">Sổ bắt đầu từ {_n(ton_kho.MOC)}, file mẫu có từ hôm sau.</div>')
        ve(f'<div class="chu-thich">Tải về rồi thả vào ô ở trên. Chọn được tới {_n(nay)} là ngày sổ đang mở, muốn ngày sau đó thì bấm Demo ngày bất kì ở trang Chủ quán.</div>')


def _ban_tu_file(nay):
    tep = st.file_uploader("File cần 3 cột: ngày, tên món, số lượng. Một file có nhiều ngày cũng được", type=["xlsx", "csv"], key=f"tep_ban_{st.session_state.get('lan_tep', 0)}")
    if tep is not None:
        try:
            kq = so_sach.doc_file_ban(tep.name, tep.getvalue())
        except Exception as loi:
            st.error(f"Chưa đọc được file: {loi}")
            return
        hop = {n: s for n, s in kq["ngay"].items() if ton_kho.MOC < n <= nay}
        ten = doc("DanhMucMon").set_index("ma_mon")["ten_mon"]
        if kq["la"]:
            st.warning("Không nhận ra món: " + ", ".join(kq["la"]) + ". Các món này sẽ bị bỏ qua.")
        if not hop:
            st.error(f"File không có ngày nào từ {_n(ton_kho.MOC + timedelta(days=1))} tới {_n(nay)}." if nay > ton_kho.MOC else "Quán đang ở tối 03/07, số bán đã chốt. Sang ngày mai rồi hãy tải file.")
            return
        ve('<div class="the">' + chung.bang_html(["Ngày", "Tổng số bánh", "Bán nhiều nhất"], [[_n(n), so_vn(sum(s.values())), esc(", ".join(f"{ten[m]} {so_vn(s[m])}" for m in sorted(s, key=s.get, reverse=True)[:3]))] for n, s in sorted(hop.items())]) + "</div>")
        if len(kq["ngay"]) > len(hop):
            ve(f'<div class="chu-thich">Bỏ qua {len(kq["ngay"]) - len(hop)} ngày ngoài sổ hoặc chưa tới.</div>')
        if st.button(f"Ghi {len(hop)} ngày này vào sổ", key="ghi_file", type="primary"):
            st.session_state["lan_tep"] = st.session_state.get("lan_tep", 0) + 1      # ghi xong thì ô tải file trống lại, khỏi ghi lần nữa
            _ghi_ban(hop, nay)
        return


def _ban_go_tay(nay, ca_ngay):
    ngay = _o_ngay_ban(nay, ca_ngay)
    if ca_ngay and ngay == nay:
        ve(f'<div class="chu-thich">Hôm nay {_n(nay)} còn đang bán. Có số của hôm nay thì gõ vào đây trước khi bấm Tới 21h. Không có thì app lấy số trong bộ dữ liệu mẫu.</div>')
    b = so_sach.so_ban(ngay)
    trong = ca_ngay and ngay == nay and so_sach.da_nhap_ban(nay) is None      # bộ dữ liệu mẫu có sẵn số của cả hôm nay, chưa bán xong thì đừng lộ ra
    if trong:
        b["so_luong"] = 0
    with st.form("form_ban", border=False):
        cot = st.columns(2, gap="large")
        so = {r.ma_mon: cot[i % 2].number_input(r.ten_mon, 0, 100_000, int(r.so_luong), key=f"ban_{ngay}_{trong}_{r.ma_mon}") for i, r in enumerate(b.itertuples())}
        ve('<div class="chu-thich">Ngày này đã có số trong sổ, sửa rồi bấm Lưu là ghi đè.</div>' if b.attrs["da_co"] and not trong else '<div class="chu-thich">Ngày này chưa có số.</div>')
        if st.form_submit_button("Lưu số bán", type="primary"):
            if trong and not sum(so.values()):      # lỡ bấm khi còn trống thì ngày hôm nay thành bán 0 cái
                st.error("Chưa điền số món nào. Điền số bán của hôm nay rồi bấm Lưu.")
            else:
                _ghi_ban({ngay: so}, nay)


# ------------------------------------------------------------------ kiểm kho
def _tien_lech(x: float) -> str:
    return "" if abs(x) < 1000 else f" Hàng {'hụt' if x < 0 else 'dư'} khoảng {tien(abs(round(x, -3)))} so với sổ."


def _o_dem(cot, r, khoa) -> tuple:
    """Ô nhập đúng kiểu người ta đếm: trứng đếm quả, gói và hộp đếm cái nguyên rồi cân phần đang mở, còn lại cân kg. Trả (số nhập, số gốc trong ô)."""
    ten, ghi = r.ten_nl.split(" (")[0], f"Sổ đang ghi {luong(r.ton, r.don_vi_mua, r.ten_nl, True)}"
    co, nho = don_vi.quy_doi(r.don_vi_mua, r.ten_nl)
    if co:
        nguyen, le, _ = don_vi.tach(r.ton, r.don_vi_mua, r.ten_nl)
        a, b = cot.columns(2, gap="small")
        q = a.number_input(f"{ten} ({r.don_vi_mua} {'1 lít' if (co, nho) == (1000, 'ml') else f'{co:.0f} {nho}'})", 0, 1_000_000, nguyen, step=1, key=khoa, help=ghi)
        l = b.number_input(f"{ten.split()[0]} đang mở ({nho})", 0, int(co) - 1, le, step=don_vi.LE_BUOC, key=f"{khoa}_le", help="Cân phần còn lại của cái đang mở. Không có thì để 0.")
        return q + l / co, nguyen + le / co
    if r.don_vi_mua in don_vi.NGUYEN:
        goc = int(float(r.ton) + 0.5)
        return cot.number_input(f"{ten} ({r.don_vi_mua})", 0, 1_000_000, goc, step=1, key=khoa, help=ghi), goc
    goc = round(float(r.ton), 2)
    return cot.number_input(f"{ten} ({r.don_vi_mua})", 0.0, 1e6, goc, step=0.5, format="%.2f", key=khoa, help=ghi), goc


def _kiem_kho(hom_nay):
    if ton_kho.dang_ban_ngay(hom_nay):
        _dau("Đếm kho cuối ngày", "Đếm sau khi bán xong thì số mới khớp với sổ.")
        return ve('<div class="nhac">Quán đang ca ngày, chưa bán xong. Sang trang Chủ quán bấm <b>Tới 21h</b> rồi quay lại đếm nha.</div>')
    _dau("Đếm kho cuối ngày", "Điền số đếm được. Món nào lệch với sổ thì app sửa tồn và nhớ lý do.")
    kho, gia = trang_chu_quan.kho_hom_nay(hom_nay), so_sach.gia_mua()
    kho = kho.assign(tien=kho["ton"].astype(float) * kho["ma_nl"].map(gia)).sort_values("tien", ascending=False)      # đếm món nhiều tiền trước
    if kho["tien"].sum() > 0:
        ve(f'<div class="nhac">Bận thì đếm 3 món đầu thôi: <b>{esc(", ".join(kho["ten_nl"].head(3)))}</b>, chiếm {kho["tien"].head(3).sum() / kho["tien"].sum() * 100:.0f}% tiền hàng trong kho.</div>')
    with st.form("form_kiem", border=False):
        cot = [o for _ in range((len(kho) + 1) // 2) for o in st.columns(2, gap="large")]      # mỗi hàng một cặp ô, để điện thoại vẫn đúng thứ tự
        dem = {r.ma_nl: _o_dem(cot[i], r, f"kiem_{hom_nay}_{r.ma_nl}_{r.ton:.2f}") for i, r in enumerate(kho.itertuples())}
        a, b = st.columns(2, gap="large")
        ly_do = a.selectbox("Lý do nếu có lệch", so_sach.LY_DO_LECH)
        nguoi = b.text_input("Người đếm", max_chars=40)
        if st.form_submit_button("Lưu kết quả đếm", type="primary"):
            so = kho.set_index("ma_nl")["ton"].astype(float)
            gia_ten = dict(zip(kho["ten_nl"], kho["ma_nl"].map(gia)))
            sua = {m: q for m, (q, goc) in dem.items() if abs(q - goc) >= 0.005}      # ô không đụng tới thì giữ số lẻ trong sổ
            lech = so_sach.ghi_kiem_kho(hom_nay, sua, ly_do, nguoi.strip())
            _bao("on", "Kho khớp với sổ, không phải sửa gì." if not lech else
                 "Đã sửa tồn: " + "; ".join(f"{t} từ {luong(c, dv, t)} thành {luong(m, dv, t)}" for t, c, m, dv in lech) + "." + _tien_lech(sum((m - c) * gia_ten[t] for t, c, m, _ in lech)))
    cu = doc("KiemKho")
    if len(cu):
        nl = doc("NguyenLieu").set_index("ma_nl")
        ten, dv = nl["ten_nl"], nl["don_vi_mua"]
        with st.expander("Các lần kiểm kho trước"):
            tuan = cu[pd.to_datetime(cu["ngay"]).dt.date > hom_nay - timedelta(days=7)]
            hut = float(((tuan["so_dem"] - tuan["so_sach"]) * tuan["ma_nl"].map(gia)).sum())
            if _tien_lech(hut):
                ve(f'<div class="chu-thich">7 ngày qua:{esc(_tien_lech(hut))}</div>')
            ve(chung.bang_html(["Ngày", "Món", "Theo sổ", "Đếm được", "Lý do", "Người đếm"],
                               [[_n(pd.Timestamp(r.ngay)), esc(ten[r.ma_nl]), esc(luong(r.so_sach, dv[r.ma_nl], ten[r.ma_nl])), esc(luong(r.so_dem, dv[r.ma_nl], ten[r.ma_nl])), esc(r.ly_do), esc(r.nguoi or "")] for r in cu.iloc[::-1].head(30).itertuples()]))


# ------------------------------------------------------------------ công nợ
def _cong_no(hom_nay):
    _dau("Còn nợ ai bao nhiêu?", "Tính theo số hàng giao thật, không theo số đặt.")
    c, dung = so_sach.cong_no(hom_nay), so_sach.giao_dung(hom_nay)
    if c.empty:
        return ve('<div class="nhac">Chưa mua hàng của ai nên chưa có nợ.</div>')
    ve(f'<div class="ba-o{" hai" if len(c) in (2, 4) else ""}">' + "".join(
        f'<div class="the">{o_icon("xe_giao", "hat_de", 28, 50)}<div class="hang-ten" style="font-size:18px">{esc(r.ten)}</div><div class="so-nho">{esc(tien(r.no))}</div>'
        f'<div class="chu-thich">{"Mua tiền mặt, trả ngay khi nhận" if r.tien_mat else f"Đã mua {esc(tien(r.mua))}, đã trả {esc(tien(r.tra))}"}</div>'
        + (f'<div class="chu-thich">Giao đúng {dung[r.Index][0]} trong {dung[r.Index][1]} chuyến đã đối chiếu phiếu</div>' if r.Index in dung else "") + '</div>' for r in c.itertuples()) + "</div>")
    con = c[c["no"] >= 1]
    if len(con):
        ve('<div class="cach-nho"></div>')
        n = st.selectbox("Trả tiền cho", list(con.index), format_func=lambda m: con.at[m, "ten"], key="tra_ncc")
        with st.form("form_tra", border=False):
            a, c, b = st.columns(3)
            quy = c.selectbox("Trả bằng", ["ngan_hang", "tien_mat"], format_func={"ngan_hang": "Chuyển khoản", "tien_mat": "Tiền mặt"}.get)
            q = a.number_input("Số tiền (đồng)", 0, int(con.at[n, "no"]), int(con.at[n, "no"]), step=100_000, key=f"tra_{n}_{int(con.at[n, 'no'])}")
            g = b.text_input("Ghi chú", max_chars=80, placeholder="số hóa đơn, đợt trả...")
            if st.form_submit_button("Ghi đã trả", type="primary"):
                if q <= 0:
                    st.error("Số tiền trả phải lớn hơn 0.")
                else:
                    so_sach.ghi_tra_tien(hom_nay, n, q, g.strip(), quy)
                    _bao("on", f"Đã ghi trả {con.at[n, 'ten']} {tien(q)}. Quỹ đã trừ khoản này.")
    doi = so_sach.tien_doi(hom_nay)
    if doi:
        ten = so_sach.ncc()["ten"]
        ve('<div class="cach-nho"></div>')
        with st.container(key="hd_doi"):
            ve(f'<div class="tieu-the">Cần nhà cung cấp trừ lại</div><div class="so-nho" style="margin:2px 0 10px">{esc(tien(sum(d["tien"] for d in doi)))}</div>'
               + "".join(f'<div style="display:flex;justify-content:space-between;gap:16px;padding:10px 0;border-top:1px solid rgba(74,44,32,.12)"><div>{esc(d["ten_nl"])}: phiếu tính dư {so_gon(d["thieu"])} {esc(d["don_vi"])}'
                         f'<div class="chu-thich">{esc(ten.get(d["ma_ncc"], ""))}, {d["ngay"]:%d/%m}</div></div><b style="white-space:nowrap">{esc(tien(d["tien"]))}</b></div>' for d in doi)
               + '<div class="chu-thich" style="margin-top:10px">Số nợ ở trên tính theo hàng thật nhận nên đã không gồm khoản này. Lỡ trả đủ theo phiếu rồi thì nhớ xin lại.</div>')
            for n in dict.fromkeys(d["ma_ncc"] for d in doi):
                if st.button(f"{ten.get(n, '')} đã trừ hoặc trả lại", key=f"doi_{n}"):
                    so_sach.ghi_da_doi(n)
                    _bao("on", f"Đã khép khoản tính dư của {ten.get(n, '')}.")
    ve('<div class="chu-thich">App chỉ ghi sổ, không chuyển tiền thay chủ quán.</div>')


# ------------------------------------------------------------------ dòng tiền
def _dong_tien(hom_nay):
    import trang_dong_tien
    trang_dong_tien.hien(hom_nay, _dau, _bao)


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
        if st.form_submit_button("Lưu cài đặt", type="primary"):
            thue, luong, dien = (round(x * 1e6) for x in (thue, luong, dien))
            so_sach.luu_cai_dat(thue=thue, luong=luong, dien_khac=dien, dia_chi=dc.strip(), dien_thoai=dt.strip(), nguoi_lap=nl.strip())
            _bao("on", f"Đã lưu. Chi phí cố định {tien(thue + luong + dien)} mỗi tháng.")


# ------------------------------------------------------------------ trang
def hien_thi():
    st.markdown("<style>.block-container{max-width:1000px !important;margin-left:auto;margin-right:auto}</style>", unsafe_allow_html=True)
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
    if st.session_state.get("viec_so") not in cac:
        st.session_state["viec_so"] = cac[0]
    with st.container(key="thanh_so"):
        viec = st.segmented_control("Việc", cac, format_func=VIEC.get, required=True, key="viec_so", label_visibility="collapsed")
    if "so_bao" in st.session_state:
        loai, chu = st.session_state.pop("so_bao")
        ve(f'<div class="nhac">{nhan(loai, "Đã lưu")} {esc(chu)}</div>')
    {"don": lambda: _don_hang(hom_nay, vai), "phieu": lambda: _phieu(hom_nay, vai), "ban": lambda: _so_ban(hom_nay), "kiem": lambda: _kiem_kho(hom_nay), "no": lambda: _cong_no(hom_nay), "tien": lambda: _dong_tien(hom_nay), "cai": _cai_dat}[viec]()
    ve(chan_trang("Phiếu và sổ lấy từ cùng một nguồn số với đội agent."))
