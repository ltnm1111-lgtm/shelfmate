"""Gộp đơn mới với hàng giao bù về cùng buổi, đơn vị đọc như người trong bếp, lời khuyên đổi theo tồn kho."""
from datetime import date, timedelta

import pytest

import cau_hinh
import don_vi
import luu_tru
import so_sach
from agents import lien_lac_ncc, thu_kho
from bot import xu_ly
from mo_phong import dong_ho, ton_kho
from test_giao_thieu import _dung, quan, so_trong_ram  # noqa: F401
from test_hai_ca import _don, _phieu

N4, N5 = date(2022, 7, 4), date(2022, 7, 5)


@pytest.mark.parametrize("x, dv, ten, kho, ra", [
    (8.7, "quả", "Trứng gà", True, "9 quả"), (0.3, "quả", "", True, "dưới 1 quả"), (0, "quả", "", True, "0 quả"), (30.0, "quả", "", False, "30 quả"),
    (10.93, "gói", "Men nở khô (gói 500g)", True, "10 gói 460 g"), (10.999, "gói", "Men nở khô (gói 500g)", True, "11 gói"), (0.5, "gói", "", True, "250 g"),
    (2.32, "hộp", "Sữa tươi không đường (hộp 1L)", True, "2 hộp 320 ml"), (12, "hộp", "", False, "12 hộp"),
    (256.66, "kg", "", True, "256,7 kg"), (256.66, "kg", "", False, "256,66 kg"), (1.24, "kg", "", True, "1,24 kg"), (100, "kg", "", True, "100 kg"), (-1.5, "gói", "", True, "-1 gói 250 g")])
def test_doc_so_luong(x, dv, ten, kho, ra):
    assert don_vi.luong(x, dv, ten, kho) == ra


def test_sua_so_le_trong_cau():
    assert don_vi.trong_cau("Tồn 8.7 quả, 7 ngày tới dùng 73,4 quả. Bột 12.5 kg") == "Tồn 9 quả, 7 ngày tới dùng 73 quả. Bột 12.5 kg"


def _minh_anh_vua_bu_vua_don_moi():
    """Đúng ca Mẫn gặp: chuyến 4/7 của Minh Anh thiếu, hẹn bù 5/7, mà tối 4/7 lại đặt thêm món của Minh Anh giao 5/7."""
    cu = _don("D20220703", "NCC02")
    r = cu.iloc[0]
    _dung(*_phieu("NCC02", {r.ma_nl: r.so_luong * 0.5}), ncc="NCC02", ma="ma")
    xu_ly.xu_ly_nut("chot:D20220703.NCC02:bu")
    xu_ly.xu_ly_chu("chạy ngay")
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[~((don["ma_don"] == "D20220704") & (don["ma_ncc"] == "NCC02"))]
    moi = cu.iloc[:2].assign(ma_don="D20220704", ngay_lap=str(N4), ngay_giao=str(N5), so_luong=[4.0, 30.0], trang_thai="cho_duyet")
    moi["thanh_tien"] = moi["so_luong"] * moi["don_gia"]
    import pandas as pd
    luu_tru.ghi_bang("DonDeXuat", pd.concat([don, moi], ignore_index=True))
    return r


def test_gop_don_moi_va_giao_bu(quan):
    r = _minh_anh_vua_bu_vua_don_moi()
    bu = r.so_luong * 0.5
    c = next(c for c in so_sach.gom_chuyen(so_sach.hanh_trinh(N4)) if c["ma_ncc"] == "NCC02" and c["ngay_giao"] == N5)
    assert len(c["cac"]) == 2 and c["cho_duyet"] and len(c["dong"]) == 2
    d = next(d for d in c["dong"] if d["ma_nl"] == r.ma_nl)
    assert (d["moi"], d["bu"], d["tong"]) == (4.0, bu, 4.0 + bu)
    tin, _ = xu_ly.dinh_dang_don("D20220704")
    so = xu_ly._so
    assert "Cùng chuyến còn giao bù" in tin and f"cả chuyến <b>{so(4 + bu)} {r.don_vi}</b>" in tin
    mai = xu_ly.xu_ly_chu("mai giao gì")
    assert f"{r.ten_nl}: {so(4 + bu)} {r.don_vi} (đơn mới 4, bù {so(bu)})" in mai and mai.count("Minh Anh") == 1


def test_sang_hom_sau_mot_dong_mot_phieu(quan, monkeypatch):
    r = _minh_anh_vua_bu_vua_don_moi()
    don = luu_tru.doc_bang("DonDeXuat")
    don.loc[don["trang_thai"] == "cho_duyet", "trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    tin = []
    monkeypatch.setattr(dong_ho.vong_21h, "gui", lambda t, *a, **k: tin.append(t))
    assert dong_ho.sang_ngay_moi() == ""
    assert tin[0].count("Minh Anh") == 1 and "trong đó 1 món có phần giao bù" in tin[0]
    b = _don("D20220704", "NCC02").iloc[1]
    ra = _dung((r.ma_nl, r.ten_nl, 4 + r.so_luong * 0.5, r.don_vi, int(r.don_gia)), (b.ma_nl, b.ten_nl, 30.0, b.don_vi, int(b.don_gia)), ncc="NCC02", ma="mb") or quan[-1][0]
    assert "giao đúng như đơn" in ra                     # một phiếu gộp cả hai phần vẫn khớp
    c = next(c for c in so_sach.gom_chuyen(so_sach.hanh_trinh(N5)) if c["ma_ncc"] == "NCC02" and c["ngay_giao"] == N5)
    assert all(d["nhan"] == pytest.approx(d["tong"]) for d in c["dong"])


def test_tin_dat_hang_nhac_phan_bu():
    d = {"ten_nl": "Bơ lạt", "so_luong": 4, "don_vi": "kg", "ngay_giao": "2022-07-05"}
    assert "bù" not in lien_lac_ncc.soan_tin("NCC02", [d])
    tin = lien_lac_ncc.soan_tin("NCC02", [d], [{**d, "so_luong": 3}])
    assert "- Bơ lạt: 4 kg\nGiao chung chuyến với phần bù đã hẹn:\n- Bơ lạt: 3 kg (bù)" in tin


def _khuyen(monkeypatch, loai, ma_nl, ngay_ton, chenh, han=60, gio={}):
    """Kho chỉ còn đủ `ngay_ton` ngày món này, đang lệch `chenh` ngày dùng."""
    from agents import du_bao, mua_hang
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    can = mua_hang._nhu_cau_theo_nl(du_bao.du_bao(N4), luu_tru.doc_bang("DinhLuong"), nl)[ma_nl]
    tb = sum(v[0] for v in can.values()) / len(can)
    ton = ton_kho.doc_ton_kho(N4).copy()
    ton.loc[ton["ma_nl"] == ma_nl, ["ton_hien_tai", "dang_ve", "lo"]] = [tb * ngay_ton, 0.0, f"{N4 + timedelta(days=han)}:{tb * ngay_ton:.6g}"]
    monkeypatch.setattr(ton_kho, "doc_ton_kho", lambda ngay: ton)
    q = tb * chenh
    d = {"ma_nl": ma_nl, "ten_nl": nl.at[ma_nl, "ten_nl"], "don_vi": nl.at[ma_nl, "don_vi_mua"], "loai": loai, "dat": q * 2, "nhan": q if loai == "thieu" else q * 3}
    return thu_kho.khuyen_chot({"ma_don": "D20220703", "ma_ncc": "NCC01", "lech": [d], "vang": [], "ngoai": []})[loai]


@pytest.mark.parametrize("loai, ton, chenh, han, nen, vi", [
    ("thieu", 1, 1, 60, "bu", "tối nay cũng phải đặt lại"), ("thieu", 6, 1, 60, "khoi", "chưa tới lúc phải đặt lại"),
    ("du", 6, 1, 60, "giu", "vẫn còn hạn"), ("du", 25, 10, 60, "tra", "trong kho"), ("du", 6, 3, 1, "tra", "hết hạn trước khi dùng kịp")])
def test_loi_khuyen_doi_theo_ton_kho(quan, monkeypatch, loai, ton, chenh, han, nen, vi):
    ra = _khuyen(monkeypatch, loai, "NL01", ton, chenh, han)
    assert ra[0] == nen and vi in ra[1]


def test_hang_bu_van_thieu_thi_chot_mot_lan(quan):
    """Phiếu gộp đơn mới với hàng bù mà phần bù vẫn thiếu: chọn xong một lần là hết việc, không báo "chưa chốt" nữa."""
    r = _minh_anh_vua_bu_vua_don_moi()
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[~((don["ma_don"] == "D20220704") & (don["ma_nl"] == r.ma_nl))]          # món đang bù không nằm trong đơn mới
    don.loc[don["trang_thai"] == "cho_duyet", "trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    assert dong_ho.sang_ngay_moi() == ""
    b = _don("D20220704", "NCC02").iloc[0]
    _dung((r.ma_nl, r.ten_nl, r.so_luong * 0.25, r.don_vi, int(r.don_gia)), (b.ma_nl, b.ten_nl, 30.0, b.don_vi, int(b.don_gia)), ncc="NCC02", ma="mb")
    chua = lambda: [h["ma_don"] for h in dong_ho.chuyen_hang(N5) if h["co_hd"] and h["lech"] and not h["da_bao"]]
    assert chua() == ["D20220703-bu"]
    xu_ly.xu_ly_nut("chot:D20220704.NCC02:bu")
    assert chua() == []
    assert "giao bù" in next(h for h in so_sach.hanh_trinh(N5) if h["ma_don"] == "D20220703-bu")["chot"]
