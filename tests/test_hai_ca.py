"""Một ngày hai ca: sáng nhận hàng, sửa kho, chốt phần giao sai; 21h mới chốt số bán và lập đơn."""
from datetime import date

import pytest

import cau_hinh
import luu_tru
import so_sach
from agents import kiem_soat
from bot import xu_ly
from mo_phong import dong_ho, ton_kho
from test_giao_thieu import _dung, quan, so_trong_ram  # noqa: F401

N4, N5 = date(2022, 7, 4), date(2022, 7, 5)


def _ton(ngay=N4, cot="ton_hien_tai"):
    return ton_kho.doc_ton_kho(ngay).set_index("ma_nl")[cot]


def _don(ma, ncc=None):
    d = luu_tru.doc_bang("DonDeXuat")
    d = d[d["ma_don"] == ma]
    return d if ncc is None else d[d["ma_ncc"] == ncc]


def _phieu(ncc, doi=None, bo=()):
    """Phiếu giao đúng như đơn tối 3/7, trừ những món cho sẵn trong `doi`."""
    doi = doi or {}
    return [(r.ma_nl, r.ten_nl, float(doi.get(r.ma_nl, r.so_luong)), r.don_vi, int(r.don_gia)) for r in _don("D20220703", ncc).itertuples() if r.ma_nl not in bo]


def _nut(quan):
    return [ma for _, nut in quan for hang in nut or [] for _, ma in hang]


def test_sang_chi_nhan_hang_toi_moi_lap_don(quan):
    assert cau_hinh.hom_nay() == N4 and ton_kho.dang_ban_ngay(N4) and ton_kho.ngay_chot(N4) == date(2022, 7, 3)
    assert _don("D20220704").empty                                  # ban ngày chưa có đơn mới
    sang = _ton()
    assert ton_kho.tao_lai(N4).query("ngay == @N4")["da_dung"].sum() == 0
    assert "chưa tới tối" in dong_ho.sang_ngay_moi() and cau_hinh.hom_nay() == N4       # không nhảy cóc qua ca đêm
    xu_ly.xu_ly_chu("chạy ngay")
    assert not ton_kho.dang_ban_ngay(N4) and ton_kho.ngay_chot(N4) == N4
    assert (_don("D20220704")["trang_thai"] == "cho_duyet").all() and len(_don("D20220704"))
    assert _ton().sum() < sang.sum()                                # giờ mới trừ phần bán


def test_thu_don_sai_ban_ngay_khong_chot_ngay(quan):
    assert "ca ngày" in xu_ly.xu_ly_chu("thử đơn lỗi") and ton_kho.dang_ban_ngay(N4)


def _lech_1(quan):
    r = _don("D20220703", "NCC01").iloc[0]
    truoc = _ton()[r.ma_nl]
    _dung(*_phieu("NCC01", {r.ma_nl: r.so_luong * 0.5}))
    assert _ton()[r.ma_nl] == pytest.approx(truoc - r.so_luong * 0.5)       # kho ghi số nhận thật ngay, chưa cần chốt
    return r


def test_giao_bu_khong_dat_trung(quan):
    r = _lech_1(quan)
    ma = "chot:D20220703.NCC01"
    assert f"{ma}:bu" in _nut(quan) and f"{ma}:khoi" in _nut(quan)
    chi = kiem_soat._da_duyet_trong_tuan(N4, luu_tru.doc_bang("DonDeXuat"))
    xu_ly.xu_ly_nut(f"{ma}:bu")
    tin = luu_tru.doc_bang("TinNhanNCC").query("loai == 'bao_loi'")
    assert len(tin) == 1 and "giao bù giúp em sáng" in tin["noi_dung"].iloc[0] and "khỏi giao bù" not in tin["noi_dung"].iloc[0]
    bu = _don("D20220703-bu")
    assert len(bu) == 1 and bu["so_luong"].iloc[0] == pytest.approx(r.so_luong * 0.5)
    assert _ton(cot="dang_ve")[r.ma_nl] == pytest.approx(r.so_luong * 0.5)
    assert kiem_soat._da_duyet_trong_tuan(N4, luu_tru.doc_bang("DonDeXuat")) == chi       # không tính tiền hai lần
    assert "đã báo rồi" in xu_ly.xu_ly_nut(f"{ma}:bu") and len(_don("D20220703-bu")) == 1
    xu_ly.xu_ly_chu("chạy ngay")
    don = luu_tru.doc_bang("DonDeXuat")
    don.loc[don["ma_don"] == "D20220704", "trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    xu_ly.xu_ly_chu("sang ngày mai")
    h = next(h for h in so_sach.hanh_trinh(N5) if h["ma_don"] == "D20220703-bu")
    assert h["da_ve"] and h["giao_bu"] and h["dong"][0]["nhan"] == pytest.approx(r.so_luong * 0.5)


def test_khoi_bu(quan):
    _lech_1(quan)
    xu_ly.xu_ly_nut("chot:D20220703.NCC01:khoi")
    assert _don("D20220703-bu").empty
    assert "khỏi giao bù" in luu_tru.doc_bang("TinNhanNCC").query("loai == 'bao_loi'")["noi_dung"].iloc[0]


def test_thieu_va_du_phai_chot_ca_hai_moi_nhan(quan):
    d = _don("D20220703", "NCC01")
    a, b = d.iloc[0], d.iloc[1]
    goc = _ton()[b.ma_nl]
    _dung(*_phieu("NCC01", {a.ma_nl: a.so_luong * 0.5, b.ma_nl: b.so_luong * 1.5}))
    assert _ton()[b.ma_nl] == pytest.approx(goc + b.so_luong * 0.5)
    ma = "chot:D20220703.NCC01"
    bao = lambda: (lambda t: 0 if "loai" not in t else int((t["loai"] == "bao_loi").sum()))(luu_tru.doc_bang("TinNhanNCC"))
    xu_ly.xu_ly_nut(f"{ma}:khoi")
    assert bao() == 0
    no = so_sach.cong_no(N4)["mua"].sum()
    xu_ly.xu_ly_nut(f"{ma}:tra")
    assert bao() == 1 and "gửi trả" in luu_tru.doc_bang("TinNhanNCC").iloc[-1]["noi_dung"]
    assert _ton()[b.ma_nl] == pytest.approx(goc)                    # trả phần dư thì kho về đúng số đặt
    assert so_sach.tien_doi(N4) and so_sach.cong_no(N4)["mua"].sum() < no


def test_chot_lai_tu_so_sach(quan):
    _lech_1(quan)
    xu_ly._CHO_BAO.clear()                                          # web khởi động lại, tin cũ hết tác dụng
    h = next(h for h in so_sach.hanh_trinh(N4) if h["ma_ncc"] == "NCC01")
    assert h["lech"] and not h["da_bao"]
    quan.clear()
    xu_ly.chot_tu_so(h)
    assert "chot:D20220703.NCC01:bu" in _nut(quan)
    xu_ly.xu_ly_nut("chot:D20220703.NCC01:khoi")
    h = next(h for h in so_sach.hanh_trinh(N4) if h["ma_ncc"] == "NCC01")
    assert h["da_bao"] and "khỏi bù" in h["chot"]


def test_chay_lai_tu_dau_cat_so_cu(quan, monkeypatch, tmp_path):
    """Về tối 3/7 với sổ mới, sổ cũ còn nguyên trong so_da_luu, gửi lại đúng phiếu cũ vẫn ghi kho được."""
    monkeypatch.setattr(cau_hinh, "THU_MUC_GOC", tmp_path)
    monkeypatch.setattr(cau_hinh, "FILE_EXCEL", cau_hinh.FILE_EXCEL)            # trả lại sau test
    cu = len(_don("D20220703"))
    xu_ly._DA_XAC_NHAN["phieu"] = True
    assert cu and dong_ho.chay_lai() == ""
    assert cau_hinh.hom_nay() == ton_kho.MOC and _don("D20220703").empty and not xu_ly._DA_XAC_NHAN
    assert cau_hinh.FILE_EXCEL != cau_hinh.FILE_EXCEL_GOC                       # không bao giờ ghi vào sổ gốc
    luu, = (tmp_path / "so_da_luu").glob("*.xlsx")
    assert luu.name.startswith("so_ngay_04-07")
    monkeypatch.setattr(cau_hinh, "DANG_DEMO", False)
    assert "--demo" in dong_ho.chay_lai()
