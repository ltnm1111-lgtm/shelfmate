"""File bán theo ngày và dòng tiền: tiền không được trừ hai lần, tài sản phải bằng nợ + vốn, file bán phải thật sự đổi đơn tối."""
import io
from datetime import date

import pandas as pd
import pytest

import cau_hinh
import dong_tien
import luu_tru
import so_sach
from bot import xu_ly
from mo_phong import dong_ho, ton_kho
from test_giao_thieu import _dung, quan, so_trong_ram  # noqa: F401

N3, N4, N5 = date(2022, 7, 3), date(2022, 7, 4), date(2022, 7, 5)
FILE_BAN = cau_hinh.THU_MUC_GOC / "du_lieu" / "ban_hang_ngay"


def _doc(ten):
    return so_sach.doc_file_ban(ten, (FILE_BAN / ten).read_bytes())


def _so_goc():
    b = pd.read_excel(cau_hinh.THU_MUC_GOC / "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx", sheet_name="BanHang")
    b["ngay"] = pd.to_datetime(b["ngay"]).dt.date
    return b


def test_file_tung_ngay_khop_so_goc():
    goc, cac = _so_goc(), sorted(FILE_BAN.glob("ban_hang_*.xlsx"))
    assert len(cac) == 14
    for f in cac:
        kq, ngay = _doc(f.name), date.fromisoformat(f.stem[-10:])
        assert not kq["la"] and kq["ngay"] == {ngay: goc[goc["ngay"] == ngay].set_index("ma_mon")["so_luong"].to_dict()}
        d = pd.read_excel(f)
        assert (d["Số lượng"] * d["Đơn giá"] == d["Thành tiền"]).all() and d["Giờ"].is_monotonic_increasing


def _don_toi():
    d = luu_tru.doc_bang("DonDeXuat")
    return d[d["ma_don"] == "D20220704"].set_index("ma_nl")["so_luong"].astype(float).to_dict()


def test_tai_file_ca_ngay_thi_don_toi_tinh_theo_file(quan):
    truoc = ton_kho.doc_ton_kho(N4).set_index("ma_nl")["ton_hien_tai"]
    so_sach.ghi_nhieu_ngay(_doc("ban_hang_2022-07-04.xlsx")["ngay"])
    assert ton_kho.dang_ban_ngay(N4) and ton_kho.doc_ton_kho(N4).set_index("ma_nl")["ton_hien_tai"].to_dict() == pytest.approx(truoc.to_dict())       # chưa 21h thì kho chưa trừ
    assert dong_tien.doanh_thu(N4).empty                             # và quỹ chưa cộng
    dong_ho.toi_21h()
    that, kho = _don_toi(), ton_kho.doc_ton_kho(N4).set_index("ma_nl")["ton_hien_tai"]
    so_sach.ghi_nhieu_ngay(_doc("thu_khach_dat_tiec_2022-07-04.xlsx")["ngay"])
    kho2 = ton_kho.doc_ton_kho(N4).set_index("ma_nl")["ton_hien_tai"]
    assert (kho2 <= kho + 1e-9).all() and kho2["NL02"] < kho["NL02"] - 5      # sửa sau 21h thì kho cũng tính lại
    xu_ly.xu_ly_chu("chạy ngay")
    assert "NL02" not in that and _don_toi()["NL02"] >= 5             # tiệc ăn hết bơ thì đơn tối phải thêm bơ
    assert dong_tien.doanh_thu(N4)[N4] == 7_162_000 + 150 * 25_000 + 100 * 28_000


def test_ngay_dau_chi_co_von(quan, monkeypatch):
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", str(N3))
    b = dong_tien.bao_cao(N4, N3)
    assert b["so_quy"].empty and b["tien"]["cuoi"] == 120_000_000 and b["lai_lo"]["loi"] == 0


def test_nhan_hang_chua_tru_quy_tra_tien_moi_tru(quan):
    dong_ho.toi_21h()
    b = dong_tien.bao_cao(N4, N4)
    no, cho = so_sach.cong_no(N4), so_sach.nhap_hang(N4).query("ma_ncc == 'NCC04'")["thanh_tien"].sum()
    assert b["tai_san"]["no_ncc"] == pytest.approx(no["no"].sum()) and no["no"].sum() > 0
    assert b["tien"]["ncc"] == pytest.approx(cho)                    # chỉ mối chợ trả tiền mặt là đã trừ
    assert b["tien"]["cuoi"] == pytest.approx(120_000_000 + 7_162_000 - cho)
    loi = b["lai_lo"]["loi"]
    ma = no["no"].idxmax()
    so_sach.ghi_tra_tien(N4, ma, int(no.at[ma, "no"]), "", "tien_mat")
    c = dong_tien.bao_cao(N4, N4)
    assert c["tien"]["cuoi"] == pytest.approx(b["tien"]["cuoi"] - int(no.at[ma, "no"])) and c["quy_cuoi"]["ngan_hang"] == b["quy_cuoi"]["ngan_hang"]
    assert c["lai_lo"]["loi"] == pytest.approx(loi)                  # trả nợ không làm lời ít đi


def test_giao_thieu_giao_bu_khong_tinh_tien_hai_lan(quan):
    """Phú Hưng giao thiếu nửa, hẹn bù: nợ và quỹ chỉ tính phần đã nhận, bù xong mới đủ tiền đơn."""
    don = luu_tru.doc_bang("DonDeXuat")
    d = don[(don["ma_don"] == "D20220703") & (don["ma_ncc"] == "NCC01")]
    dau = d.iloc[0]["ma_nl"]
    _dung(*[(r.ma_nl, r.ten_nl, float(r.so_luong) * (0.5 if r.ma_nl == dau else 1), r.don_vi, int(r.don_gia)) for r in d.itertuples()])
    xu_ly.xu_ly_nut("chot:D20220703.NCC01:bu")
    dong_ho.toi_21h()
    no = lambda ngay: dong_tien.bao_cao(N4, ngay)["tai_san"]["no_ncc"]
    r = d.iloc[0]
    assert no(N4) == pytest.approx(so_sach.cong_no(N4)["no"].sum())
    truoc = so_sach.cong_no(N4).at["NCC01", "no"]
    dong_ho.sang_ngay_moi()
    assert no(N5) == pytest.approx(so_sach.cong_no(N5)["no"].sum())
    assert so_sach.cong_no(N5).at["NCC01", "no"] == pytest.approx(truoc + r.so_luong * 0.5 * r.don_gia, abs=2)


def test_khoan_ghi_tay(quan):
    dong_ho.toi_21h()
    a = dong_tien.bao_cao(N4, N4)
    goi = dong_tien.con_phai_tra_thang("thue", N4)
    assert goi == 22_581_000                                         # 28 trong 31 ngày của tháng 7
    dong_tien.ghi_khoan(N4, "thue", goi)
    dong_tien.ghi_khoan(N4, "rut_von", 3_000_000, "tien_mat")
    dong_tien.ghi_khoan(N4, "nop_nh", 1_000_000)
    b = dong_tien.bao_cao(N4, N4)
    assert dong_tien.con_phai_tra_thang("thue", N4) == 0
    assert b["lai_lo"]["loi"] == pytest.approx(a["lai_lo"]["loi"])       # trả trước cả tháng và rút vốn đều không phải lỗ
    assert b["tien"]["cuoi"] == pytest.approx(a["tien"]["cuoi"] - goi - 3_000_000)
    assert b["quy_cuoi"]["tien_mat"] == pytest.approx(a["quy_cuoi"]["tien_mat"] - 4_000_000)
    dong_tien.ghi_khoan(N4, "chi_khac", 500_000, "tien_mat", "hộp giấy")
    c = dong_tien.bao_cao(N4, N4)
    assert c["lai_lo"]["loi"] == pytest.approx(a["lai_lo"]["loi"] - 500_000)
    assert dong_tien.xoa_khoan_cuoi().startswith("Chi khác") and dong_tien.bao_cao(N4, N4)["lai_lo"]["loi"] == pytest.approx(a["lai_lo"]["loi"])
    for sai in (0, -5, 1.5):
        with pytest.raises(ValueError):
            dong_tien.ghi_khoan(N4, "chi_khac", sai)


def test_hai_tuan_noi_tiep_nhau(quan):
    """Tua tới 17/7: quỹ cuối tuần trước = quỹ đầu tuần sau, lời hai tuần cộng lại bằng lời cả kỳ, báo cáo in được."""
    import phieu
    dong_ho.toi_21h()
    dong_ho.tua_toi(date(2022, 7, 17))
    so_sach.ghi_kiem_kho(date(2022, 7, 17), {"NL01": 5.0}, so_sach.LY_DO_LECH[0])
    for loai in dong_tien.LOAI:                                       # đủ mọi loại dòng thì báo cáo vẫn phải gọn một trang
        dong_tien.ghi_khoan(date(2022, 7, 17), loai, 1_000_000)
    a, b, c = (dong_tien.bao_cao(date(2022, 7, x), date(2022, 7, y)) for x, y in ((4, 10), (11, 17), (4, 17)))
    assert a["quy_cuoi"] == pytest.approx(b["quy_dau"]) and c["tien"]["cuoi"] == pytest.approx(b["tien"]["cuoi"])
    assert a["lai_lo"]["loi"] + b["lai_lo"]["loi"] == pytest.approx(c["lai_lo"]["loi"], abs=1) == pytest.approx(c["tai_san"]["loi"], abs=1)
    pdfium = pytest.importorskip("pypdfium2")
    p = pdfium.PdfDocument(phieu.tai_chinh(c))
    chu = p[0].get_textpage().get_text_range()
    assert len(p) == 1 and "không dùng để nộp thuế" in chu and phieu.so(round(c["lai_lo"]["loi"]), 0) in chu
    s = pd.read_excel(io.BytesIO(phieu.tai_chinh_excel(c)), sheet_name=None, header=3)
    assert s["Sổ tiền mặt"]["Còn lại"].dropna().iloc[-1] == pytest.approx(c["quy_cuoi"]["tien_mat"], abs=1)


@pytest.mark.parametrize("ma,thay", [("chu1", True), ("nv1", False)])
def test_chi_chu_quan_thay_dong_tien(quan, monkeypatch, ma, thay):
    import sys
    sys.path.insert(0, str(cau_hinh.THU_MUC_GOC / "dashboard"))
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    st.cache_data.clear()
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    monkeypatch.setattr(cau_hinh, "MA_WEB", "chu1")
    monkeypatch.setattr(cau_hinh, "MA_NHAN_VIEN", "nv1")
    dong_ho.toi_21h()
    a = AppTest.from_string("import trang_so_sach; trang_so_sach.hien_thi()", default_timeout=90).run()
    a.session_state["viec_so"] = "tien"
    a.text_input(key="so_ma").input(ma).run()
    assert not a.exception
    assert ("Tiền trong quỹ" in " ".join(m.value for m in a.markdown)) == thay
    if thay:
        a.session_state["viec_so"] = "phieu"
        a.session_state["loai_phieu"] = "tai_chinh"
        a.run()
        assert not a.exception and any("không phải tờ khai thuế" in m.value for m in a.markdown)


def test_ghi_so_ban_xong_co_buoc_tiep(quan, monkeypatch):
    """Ghi số bán giữa ca ngày thì hiện bán so với dự báo, nguyên liệu sẽ trừ và nút Tới 21h ngay tại chỗ."""
    import sys
    sys.path.insert(0, str(cau_hinh.THU_MUC_GOC / "dashboard"))
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    st.cache_data.clear()
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    monkeypatch.setattr(cau_hinh, "MA_WEB", "")
    ngay = cau_hinh.hom_nay()
    assert so_sach.da_nhap_ban(ngay) is None
    so = _doc(f"ban_hang_{ngay}.xlsx")["ngay"]
    a = AppTest.from_string("import trang_so_sach; trang_so_sach.hien_thi()", default_timeout=90)
    a.session_state["viec_so"] = "ban"
    so_sach.ghi_nhieu_ngay(so)
    a.session_state["vua_ghi"] = {"ngay": ngay, "so_ngay": 1, "nay": ngay, "ca_ngay": True}
    a.run()
    chu = " ".join(m.value for m in a.markdown)
    assert not a.exception and "Tối nay kho sẽ trừ" in chu and "Bước tiếp theo" in chu and "dự báo" in chu
    assert [b.key for b in a.button if b.key == "ban_toi_21h"]
    assert so_sach.da_nhap_ban(ngay) == sum(so[ngay].values()) == so_sach.sau_khi_ban(ngay)["tong"]


def test_khong_con_chuoi_quen_chu_f():
    """Chuỗi hiện lên web mà còn nguyên {"... if ...} là quên chữ f."""
    import ast
    import re
    for tep in (cau_hinh.THU_MUC_GOC / "dashboard").glob("*.py"):
        cay = ast.parse(tep.read_text(encoding="utf-8"))
        for n in ast.walk(cay):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                assert not re.search(r'\{[^{}\n]*(" if | else "|\bfor \w+ in )[^{}\n]*\}', n.value), f"{tep.name}:{n.lineno}"
