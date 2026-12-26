"""Chọn ngày cũ trên lịch: xem lại đúng ngày đó, không đổi sổ, không lùi giờ của quán."""
import shutil
from datetime import date

import pandas as pd
import pytest

import cau_hinh
import luu_tru
import vong_21h
from bot import xu_ly

BA, TU = date(2022, 7, 3), date(2022, 7, 4)
BANG = ("DonDeXuat", "NhapKho", "TonKho", "NhatKy", "KiemKho")


@pytest.fixture
def quan(tmp_path, monkeypatch):
    sao = tmp_path / "a.xlsx"
    shutil.copyfile(cau_hinh.THU_MUC_GOC / "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx", sao)
    for k, v in {"FILE_EXCEL": sao, "NGAY_GIA_LAP": str(BA), "DANG_DEMO": True, "MA_WEB": ""}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(vong_21h, "DON_DEMO", False)
    monkeypatch.setattr(vong_21h, "gui", lambda *a, **k: None)
    xu_ly.xu_ly_chu("chạy ngay")
    don = luu_tru.doc_bang("DonDeXuat")
    luu_tru.ghi_bang("DonDeXuat", don.assign(trang_thai="da_gui"))
    assert xu_ly.xu_ly_chu("sang ngày mai") == ""
    # hóa đơn Phú Hưng sáng 4/7: thiếu 25 kg bột, các món khác đúng đơn
    ph = don[don["ma_ncc"] == don.loc[don["ten_nl"].str.startswith("Bột mì"), "ma_ncc"].iloc[0]]
    giao = [float(r.so_luong) - (25 if r.ten_nl.startswith("Bột mì") else 0) for r in ph.itertuples()]
    luu_tru.them_dong("NhapKho", [dict(luc=f"{TU} 07:00", ma_ncc=r.ma_ncc, ma_nl=r.ma_nl, so_luong=q, don_vi=r.don_vi, don_gia=r.don_gia, thanh_tien=q * r.don_gia,
                                       trang_thai="ok", ngay_kho=str(TU), cong_kho=q, cong_phieu=q) for r, q in zip(ph.itertuples(), giao)])


def _mo(xem=None):
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_string(f"""
import sys
sys.path.insert(0, {str(cau_hinh.THU_MUC_GOC / "dashboard")!r})
import chung, trang_chu_quan
chung.doc.clear()
trang_chu_quan.hien_thi()
""", default_timeout=120)
    if xem:
        a.session_state["xem_ngay"] = xem
    a.run()
    assert not a.exception and not a.warning, [x.value for x in a.warning]
    return a


def _chu(a):
    return " ".join(m.value for m in a.markdown)


def test_xem_lai_3_7_roi_ve_hom_nay(quan):
    truoc = {b: luu_tru.doc_bang(b).to_csv() for b in BANG}
    a = _mo()
    a.date_input[0].set_value(BA).run()                                   # chọn ngày cũ là mở ra luôn
    chu = _chu(a)
    assert not a.exception and "Đang xem lại Chủ nhật 03/07/2022" in chu and "Quán vẫn đang ở Thứ Hai 04/07" in chu
    assert "Phú Hưng" in chu and "275 kg" in chu and "250 kg" in chu and "thiếu 25 kg" in chu          # đơn 3/7 đặt cạnh hàng nhận 4/7
    assert "chưa có hóa đơn" in chu                                       # hai bên kia chưa gửi hóa đơn thì không khen đúng
    a.button(key="xem_sau").click().run()                                 # 4/7 là hôm nay nên về trang thường
    assert "Việc ban ngày" in _chu(a) and "đang làm" in _chu(a) and "xem_ngay" not in a.session_state
    assert cau_hinh.hom_nay() == TU and truoc == {b: luu_tru.doc_bang(b).to_csv() for b in BANG}


def test_xem_lai_4_7_co_hang_nhan_ban_va_kho(quan):
    xu_ly.xu_ly_chu("chạy ngay")
    assert xu_ly.xu_ly_chu("sang ngày mai") == ""                          # sang 5/7; đơn tối 4/7 không duyệt nên bị bỏ
    chu = _chu(_mo(TU))
    assert "bán thật 383 cái" in chu and "Đoán 456 cái" in chu
    assert "thiếu 25 kg" in chu and "không được duyệt nên đã bỏ" in chu
    kho = luu_tru.doc_bang("TonKhoTheoNgay")
    kho = kho[(pd.to_datetime(kho["ngay"]).dt.date == TU)].set_index("ma_nl")["ton_cuoi_ngay"]
    from mo_phong import ton_kho
    assert kho.round(6).to_dict() == ton_kho.xem_ton(TU).set_index("ma_nl")["ton_hien_tai"].round(6).to_dict()
