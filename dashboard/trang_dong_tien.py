"""Mục DÒNG TIỀN trong Sổ sách và phần xem trước Báo cáo tài chính. Chỉ chủ quán thấy. Số lấy từ dong_tien.py, không tính gì ở đây."""
from datetime import timedelta

import streamlit as st

import chung
import dong_tien
import so_sach
from chung import esc, so_vn, tien
from giao_dien import ve
from mo_phong import ton_kho


def _o(ten, so, phu):
    return f'<div class="the"><div class="hang-ten" style="font-size:18px">{esc(ten)}</div><div class="so-nho">{esc(so)}</div><div class="chu-thich">{esc(phu)}</div></div>'


def hien(hom_nay, dau, bao):
    dau("Quán còn bao nhiêu tiền?", "Bán được thì cộng, trả tiền thì trừ. Hàng nhận mà chưa trả là nợ, quỹ chưa trừ.")
    b = dong_tien.bao_cao(ton_kho.MOC + timedelta(days=1), hom_nay)
    q, ts, x = b["quy_cuoi"], b["tai_san"], b["lai_lo"]
    quy, no = q["tien_mat"] + q["ngan_hang"], ts["no_ncc"] + ts["chua_tra"]
    khoang = f"ngày {b['chot']:%d/%m}" if b["chot"] <= b["tu"] else f"từ {b['tu']:%d/%m} tới {b['chot']:%d/%m}"
    loi = f"{'Lời' if x['loi'] >= 0 else 'Lỗ'} {khoang}" if x["so_ngay"] else "Lời lỗ"
    ve('<div class="ba-o">' + _o("Tiền trong quỹ", tien(quy), f"Tiền mặt {tien(q['tien_mat'])}, ngân hàng {tien(q['ngan_hang'])}")
       + _o("Còn phải trả", tien(no), f"Nhà cung cấp {tien(ts['no_ncc'])}, thuê lương điện đã tới ngày {tien(ts['chua_tra'])}")
       + _o(loi, tien(abs(x["loi"])) if x["so_ngay"] else "Chưa có", "Bán trừ nguyên liệu đã dùng và chi phí của những ngày đó") + "</div>")
    du = quy - no
    ve(f'<div class="nhac">{"Trả hết các khoản trên thì quán còn" if du >= 0 else "Trả hết các khoản trên thì quán thiếu"} <b>{esc(tien(abs(du)))}</b>. Tiền trong quỹ không phải tiền lời: quỹ có cả vốn và tiền chưa trả cho người khác.</div>')
    if ts["no_ncc"] >= 1:
        st.button(f"Trả nợ nhà cung cấp, còn {tien(ts['no_ncc'])}", key="quy_tra_no", on_click=lambda: st.session_state.update(viec_so="no"))
    for k, v in q.items():
        if v < 0:
            st.warning(f"Quỹ {dong_tien.QUY[k].lower()} đang âm {tien(-v)}. Có thể vốn ban đầu nhập thiếu hoặc có khoản chuyển tiền chưa ghi.")
    if q["tien_mat"] >= 50_000_000:
        ve(f'<div class="nhac">Tiền mặt ở quán đang nhiều. Nộp bớt vào ngân hàng cho an toàn, rồi ghi một khoản “{dong_tien.LOAI["nop_nh"][0]}” bên dưới.</div>')
    if b["gia_dinh"]:
        ve(f'<div class="chu-thich">Đang dùng mức giả định cho {esc(" và ".join(b["gia_dinh"]))}. Vốn sửa ngay bên dưới, tiền thuê và lương sửa ở mục Cài đặt.</div>')
    with st.expander("Vốn ban đầu", expanded=False):
        cd = so_sach.cai_dat()
        with st.form("form_von", border=False):
            c1, c2, c3 = st.columns(3)
            tm = c1.number_input("Tiền mặt tối 03/07 (triệu)", 0.0, 100_000.0, cd["von_tien_mat"] / 1e6, step=1.0, format="%.1f")
            nh = c2.number_input("Trong ngân hàng tối 03/07 (triệu)", 0.0, 100_000.0, cd["von_ngan_hang"] / 1e6, step=1.0, format="%.1f")
            ck = c3.number_input("Khách chuyển khoản (%)", 0, 100, cd["ban_ck"], step=5)
            ve(f'<div class="chu-thich">Hàng có sẵn trong kho tối 03/07 trị giá {esc(tien(ts["von_dau"] - cd["von_tien_mat"] - cd["von_ngan_hang"]))}, app tự tính vào vốn.</div>')
            if st.form_submit_button("Lưu vốn ban đầu", type="primary"):
                so_sach.luu_cai_dat(von_tien_mat=round(tm * 1e6), von_ngan_hang=round(nh * 1e6), ban_ck=ck)
                bao("on", f"Đã lưu vốn ban đầu {tien(round((tm + nh) * 1e6))}.")

    ve('<div class="cach-nho"></div><div class="tieu-the">Ghi một khoản thu, chi</div>'
       '<div class="chu-thich">Tiền bán và tiền trả nhà cung cấp tự vào sổ, đừng ghi lại ở đây. Trả nhà cung cấp thì ghi ở mục Công nợ.</div>')
    loai = st.selectbox("Khoản gì", list(dong_tien.LOAI), format_func=lambda k: dong_tien.LOAI[k][0], key="quy_loai")
    co_dinh, chuyen = loai in dong_tien.CO_DINH, dong_tien.LOAI[loai][1] == 0
    goi = dong_tien.con_phai_tra_thang(loai, hom_nay) if co_dinh else 0
    with st.form("form_quy", border=False):
        c1, c2, c3 = st.columns(3)
        so = c1.number_input("Số tiền (đồng)", 0, 10 ** 10, goi, step=100_000, key=f"quy_so_{loai}_{goi}")
        nguon = "ngan_hang" if chuyen else c2.selectbox("Quỹ", ["ngan_hang", "tien_mat"], format_func=dong_tien.QUY.get, key="quy_nguon")
        ghi = c3.text_input("Ghi chú", max_chars=80, key=f"quy_ghi_{loai}")
        if co_dinh:
            ve(f'<div class="chu-thich">Tháng {hom_nay:%m} ' + (f"còn phải trả {esc(tien(goi))}" if goi else "đã trả đủ") + (", tính từ 04/07 là ngày bắt đầu ghi sổ" if hom_nay.month == 7 and hom_nay.year == 2022 else "") + ".</div>")
        if st.form_submit_button("Ghi vào sổ", type="primary"):
            if so <= 0:
                st.error("Số tiền phải lớn hơn 0.")
            else:
                dong_tien.ghi_khoan(hom_nay, loai, so, nguon, ghi.strip())
                bao("on", f"Đã ghi {dong_tien.LOAI[loai][0].lower()} {tien(so)}.")

    s = b["so_quy"]
    ve('<div class="cach-nho"></div><div class="tieu-the">Sổ quỹ</div>')
    if s.empty:
        ve('<div class="nhac">Chưa có tiền vào hay ra. Qua ngày bán đầu tiên là sổ tự ghi.</div>')
    else:
        con = sum(b["quy_dau"].values()) + (s["thu"] - s["chi"]).cumsum()
        def lien(x):
            return f'<span style="white-space:nowrap">{x}</span>'
        ve('<div class="the">' + chung.bang_html(["Khoản", "Vào, ra", "Quỹ còn"],
           [[f'{esc(r.dien_giai)}<div class="chu-thich">{r.ngay:%d/%m} · {dong_tien.QUY[r.quy]}</div>',
             lien(f"+{so_vn(r.thu)}" if r.thu else f"−{so_vn(r.chi)}"), lien(so_vn(con[i]))]
            for i, r in list(zip(s.index, s.itertuples()))[::-1][:20]]) + "</div>")
        ve('<div class="chu-thich">20 dòng mới nhất, tính bằng đồng. Đủ sổ thì tải ở Phiếu &amp; báo cáo, mục Báo cáo tài chính.</div>')
    if len(chung.doc("SoQuy")) and st.button("Bỏ khoản ghi tay gần nhất", key="quy_bo"):
        bao("on", f"Đã bỏ khoản: {dong_tien.xoa_khoan_cuoi().lower()}.")


def bao_cao(tu, den, cho_tai):
    """Báo cáo tài chính của khoảng ngày: PDF một trang để xem, Excel để người làm sổ sách dùng tiếp."""
    import phieu
    b = dong_tien.bao_cao(tu, den)
    st.download_button("Tải Excel, có đủ sổ quỹ", phieu.tai_chinh_excel(b), f"Bao_cao_tai_chinh_{tu:%Y%m%d}_{den:%Y%m%d}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="tai_tc_excel")
    cho_tai(phieu.tai_chinh(b), f"Bao_cao_tai_chinh_{tu:%Y%m%d}_{den:%Y%m%d}.pdf")
    ve('<div class="chu-thich">Báo cáo để chủ quán xem, không phải tờ khai thuế.</div>')
