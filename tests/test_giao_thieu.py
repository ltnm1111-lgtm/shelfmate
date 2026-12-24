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


HD05 = [("NL02", "Bơ lạt", 5, "kg", 210000), ("NL06", "Trứng gà", 30, "quả", 3200),
        ("NL07", "Sữa tươi không đường", 12, "hộp", 32000), ("NL08", "Sô-cô-la thanh", 1, "kg", 190000)]


def test_anh_hd05_giao_thieu_bo(quan):
    """Đúng ảnh hd05 trong bộ mẫu, dùng để demo: Minh Anh giao thiếu bơ và sô-cô-la, trứng sữa đủ."""
    bo = _ton("NL02")
    ra = _dung(*HD05, ncc="NCC02") or quan[-1][0]
    assert "Bơ Sữa Minh Anh giao khác đơn đã đặt" in ra
    assert "Bơ lạt: đặt 6 kg, giao 5 kg, thiếu 1 kg" in ra and "Sô-cô-la thanh: đặt 4 kg, giao 1 kg, thiếu 3 kg" in ra
    assert "Trứng gà: đặt" not in ra
    assert _ton("NL02") == pytest.approx(bo - 1)


def test_quen_mon_va_giao_mon_la(quan):
    bot, duong = _ton("NL01"), _ton("NL04")
    assert _dung(("NL01", "Bột", 250, "kg", 21000), ("NL03", "Men", 10, "gói", 71250), ("NL05", "Muối", 5, "kg", 7600),
                 ("NL09", "Hạt", 3, "kg", 80750), ("NL02", "Bơ", 1, "kg", 210000)) == ""
    tin, nut = quan[-1]
    assert "Bột mì số 11: đặt 275 kg, giao 250 kg, thiếu 25 kg" in tin
    assert "Chưa thấy trên hóa đơn:\n• Đường cát trắng: 10 kg" in tin and "Không có trong đơn:\n• Bơ lạt: 1 kg" in tin
    assert _ton("NL01") == pytest.approx(bot - 25) and _ton("NL04") == pytest.approx(duong)
    ma = nut[0][0][1]
    assert "Đường cát trắng" in xu_ly.xu_ly_nut(ma)
    assert _ton("NL04") == pytest.approx(duong - 10)
    assert "đã xử lý rồi" in xu_ly.xu_ly_nut(ma)


def test_giao_du_dung_gia(quan):
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[(don["ma_don"] == "D20220703") & (don["ma_ncc"] == "NCC01")]
    truoc = _ton("NL01")
    ra = _dung(*[(r.ma_nl, r.ten_nl, r.so_luong, r.don_vi, r.don_gia) for r in don.itertuples()])
    assert "Phú Hưng giao đúng như đơn đã đặt" in ra
    assert _ton("NL01") == pytest.approx(truoc)


def test_giao_hai_chuyen_thi_cong_lai(quan):
    _dung(("NL01", "Bột", 200, "kg", 19950), ma="a")
    assert "thiếu 75 kg" in quan[-1][0]
    _dung(("NL01", "Bột", 75, "kg", 19950), ("NL03", "Men", 1, "gói", 71250), ma="b")
    assert "Bột mì số 11: đặt" not in quan[-1][0]


def test_khong_co_don_thi_khong_so(quan):
    assert "đơn đã đặt" not in _dung(("NL09", "Hạt", 2, "kg", 92000), ncc="NCC03")


def test_tin_nhan_moi_y_mot_dong(quan, monkeypatch):
    """Tiền tuần, lịch giao, tổng kết ngày: không dồn nhiều nhà cung cấp hay nhiều món vào một dòng."""
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-03")          # tối gom đơn: cả 3 nhà cung cấp
    tien, giao = xu_ly.xu_ly_chu("tiền tuần này"), xu_ly.xu_ly_chu("mai giao gì")
    assert "\n• Phú Hưng: " in tien and "\n• Bơ Sữa Minh Anh: " in tien and "▓" not in tien
    assert "\n• Bột mì số 11: 275 kg" in giao
    ten_ncc = ["Phú Hưng", "Minh Anh", "Cô Ba", "Đại Phát"]
    for dong in (tien + "\n" + giao).split("\n"):
        assert sum(t in dong for t in ten_ncc) <= 1, dong
