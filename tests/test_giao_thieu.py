"""Hóa đơn so với đơn đã đặt: báo thiếu, báo giá lệch, món không giao thì trừ khỏi kho."""
import shutil
from datetime import date

import pytest

import cau_hinh
import luu_tru
import vong_21h
from bot import xu_ly
from mo_phong import ton_kho


@pytest.fixture
def quan(tmp_path, monkeypatch):
    sao = tmp_path / "a.xlsx"
    shutil.copyfile(cau_hinh.THU_MUC_GOC / "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx", sao)
    for k, v in {"FILE_EXCEL": sao, "NGAY_GIA_LAP": "2022-07-03", "DANG_DEMO": True}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(vong_21h, "DON_DEMO", False)
    monkeypatch.setattr(vong_21h, "gui", lambda *a, **k: None)
    tin = []
    monkeypatch.setattr(xu_ly, "_gui", lambda t, nut=None: tin.append((t, nut)) or True)
    vong_21h.chay_vong()
    don = luu_tru.doc_bang("DonDeXuat")
    don["trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    xu_ly.xu_ly_chu("sang ngày mai")                       # 04/07: hàng tối qua đã về
    return tin


def _dung(*dong, ncc="NCC01", ma="x"):
    xu_ly._CHO_XAC_NHAN[ma] = {"ma_ncc": ncc, "ngay": "2026-12-14", "do_tin_cay": 1.0, "dong": [
        {"ma_nl": m, "ten_tren_anh": t, "so_luong": q, "don_vi": dv, "don_gia": g, "thanh_tien": q * g} for m, t, q, dv, g in dong]}
    return xu_ly.xu_ly_nut(f"dung:{ma}")


def _ton(ma):
    return ton_kho.doc_ton_kho(date(2022, 7, 4)).set_index("ma_nl")["ton_hien_tai"][ma]


HD04 = [("NL01", "Bột mì số 11", 25, "kg", 21000), ("NL05", "Muối", 1, "kg", 8000),
        ("NL03", "Men nở khô", 1, "gói", 75000), ("NL09", "Hạt ngũ cốc trộn", 1, "kg", 85000)]


def test_anh_hd04_giao_thieu_bot(quan):
    """Đúng ảnh hd04 trong bộ mẫu: đặt 50 kg bột, giao 25 kg, quên đường."""
    bot, duong = _ton("NL01"), _ton("NL04")
    assert _dung(*HD04) == ""
    tin, nut = quan[-1]
    assert "Phú Hưng giao khác đơn đã đặt" in tin
    assert "Bột mì số 11: đặt 50 kg, giao 25 kg, thiếu 25 kg" in tin
    assert "Chưa thấy trên hóa đơn:\n• Đường cát trắng: 5 kg" in tin and "Không có trong đơn:\n• Muối: 1 kg" in tin
    assert _ton("NL01") == pytest.approx(bot - 25) and _ton("NL04") == pytest.approx(duong)
    ma = nut[0][0][1]
    assert "Đường cát trắng" in xu_ly.xu_ly_nut(ma)
    assert _ton("NL04") == pytest.approx(duong - 5)
    assert "đã xử lý rồi" in xu_ly.xu_ly_nut(ma)


def test_giao_du_dung_gia(quan):
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[(don["ma_don"] == "D20220703") & (don["ma_ncc"] == "NCC01")]
    truoc = _ton("NL01")
    ra = _dung(*[(r.ma_nl, r.ten_nl, r.so_luong, r.don_vi, r.don_gia) for r in don.itertuples()])
    assert "Phú Hưng giao đúng như đơn đã đặt" in ra
    assert _ton("NL01") == pytest.approx(truoc)


def test_giao_hai_chuyen_thi_cong_lai(quan):
    _dung(("NL01", "Bột", 25, "kg", 19950), ma="a")
    assert "thiếu 25 kg" in quan[-1][0]
    _dung(("NL01", "Bột", 25, "kg", 19950), ("NL03", "Men", 1, "gói", 71250), ma="b")
    assert "Bột mì số 11: đặt" not in quan[-1][0]


def test_khong_co_don_thi_khong_so(quan):
    assert "đơn đã đặt" not in _dung(("NL09", "Hạt", 2, "kg", 92000), ncc="NCC03")


def test_tin_nhan_moi_y_mot_dong(quan):
    """Tiền tuần, lịch giao, tổng kết ngày: không dồn nhiều nhà cung cấp hay nhiều món vào một dòng."""
    vong_21h.chay_vong()
    xu_ly.xu_ly_nut("duyet:" + luu_tru.doc_bang("DonDeXuat")["ma_don"].iloc[-1])
    tien, giao = xu_ly.xu_ly_chu("tiền tuần này"), xu_ly.xu_ly_chu("mai giao gì")
    assert "\n• Phú Hưng: " in tien and "\n• Bơ Sữa Minh Anh: " in tien and "▓" not in tien
    assert "\n• Bột mì số 11: 25 kg" in giao
    ten_ncc = ["Phú Hưng", "Minh Anh", "Cô Ba", "Đại Phát"]
    for dong in (tien + "\n" + giao).split("\n"):
        assert sum(t in dong for t in ten_ncc) <= 1, dong
