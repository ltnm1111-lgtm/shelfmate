"""Kiểm tra mọi agent vẫn giữ đúng GIAO KÈO (tên hàm, tên cột/trường).
Chạy: python -m pytest tests -q     (mỗi PR phải qua file này)
Mỗi bạn viết thêm test riêng: tests/test_<ten_agent>.py
"""
from datetime import date

import pandas as pd
import pytest

from agents import du_bao, kiem_soat, lien_lac_ncc, mua_hang, thu_kho
import cau_hinh
import luu_tru



@pytest.fixture(autouse=True)
def ai_gia(monkeypatch):
    """Chỉ kiểm giao kèo, không tốn lượt AI ("anh-gia" không phải ảnh thật)."""
    monkeypatch.setattr(cau_hinh, "AI_GIA", True)


NGAY = date(2022, 7, 3)
COT_DON = {"ma_nl", "ten_nl", "ma_ncc", "so_luong", "don_vi", "don_gia",
           "thanh_tien", "ngay_giao", "ly_do"}


def test_du_bao():
    db = du_bao.du_bao(date(2022, 7, 4), so_ngay=7)
    assert list(db.columns) == ["ngay", "ma_mon", "du_bao", "do_lech"]
    assert db["ngay"].nunique() == 7 and (db["du_bao"] >= 0).all()


def test_mua_hang_va_kiem_soat():
    db = du_bao.du_bao(date(2022, 7, 4))
    ton = luu_tru.doc_bang("TonKhoBanDau")[["ma_nl", "ton_hien_tai", "dang_ve"]]
    ton = ton.assign(ton_hien_tai=0.0)   # hết sạch kho → chắc chắn phải đặt
    don = mua_hang.lap_don(db, ton, NGAY)
    assert don and all(COT_DON <= set(d) for d in don)
    assert all(d["so_luong"] > 0 for d in don)
    da_soat = kiem_soat.soat(don)
    assert len(da_soat) == len(don)
    assert all(d["muc"] in ("on", "canh_bao", "chan") and "ly_do_soat" in d for d in da_soat)


def test_lien_lac_ncc():
    tin = lien_lac_ncc.soan_tin("NCC01", [{"ten_nl": "Bột mì", "so_luong": 25,
                                           "don_vi": "kg", "ngay_giao": "2022-07-04"}])
    assert "Bột mì" in tin
    assert lien_lac_ncc.phan_loai("Ok chị, mai em giao")["loai"] in lien_lac_ncc.LOAI


def test_thu_kho():
    kq = thu_kho.doc_anh(b"anh-gia")
    assert {"ma_ncc", "ngay", "dong", "tong_tien", "do_tin_cay"} <= set(kq)
    assert all({"ma_nl", "ten_tren_anh", "so_luong", "don_vi", "don_gia"} <= set(d)
               for d in kq["dong"])
