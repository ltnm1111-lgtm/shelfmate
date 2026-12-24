"""Hóa đơn bấm Đúng thì tồn kho phải đổi, đúng một lần."""
import io
import json
import shutil
import zipfile
from datetime import date

import pytest

import cap_nhat
import cau_hinh
import luu_tru
from agents import thu_kho
from bot import xu_ly
from mo_phong import ton_kho


@pytest.fixture(autouse=True)
def excel_rieng(tmp_path, monkeypatch):
    sao = tmp_path / "a.xlsx"
    shutil.copyfile(cau_hinh.THU_MUC_GOC / "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx", sao)
    monkeypatch.setattr(cau_hinh, "FILE_EXCEL", sao)
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-03")


def _hd(*dong, ncc="NCC03", ngay="2026-12-04"):
    return {"ma_ncc": ncc, "ngay": ngay, "do_tin_cay": 1.0, "ghi_chu": "", "dong": [
        {"ma_nl": m, "ten_tren_anh": t, "so_luong": q, "don_vi": dv, "don_gia": g, "thanh_tien": q * g}
        for m, t, q, dv, g in dong]}


def _ton(ngay=date(2022, 7, 3)):
    return ton_kho.doc_ton_kho(ngay).set_index("ma_nl")["ton_hien_tai"]


def test_cong_kho_va_agent_thay_ngay():
    truoc = _ton()
    ra = thu_kho.nhap_kho(_hd(("NL07", "Sữa", 24, "hộp", 34500), ("NL09", "Hạt", 2, "kg", 92000)))
    assert ra["da_tinh_ton"] and not ra["chua_cong"]
    sau = _ton()
    assert sau["NL07"] == pytest.approx(truoc["NL07"] + 24)
    assert sau["NL09"] == pytest.approx(truoc["NL09"] + 2)
    assert sau["NL01"] == truoc["NL01"]


def test_don_vi_la_thi_khong_cong_bua():
    truoc = _ton()
    ra = thu_kho.nhap_kho(_hd(("NL01", "Bột mì", 2, "bao 25kg", 525000), ("NL07", "Sữa", 1, "thùng", 400000),
                              (None, "Khăn giấy", 1, "gói", 10000)))
    assert ra["chua_cong"] == ["Sữa", "Khăn giấy"]
    assert _ton()["NL01"] == pytest.approx(truoc["NL01"] + 50) and _ton()["NL07"] == truoc["NL07"]


def test_hoa_don_cua_hang_da_dat_khong_cong_hai_lan(monkeypatch):
    luu_tru.them_dong("DonDeXuat", {"ma_don": "D20220703", "ngay_lap": "2022-07-03", "ma_nl": "NL01", "ma_ncc": "NCC01",
        "so_luong": 100, "don_vi": "kg", "don_gia": 21000, "thanh_tien": 2100000, "ngay_giao": "2022-07-04", "trang_thai": "da_gui"})
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-04")
    nhu_dat = ton_kho.xem_ton(date(2022, 7, 4)).set_index("ma_nl")["ton_hien_tai"]["NL01"]
    thu_kho.nhap_kho(_hd(("NL01", "Bột mì", 80, "kg", 21000), ncc="NCC01"))       # giao thiếu 20 kg
    assert _ton(date(2022, 7, 4))["NL01"] == pytest.approx(nhu_dat - 20)
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-05")
    assert ton_kho.cap_nhat_ton_kho(date(2022, 7, 5)).thieu.ge(0).all()


def test_gui_lai_cung_hoa_don_khong_cong_hai_lan():
    hd = _hd(("NL02", "Bơ lạt", 1, "kg", 225000))
    xu_ly._CHO_XAC_NHAN.update(a=hd, b=dict(hd))
    truoc = _ton()["NL02"]
    dau = xu_ly.xu_ly_nut("dung:a")
    assert "Bơ lạt: +1 kg, kho còn 7,1 kg" in dau
    assert "không cộng lần nữa" in xu_ly.xu_ly_nut("dung:b")
    assert _ton()["NL02"] == pytest.approx(truoc + 1)


def test_trang_kho_doi_theo_khi_chua_co_don_nao():
    import sys
    sys.path.insert(0, str(cau_hinh.THU_MUC_GOC / "dashboard"))
    import chung
    import trang_chu_quan as t
    def ton():
        chung.doc.clear()
        return t.kho_hom_nay(cau_hinh.hom_nay()).set_index("ma_nl")
    truoc = ton()
    thu_kho.nhap_kho(_hd(("NL09", "Hạt", 2, "kg", 92000)))
    sau = ton()
    assert truoc.at["NL09", "tinh_trang"] == "het" and sau.at["NL09", "tinh_trang"] == "on"
    assert sau.at["NL09", "ton"] == pytest.approx(truoc.at["NL09", "ton"] + 2)


def _zip(**f):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ten, nd in f.items():
            z.writestr("shelfmate-abc/" + ten.replace("__", "/").replace("_X", "."), nd)
    return b.getvalue()


def test_cap_nhat_giu_env_giu_excel_va_lui_duoc(tmp_path, monkeypatch):
    monkeypatch.setattr(cap_nhat, "GOC", tmp_path)
    monkeypatch.setattr(cap_nhat, "SO", tmp_path / ".ban_hien_tai.json")
    monkeypatch.setattr(cap_nhat, "BAN_CU", tmp_path / "_ban_cu")
    (tmp_path / ".env").write_text("KHOA=that")
    (tmp_path / "a.py").write_text("cu")
    (tmp_path / "d").mkdir()
    (tmp_path / "d/x.xlsx").write_bytes(b"cua quan")
    kq = cap_nhat.cai(_zip(a_Xpy="moi", _Xenv="KHOA=la", d__x_Xxlsx="github", bo_Xpy="1"), "m1")
    assert (tmp_path / "a.py").read_text() == "moi" and (tmp_path / ".env").read_text() == "KHOA=that"
    assert (tmp_path / "d/x.xlsx").read_bytes() == b"cua quan" and kq["giu"] == ["d/x.xlsx"]
    assert json.loads(cap_nhat.SO.read_text())["ma"] == "m1"
    cap_nhat.lui()
    assert (tmp_path / "a.py").read_text() == "cu"
    cap_nhat.cai(_zip(a_Xpy="moi", d__x_Xxlsx="github"), "m2")
    assert not (tmp_path / "bo.py").exists()
