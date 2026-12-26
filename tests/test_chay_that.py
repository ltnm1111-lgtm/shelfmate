"""Agent chạy thật từng đêm trên số bán thật: không kịch bản, không nhìn trước tương lai, khớp với trang kho."""
import json
import shutil
from datetime import date, timedelta

import pandas as pd
import pytest

import cau_hinh
import luu_tru
import vong_21h
from agents import mua_hang
from bot import xu_ly
from mo_phong import dong_ho, ton_kho

NHAT_KY = json.loads((cau_hinh.THU_MUC_GOC / "mo_phong/nhat_ky_89_dem.json").read_text(encoding="utf-8"))


@pytest.fixture
def quan(tmp_path, monkeypatch):
    sao = tmp_path / "a.xlsx"
    shutil.copyfile(cau_hinh.THU_MUC_GOC / "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx", sao)
    for k, v in {"FILE_EXCEL": sao, "NGAY_GIA_LAP": "2022-07-03", "DANG_DEMO": True}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(vong_21h, "DON_DEMO", False)
    tin = []
    monkeypatch.setattr(vong_21h, "gui", lambda t, nut=None, **k: tin.append(t))
    return tin


def test_mon_kho_bao_sap_het_thi_agent_phai_dat(quan):
    """Đúng lỗi Mẫn thấy: kho báo 5 món sắp hết mà agent chỉ đặt 3. Kiểm trên nhiều đêm, không chỉ 3/7."""
    for r in NHAT_KY[::4]:
        d = date.fromisoformat(r["ngay"])
        with luu_tru.gom_ghi():
            cu = pd.DataFrame([{**x, "ma_nl": MA[x["ten_nl"]], "ma_don": n["ngay"], "ngay_lap": n["ngay"], "trang_thai": "da_gui",
                                "ngay_giao": str(date.fromisoformat(n["ngay"]) + timedelta(days=1))}
                               for n in NHAT_KY if n["ngay"] < r["ngay"] for x in n["don"]], columns=luu_tru.BANG_MOI["DonDeXuat"])
            luu_tru.ghi_bang("DonDeXuat", cu)
            ton = ton_kho.xem_ton(d)
        db = vong_21h.du_bao.du_bao(d + timedelta(days=1))
        dat = {x["ma_nl"] for x in mua_hang.lap_don(db, ton, d)}
        dang_ve = set(ton[ton["dang_ve"] > 0]["ma_nl"])
        sap_het = {m for m, n in mua_hang.du_dung_may_ngay(db, ton).items() if n < 2 - 1e-6}
        assert sap_het <= dat | dang_ve, (r["ngay"], sap_het - dat - dang_ve)


MA = {}


@pytest.fixture(autouse=True)
def _ma():
    MA.update(luu_tru.doc_bang("NguyenLieu").set_index("ten_nl")["ma_nl"].to_dict())


def test_tua_tren_web_ra_dung_nhu_89_dem_da_luu(quan):
    assert xu_ly.xu_ly_chu("tua tới 12/07") == ""
    don = luu_tru.doc_bang("DonDeXuat")
    for r in NHAT_KY[:9]:
        that = don[don["ngay_lap"].astype(str).str[:10] == r["ngay"]]
        assert dict(zip(that["ten_nl"], that["so_luong"].astype(float))) == {x["ten_nl"]: x["so_luong"] for x in r["don"]}, r["ngay"]
    assert "Đơn tối 12/07" in quan[-1] and "bán 499 cái" in quan[-2] and "dự báo 514" in quan[-2]
    assert cau_hinh.bay_gio().date() == date(2022, 7, 12)


def test_sang_ngay_don_chua_duyet_thi_khong_gui(quan):
    xu_ly.xu_ly_chu("chạy ngay")
    assert xu_ly.xu_ly_chu("sang ngày mai") == ""
    assert any("chưa duyệt nên em không gửi" in t for t in quan)
    assert set(luu_tru.doc_bang("DonDeXuat")["ma_don"]) == {"D20220703"}      # ban ngày chưa soạn đơn mới
    xu_ly.xu_ly_chu("chạy ngay")
    don = luu_tru.doc_bang("DonDeXuat").set_index("ma_don")["trang_thai"]
    assert set(don["D20220703"]) == {"da_bo"} and set(don["D20220704"]) == {"cho_duyet"}


def test_don_sai_van_bi_chan_va_gioi_han_ngay(quan, monkeypatch):
    xu_ly.xu_ly_chu("thử đơn lỗi")
    assert "20,4 triệu" in quan[-1] and "⛔" in quan[-1]
    assert "30/09" in xu_ly.xu_ly_chu("tua tới 15/10")
    assert "đang ở ngày 03/07" in xu_ly.xu_ly_chu("tua tới 01/07")
    monkeypatch.setattr(cau_hinh, "DANG_DEMO", False)
    assert "--demo" in xu_ly.xu_ly_chu("sang ngày mai")


def test_don_sai_bi_chan_ca_nhung_tuan_ngan_sach_lon(quan):
    for ngay in ("11/07", "15/08", "20/09"):                 # trước đây chỉ bị chặn ở đúng tối 3/7
        assert xu_ly.xu_ly_chu(f"tua tới {ngay}") == ""
        xu_ly.xu_ly_chu("thử đơn lỗi")
        assert "⛔" in quan[-1], quan[-1]
        ma = f"D2022{ngay[3:]}{ngay[:2]}"
        xu_ly.xu_ly_nut(f"duyet:{ma}")
        don = luu_tru.doc_bang("DonDeXuat")
        assert set(don[don["ma_don"] == ma]["trang_thai"]) == {"cho_duyet"}


def test_khong_nhin_truoc_tuong_lai(quan):
    d = date(2022, 7, 14)
    truoc = vong_21h.du_bao.du_bao(d)["du_bao"].tolist()
    ban = luu_tru.doc_bang("BanHang")
    ban.loc[pd.to_datetime(ban["ngay"]).dt.date >= d, "so_luong"] = 9999
    luu_tru.ghi_bang("BanHang", ban)
    assert vong_21h.du_bao.du_bao(d)["du_bao"].tolist() == truoc


def test_khong_dat_mot_lan_dung_ca_thang():
    """Từng bù đơn tối thiểu bằng 66 kg muối. Hàng khô nhập mỗi tuần nên không lần giao nào được vượt 12 ngày dùng trung bình."""
    sl = pd.read_csv(cau_hinh.THU_MUC_GOC / "mo_phong/so_lieu_13_tuan.csv")
    dung = sl[sl["chinh_sach"] == "Agent"].groupby("ma_nl")["da_dung"].mean()
    for r in NHAT_KY:
        for x in r["don"]:
            assert x["so_luong"] <= 12 * dung[MA[x["ten_nl"]]], (r["ngay"], x["ten_nl"], x["so_luong"])


def test_don_de_doc_moi_mon_mot_dong(quan):
    xu_ly.xu_ly_chu("sang ngày mai")
    xu_ly.xu_ly_chu("chạy ngay")
    dong = quan[-1].split("\n")
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[don["ma_don"] == "D20220704"]
    assert len(don) > 9 and sum(d.startswith("• ") for d in dong) == len(don)
    assert sum(d.startswith("🚚") for d in dong) == don["ma_ncc"].nunique()
    assert "• Bột mì số 11: <b>325 kg</b>" in dong


def test_nhip_dat_hang_giong_quan_that():
    """Mẫn phát hiện: bột để được 180 ngày mà đêm nào cũng đặt. Hàng khô khoảng 1 lần/tuần, đồ lạnh 2-3 lần/tuần."""
    dem = lambda ten: sum(any(x["ten_nl"] == ten for x in r["don"]) for r in NHAT_KY)
    for ten in ("Bột mì số 11", "Muối", "Men nở khô (gói 500g)", "Đường cát trắng", "Hạt ngũ cốc trộn"):
        assert 10 <= dem(ten) <= 18, (ten, dem(ten))
    for ten in ("Bơ lạt", "Trứng gà"):
        assert dem(ten) <= 40, (ten, dem(ten))
