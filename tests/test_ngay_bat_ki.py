"""Demo một ngày bất kì: dựng sổ, phiếu giao, file số bán đều khớp nhau."""
import shutil
from datetime import date, timedelta

import pandas as pd
import pytest

import cau_hinh
import luu_tru
import so_sach
import thong_bao
from agents import thu_kho
from bot import xu_ly
from mo_phong import dong_ho, ngay_bat_ki as nb, ton_kho


@pytest.fixture
def quan(monkeypatch, tmp_path):
    sao = tmp_path / "quan.xlsx"
    shutil.copyfile(cau_hinh.FILE_EXCEL_GOC, sao)
    monkeypatch.setattr(cau_hinh, "FILE_EXCEL", sao)
    monkeypatch.setattr(cau_hinh, "DANG_DEMO", True)
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-03")
    monkeypatch.setattr(cau_hinh, "THU_MUC_GOC", tmp_path)               # sổ cũ cất vào đây, không đụng so_da_luu thật
    (tmp_path / "du_lieu").mkdir()
    tin = []
    monkeypatch.setattr(dong_ho.vong_21h, "gui", lambda t, *a, **k: tin.append(t))
    monkeypatch.setattr(thong_bao, "HOP_THU", [])
    return tin


def test_quy_ngay():
    assert nb.quy_ngay(date(2022, 8, 18)) == (date(2022, 8, 18), "")
    assert nb.quy_ngay(date(2022, 7, 3)) == (date(2022, 7, 3), "") and nb.quy_ngay(date(2026, 7, 3))[0] == date(2022, 7, 3)
    d, vi = nb.quy_ngay(date(2026, 12, 30))                              # ngày demo thật: mượn ngày cùng thứ
    assert d.weekday() == 2 and nb.NGAY_DAU <= d <= dong_ho.NGAY_CUOI and "mượn" in vi
    assert nb.quy_ngay(date(2025, 8, 9))[0] == date(2022, 8, 9)          # trùng ngày tháng thì lấy đúng ngày đó
    assert nb.quy_ngay(date(2022, 3, 1))[0] >= nb.NGAY_DAU
    assert nb.ngay_nghi() == {date(2022, 9, 1), date(2022, 9, 19)}
    assert nb.quy_ngay(date(2026, 9, 1))[0] not in nb.ngay_nghi()


def test_chon_3_7_thi_mo_dung_toi_3_7(quan):
    """Lỗi đã gặp: chọn 3/7 mà app bắt mượn 4/9."""
    assert nb.toi_mo(date(2022, 7, 3)) == nb.toi_mo(date(2022, 7, 4)) == date(2022, 7, 3) and nb.toi_mo(date(2022, 8, 18)) == date(2022, 8, 17)
    assert nb.dung_toi(date(2022, 7, 3)) == "" and cau_hinh.hom_nay() == date(2022, 7, 3)
    don = luu_tru.doc_bang("DonDeXuat")
    assert set(don["ma_don"]) == {"D20220703"} and "cho_duyet" in set(don["trang_thai"])


def test_mo_ngay_9_7_di_tron_vong(quan):
    d = date(2022, 7, 12)                                                # 12/7 không có chuyến nào về: vẫn phải demo được
    assert nb.dung_toi(d) == "" and cau_hinh.hom_nay() == d - timedelta(days=1)
    no = so_sach.cong_no(date(2022, 7, 10))["no"]
    assert (no < 1).all() and len(luu_tru.doc_bang("ThanhToanNCC")) >= 2  # Chủ nhật 10/7 đã trả hết nợ
    don = luu_tru.doc_bang("DonDeXuat")
    don.loc[don["trang_thai"] == "cho_duyet", "trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    assert dong_ho.sang_ngay_moi() == ""
    if not dong_ho.chuyen_hang(d):
        p = nb.noi_dung(d)
        assert len(p) == 1 and len(p[0]["dong"]) == 1
        ten = luu_tru.doc_bang("NguyenLieu").set_index("ten_nl")["ma_nl"]
        phieu = {"ma_ncc": p[0]["ma_ncc"], "ngay": str(d), "dong": [{"ma_nl": ten[t], "ten_tren_anh": t, "so_luong": q, "don_vi": dv, "don_gia": g, "thanh_tien": q * g} for t, q, dv, g in p[0]["dong"]]}
        assert thu_kho.so_voi_don(phieu) == {}                           # không bắt lỗi thiếu hàng của chuyến hôm trước


def test_phieu_khop_don_va_file_ban_khop_so(quan):
    assert nb.dung_toi(nb.NGAY_DAU) == ""
    don = luu_tru.doc_bang("DonDeXuat")
    don["trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    assert dong_ho.sang_ngay_moi() == ""
    dat = {(r.ma_ncc, r.ten_nl): float(r.so_luong) for r in don.itertuples()}
    doc = lambda k: {(p["ma_ncc"], "Bột mì số 11" if t.startswith("Bột") else t): q for p in nb.noi_dung(nb.NGAY_DAU, k) for t, q, _, _ in p["dong"]}
    assert doc("dung") == dat
    thieu, du = doc("thieu"), doc("du")
    assert sum(thieu.get(k, 0) < v for k, v in dat.items()) == 1 and not any(thieu.get(k, 0) > v for k, v in dat.items())
    assert sum(du[k] > v for k, v in dat.items()) == 1 and not any(du[k] < v for k, v in dat.items())
    kq = so_sach.doc_file_ban("ban.xlsx", nb.file_ban(nb.NGAY_DAU))
    b = pd.read_excel(cau_hinh.FILE_EXCEL_GOC, sheet_name="BanHang")
    that = int(b[pd.to_datetime(b["ngay"]).dt.date == nb.NGAY_DAU]["so_luong"].sum())
    assert not kq["la"] and sum(kq["ngay"][nb.NGAY_DAU].values()) == that
    assert nb.file_ban(date(2022, 9, 1)) is None


def test_ai_nghen_thi_phieu_sau_khong_cho_lai(monkeypatch):
    """Model vừa nghẽn thì đổi model ngay, và phiếu kế tiếp không gọi lại nó."""
    import goi_ai
    for k, v in {"AI_GIA": False, "AI_NHO": False, "GEMINI_API_KEY": "x", "MISTRAL_API_KEY": "", "GROQ_API_KEY": "", "OPENROUTER_API_KEY": "", "GEMINI_MODELS": ["flash", "flash-lite"]}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(goi_ai, "_NGHI", {})
    goi = []

    def gia(_c, _a, _m, _t, model):
        goi.append(model)
        if model == "flash":
            raise RuntimeError("504 DEADLINE_EXCEEDED")
        return "{}"
    monkeypatch.setattr(goi_ai, "_gemini", gia)
    goi_ai.doc_anh(b"1", "x")
    goi_ai.doc_anh(b"2", "x")
    assert goi == ["flash", "flash-lite", "flash-lite"]


def test_dong_ke_trong_tren_phieu_khong_bi_coi_la_mo(monkeypatch):
    """AI chép cả dòng kẻ trống. Trước đây app báo ảnh mờ dù đọc đúng hết."""
    hang = {"ten_tren_anh": "Bơ lạt", "so_luong": "16", "don_vi": "kg", "don_gia": "210.000", "thanh_tien": "3.360.000"}
    rong = dict.fromkeys(hang, "")
    phieu = {"ten_ncc": "BƠ SỮA MINH ANH", "ngay": "2022-08-18", "dong": [hang, rong, dict.fromkeys(hang)], "tong_tien": "3.360.000", "doc_ro": True}
    monkeypatch.setattr(thu_kho, "ai_doc_anh", lambda *a, **k: phieu)
    kq = thu_kho.doc_anh(b"x")
    assert len(kq["dong"]) == 1 and kq["do_tin_cay"] == 1.0
    phieu["dong"][1] = {**rong, "ten_tren_anh": "Trứng gà"}              # đọc được tên mà mất số thì vẫn phải hỏi lại
    assert thu_kho.doc_anh(b"x")["do_tin_cay"] <= 0.6
    phieu["dong"][1], phieu["tong_tien"] = rong, "3.552.000"             # sót cả dòng thì tổng tiền lệch, cũng phải hỏi lại
    assert thu_kho.doc_anh(b"x")["do_tin_cay"] <= 0.6


def test_mo_khung_chat_khi_tin_cu_da_mat_thi_nhan_lai_don(monkeypatch):
    import streamlit as st
    monkeypatch.syspath_prepend(str(cau_hinh.THU_MUC_GOC / "dashboard"))
    import chung
    import trang_chu_quan
    monkeypatch.setattr(thong_bao, "HOP_THU", [])
    monkeypatch.setattr(st, "session_state", {})
    monkeypatch.setattr(chung, "vai", lambda: "chu")
    nhan = lambda _c: thong_bao.vao_hop_thu("bot", "đơn", [[("Duyệt", "duyet:D1")]]) or ""
    monkeypatch.setattr(xu_ly, "xu_ly_chu", nhan)
    trang_chu_quan._mo_chat_duyet()
    trang_chu_quan._mo_chat_duyet()                                      # tin còn đó thì không nhắn lần hai
    assert len(thong_bao.HOP_THU) == 1 and st.session_state["chat_dang_mo"]
    monkeypatch.setattr(thong_bao, "HOP_THU", [])
    monkeypatch.setattr(chung, "vai", lambda: "nv")                      # nhân viên không được thấy đơn của chủ quán
    trang_chu_quan._mo_chat_duyet()
    assert thong_bao.HOP_THU == []


def test_hang_ngoai_don_khong_bi_ghep_vao_chuyen_hom_truoc(quan):
    """17/8: sáng 16/8 Cô Ba giao chả lụa rồi, sáng 17/8 giao trái cây. App từng báo thiếu chả lụa và khuyên đòi giao bù."""
    don = luu_tru.doc_bang("DonDeXuat").iloc[:0]
    dong = {"ma_don": "D20220704", "ngay_lap": "2022-07-04", "ma_nl": "NL10", "ten_nl": "Chả lụa", "ma_ncc": "NCC04", "so_luong": 1, "don_vi": "kg",
            "don_gia": 220000, "thanh_tien": 220000, "ngay_giao": "2022-07-05", "trang_thai": "da_gui"}
    luu_tru.ghi_bang("DonDeXuat", pd.concat([don, pd.DataFrame([dong])]))
    phieu = lambda ma, q: {"ma_ncc": "NCC04", "dong": [{"ma_nl": ma, "ten_tren_anh": ma, "so_luong": q, "don_vi": "kg", "don_gia": 1, "thanh_tien": q}]}
    cau_hinh.NGAY_GIA_LAP = "2022-07-06"
    assert thu_kho.so_voi_don(phieu("NL11", 0.5)) == {}
    assert thu_kho.so_voi_don(phieu("NL10", 0.5))["lech"][0]["loai"] == "thieu"          # phiếu của chuyến hôm qua gửi trễ thì vẫn so
    cau_hinh.NGAY_GIA_LAP = "2022-07-05"
    assert thu_kho.so_voi_don(phieu("NL11", 0.5))["vang"][0]["ma_nl"] == "NL10"          # đúng ngày giao mà đưa nhầm món thì vẫn phải báo
