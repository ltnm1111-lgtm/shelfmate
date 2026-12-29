"""Test cho agent Liên lạc NCC.  Chạy: python -m pytest tests -q

Test 1 và 2 gọi AI thật → không có khóa AI thì tự bỏ qua (skip).
Test 3 chạy bằng dữ liệu giả, không AI, không Telegram.
"""
import pandas as pd
import pytest

import cau_hinh
import luu_tru
import thong_bao
from agents import lien_lac_ncc as ll

# Nhãn KichBanNCC -> 8 loại của GIAO_KEO
QUY_DOI = {"giao_tre": "doi_ngay_giao", "duoi_toi_thieu": "tu_choi",
           "doi_quy_cach": "hoi_lai", "uu_dai": "khac"}

# 10 tin "lạ" kiểu Zalo: (tin, loại đúng)
TIN_LA = [
    ("bo het r c oi", "het_hang"),
    ("sua len 34k nha c", "tang_gia"),
    ("mai xe hu mot moi giao dc", "doi_ngay_giao"),
    ("dc c, sang mai e qua", "xac_nhan"),
    ("bot mi e chi con 20kg thoi nha c", "giao_thieu"),
    ("don nho wa e ko giao dc dau c", "tu_choi"),
    ("c lay bo 5kg hay 1kg z a", "hoi_lai"),
    ("tuan nay nha e co khuyen mai trung nha c", "khac"),
    ("duong cat hom nay khong con nua chi", "het_hang"),
    ("dau an tang gia roi chi, gio 52k/chai", "tang_gia"),
]


def _can_ai():
    if cau_hinh.AI_GIA:
        pytest.skip("Chưa có khóa AI (hoặc AI_GIA=1) → bỏ qua test gọi AI thật")


def test_1_kich_ban_mau():
    _can_ai()
    try:
        df = luu_tru.doc_bang("KichBanNCC")
    except Exception as loi:
        pytest.skip(f"Không đọc được KichBanNCC: {loi}")
    dung = tong = 0
    for r in df.to_dict("records"):
        nhan = str(r["phan_loai_dung"]).strip()
        if nhan == "khong_tra_loi":
            continue
        mong = QUY_DOI.get(nhan, nhan)
        got = ll.phan_loai(str(r["tin_nhan_ncc"]))["loai"]
        if got == "giao_thieu" and "chỉ còn" in str(r["tin_nhan_ncc"]):      # bảng Excel có trước loại giao_thieu, còn ghi "het_hang"; TIN_LA bên dưới đã ghi đúng
            mong = got
        tong += 1
        dung += got == mong
        print(f"  [{'ĐÚNG' if got == mong else 'SAI '}] {r['tin_nhan_ncc']!r}: đoán {got}, đúng {mong}")
    print(f"Kịch bản mẫu: {dung}/{tong}")
    assert tong > 0 and dung >= tong - 1, f"Chỉ đúng {dung}/{tong} (mục tiêu {tong}/{tong})"


def test_2_tin_la():
    _can_ai()
    dung = 0
    for tin, mong in TIN_LA:
        got = ll.phan_loai(tin)["loai"]
        dung += got == mong
        print(f"  [{'ĐÚNG' if got == mong else 'SAI '}] {tin!r}: đoán {got}, đúng {mong}")
    print(f"Tin lạ: {dung}/{len(TIN_LA)}")
    assert dung >= 8, f"Chỉ đúng {dung}/10 (cần ≥ 8)"


# ------------------------------------------------------------------ Test 3: dữ liệu giả
@pytest.fixture
def gia(monkeypatch):
    bang = {
        "NhaCungCap": pd.DataFrame([
            {"ma_ncc": "NCC02", "ten_ncc": "Bơ Sữa Minh Anh (tên giả)"},
            {"ma_ncc": "NCC03", "ten_ncc": "Tổng hợp Đại Phát (tên giả)"}]),
        "BangGia": pd.DataFrame([
            {"ma_ncc": "NCC02", "ma_nl": "NL02", "ten_nl": "Bơ lạt", "don_vi_mua": "kg",
             "don_gia_vnd": 210000, "so_luong_dat_toi_thieu": 1},
            {"ma_ncc": "NCC03", "ma_nl": "NL02", "ten_nl": "Bơ lạt", "don_vi_mua": "kg",
             "don_gia_vnd": 225000, "so_luong_dat_toi_thieu": 1}]),
        "DonDeXuat": pd.DataFrame([
            {"ma_don": "D20220703", "ngay_lap": "2022-07-03", "ma_nl": "NL02", "ten_nl": "Bơ lạt",
             "ma_ncc": "NCC02", "so_luong": 5, "don_vi": "kg", "don_gia": 210000,
             "thanh_tien": 1050000, "ngay_giao": "2022-07-04", "ly_do": "", "muc": "on",
             "ly_do_soat": "", "trang_thai": "da_gui"}]),
    }
    ghi = {"gui": [], "them": []}
    monkeypatch.setattr(luu_tru, "doc_bang", lambda ten: bang[ten].copy())
    monkeypatch.setattr(luu_tru, "them_dong", lambda ten, dong: ghi["them"].append((ten, dong)))
    monkeypatch.setattr(luu_tru, "ghi_nhat_ky", lambda *a, **k: None)
    monkeypatch.setattr(thong_bao, "gui", lambda tin, nut=None, chat_id=None: ghi["gui"].append((tin, nut)))

    def dat_loai(loai, chi_tiet=None):
        monkeypatch.setattr(ll, "phan_loai", lambda tin: {"loai": loai, "chi_tiet": chi_tiet or {}})
    ghi["dat_loai"] = dat_loai
    return ghi


def _ma_nut(nut):
    return [ma for hang in (nut or []) for _, ma in hang]


def test_3_het_hang(gia):
    gia["dat_loai"]("het_hang", {"mat_hang": "bơ lạt"})
    kq = ll.xu_ly_tra_loi("D20220703", "NCC02", "Bơ lạt hết rồi chị ơi")
    assert len(gia["gui"]) == 1
    tin, nut = gia["gui"][0]
    ma = _ma_nut(nut)
    assert "doi_ncc:D20220703:NL02:NCC03" in ma
    assert "giu:D20220703:NL02:het_hang" in ma
    assert "Đại Phát" in tin and "7%" in tin
    for cam in ("NL0", "NCC0", "D2022", "(tên giả)"):
        assert cam not in tin
    for _, m in [(c, m) for h in nut for c, m in h]:
        assert len(m) <= 64
    assert kq["da_bao_chu_quan"] is True and kq["mon_anh_huong"] == ["NL02"]


def test_3_xac_nhan(gia):
    gia["dat_loai"]("xac_nhan")
    ll.xu_ly_tra_loi("D20220703", "NCC02", "ok mai e giao")
    assert len(gia["gui"]) == 1
    tin, nut = gia["gui"][0]
    assert not nut
    assert "xác nhận" in tin and "04/07" in tin
    for cam in ("NL0", "NCC0", "D2022", "(tên giả)"):
        assert cam not in tin


def test_3_tang_gia(gia):
    gia["dat_loai"]("tang_gia", {"mat_hang": "bơ", "gia_moi": 240000})
    ll.xu_ly_tra_loi("D20220703", "NCC02", "bơ lên 240k nha c")
    tin, nut = gia["gui"][0]
    ma = _ma_nut(nut)
    assert "doi_ncc:D20220703:NL02:NCC03" in ma       # 225k rẻ hơn giá mới 240k
    assert "giu:D20220703:NL02:tang_gia" in ma
    assert "+14%" in tin                               # 240/210


def test_3_tang_gia_khong_re_hon(gia):
    gia["dat_loai"]("tang_gia", {"mat_hang": "bơ", "gia_moi": 220000})
    ll.xu_ly_tra_loi("D20220703", "NCC02", "bơ lên 220k")
    _, nut = gia["gui"][0]
    assert _ma_nut(nut) == ["giu:D20220703:NL02:tang_gia"]   # 225k không rẻ hơn 220k


def test_3_tu_tim_don(gia):
    gia["dat_loai"]("xac_nhan")
    kq = ll.xu_ly_tra_loi(None, "NCC02", "ok")
    assert kq["ma_don"] == "D20220703"


def test_3_ghi_so(gia):
    gia["dat_loai"]("het_hang", {"mat_hang": "bơ"})
    ll.xu_ly_tra_loi(None, "NCC02", "bơ hết r")
    dong = [d for ten, d in gia["them"] if ten == "TinNhanNCC"]
    assert len(dong) == 1 and dong[0]["chieu"] == "den" and dong[0]["loai"] == "het_hang"


def test_3_khong_co_don(gia):
    gia["dat_loai"]("het_hang", {"mat_hang": "bơ"})
    kq = ll.xu_ly_tra_loi(None, "NCC03", "bơ hết r")        # NCC03 chưa có đơn đã gửi
    tin, nut = gia["gui"][0]
    assert not nut and "nhắn" in tin and kq["ma_don"] is None


def test_3_gui_loi_khong_sap(gia, monkeypatch):
    gia["dat_loai"]("xac_nhan")
    def hong(*a, **k):
        raise RuntimeError("Telegram hỏng")
    monkeypatch.setattr(thong_bao, "gui", hong)
    assert ll.xu_ly_tra_loi("D20220703", "NCC02", "ok")["da_bao_chu_quan"] is False


def test_soan_tin(gia):
    dong = [{"ten_nl": "Bơ lạt", "so_luong": 5.0, "don_vi": "kg", "ngay_giao": "2022-07-04"},
            {"ten_nl": "Sô-cô-la thanh", "so_luong": 0.5, "don_vi": "kg", "ngay_giao": "2022-07-04"}]
    tin = ll.soan_tin("NCC02", dong)
    assert "Chào Minh Anh" in tin and "sáng 04/07" in tin
    assert "- Bơ lạt: 5 kg" in tin and "- Sô-cô-la thanh: 0,5 kg" in tin
    assert "NCC0" not in tin and "2022-07-04" not in tin


def test_tu_khoa_va_chuan_hoa():
    assert ll._tu_khoa("bo het roi c oi")["loai"] == "het_hang"
    assert ll._tu_khoa("sữa lên 34k nha")["chi_tiet"]["gia_moi"] == 34000
    assert ll._tu_khoa("ok")["loai"] == "xac_nhan"
    assert ll._tu_khoa("ok nhưng đổi sang thứ 5 nha") is None
    assert ll._chuan_hoa({"loai": "bậy bạ"})["loai"] == "khac"
    assert ll._chuan_hoa({"loai": "tang_gia", "chi_tiet": {"gia_moi": "34k"}})["chi_tiet"]["gia_moi"] == 34000
