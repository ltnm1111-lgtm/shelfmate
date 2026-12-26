"""Số nhận thật khác số trên phiếu, giá tăng nhẹ, chỉnh số bánh ngày mai, đoán và bán."""
from datetime import date

import pytest

import cau_hinh
import luu_tru
import so_sach
import thong_bao
import vong_21h
from agents import du_bao, thu_kho, tu_van
from bot import xu_ly
from test_giao_thieu import _dung, _ton, quan, so_trong_ram  # noqa: F401

D4, D5 = date(2022, 7, 4), date(2022, 7, 5)
BO = ("NL02", "Bơ lạt", 6, "kg", 210000)
DU = [BO, ("NL06", "Trứng gà", 30, "quả", 3200), ("NL07", "Sữa tươi không đường", 12, "hộp", 32000), ("NL08", "Sô-cô-la thanh", 4, "kg", 190000)]


def _cho(*dong, ncc="NCC02", ma="x"):
    xu_ly._DA_XAC_NHAN.pop(ma, None)
    xu_ly._CHO_XAC_NHAN[ma] = {"ma_ncc": ncc, "ngay": "2022-07-04", "do_tin_cay": 1.0, "tong_tien": 1, "dong": [
        {"ma_nl": m, "ten_tren_anh": t, "so_luong": q, "don_vi": dv, "don_gia": g, "thanh_tien": q * g} for m, t, q, dv, g in dong]}


def test_phieu_ghi_6_nhan_5(quan):
    """Phiếu ghi đủ 6 kg bơ mà hàng tới 5 kg: kho cộng 5, nợ tính 5, 1 kg tính dư nằm trong danh sách cần trừ lại."""
    bo = _ton("NL02")
    _cho(*DU)
    assert xu_ly.xu_ly_nut("suanhan:x") == ""
    assert quan[-1][1][0][0] == ("Bơ lạt: phiếu ghi 6 kg", "nhanmon:x:0")
    assert "nhận thật bao nhiêu kg" in xu_ly.xu_ly_nut("nhanmon:x:0")
    assert xu_ly.xu_ly_chu("5") == ""
    assert "nhận 5 kg, phiếu ghi 6 kg" in quan[-1][0] and quan[-1][1][0][0][1] == "dung:x"
    xu_ly.xu_ly_nut("dung:x")
    tin = quan[-1][0]
    assert "đặt 6 kg, giao 5 kg, thiếu 1 kg" in tin and "tính dư 210.000đ" in tin and "trừ lại 210.000đ" in tin
    assert _ton("NL02") == pytest.approx(bo - 1)
    h = so_sach.nhap_hang(D4)
    r = h[(h["ma_ncc"] == "NCC02") & (h["ma_nl"] == "NL02")].iloc[0]
    assert (r["sl_giao"], r["don_gia"], r["thanh_tien"]) == (5, 210000, 1050000)
    assert [(d["ten_nl"], d["thieu"], d["tien"]) for d in so_sach.tien_doi(D4)] == [("Bơ lạt", 1, 210000)]
    no = so_sach.cong_no(D4).at["NCC02", "no"]
    so_sach.ghi_da_doi("NCC02")
    assert so_sach.tien_doi(D4) == [] and so_sach.cong_no(D4).at["NCC02", "no"] == no         # khép khoản đòi không trừ nợ lần hai


def test_nhan_0_thi_kho_khong_cong(quan):
    bo = _ton("NL02")
    _cho(*DU)
    xu_ly.xu_ly_nut("nhanmon:x:0")
    xu_ly.xu_ly_chu("0")
    xu_ly.xu_ly_nut("dung:x")
    assert "giao 0 kg, thiếu 6 kg" in quan[-1][0]
    assert _ton("NL02") == pytest.approx(bo - 6) and so_sach.tien_doi(D4)[0]["tien"] == 1260000


def test_sua_lai_dung_so_phieu_thi_het_lech(quan):
    _cho(*DU)
    for so in ("5", "6"):
        xu_ly.xu_ly_nut("nhanmon:x:0")
        xu_ly.xu_ly_chu(so)
    assert "phiếu ghi" not in quan[-1][0]
    ra = xu_ly.xu_ly_nut("dung:x") or quan[-1][0]
    assert "giao đúng như đơn đã đặt" in ra and so_sach.tien_doi(D4) == []


def test_tin_bao_ncc_co_tien_can_tru(quan, monkeypatch):
    gui = []
    monkeypatch.setattr(thong_bao, "gui_ncc", lambda ma, tin: gui.append(tin) or True)
    _cho(*DU)
    xu_ly.xu_ly_nut("nhanmon:x:0")
    xu_ly.xu_ly_chu("5,5")
    xu_ly.xu_ly_nut("dung:x")
    assert gui == []
    xu_ly.xu_ly_nut(next(m for h in quan[-1][1] for _, m in h if m.startswith("baoncc:") or m.endswith(":khoi")))
    assert "phiếu tính tiền 6 kg, nhận 5,5 kg, tính dư 105.000đ" in gui[0] and "trừ lại 105.000đ" in gui[0]


def test_nut_cua_phieu_da_ghi_thi_khong_sua_duoc(quan):
    _cho(*DU)
    xu_ly.xu_ly_nut("dung:x")
    assert "đã ghi vào kho rồi" in xu_ly.xu_ly_nut("suanhan:x")
    assert "không còn chờ" in xu_ly.xu_ly_nut("nhanmon:x:0")


def test_gia_tang_nhe_van_bao(quan):
    """Tăng dưới 5% không phải lỗi giao hàng nên không có nút Báo, nhưng chủ quán phải thấy."""
    ra = _dung(("NL02", "Bơ lạt", 6, "kg", 216000), *DU[1:], ncc="NCC02") or quan[-1][0]
    assert "giao đúng như đơn đã đặt" in ra and "Giá tăng nhẹ" in ra and "tăng 2,9%" in ra and "tốn thêm khoảng" in ra
    thong_bao.NGUOI.set("nv")
    try:
        assert "tốn thêm" not in xu_ly._cau_gia({"ma_nl": "NL02", "ten_nl": "Bơ lạt", "gia_dat": 210000, "gia_moi": 216000})
    finally:
        thong_bao.NGUOI.set("chu")
    ten, dong = tu_van.ton_them("NL02", 6000)[0]
    assert 0 < dong < 6000


def test_chinh_so_banh_thi_don_doi_theo(quan):
    """Khách đặt 5.000 cái: dự báo tăng đúng 5.000, bột trong kho không đủ nên đơn phải tăng. Bỏ chỉnh thì về như cũ."""
    goc = du_bao.du_bao(D5, 10)
    don = lambda: sum(d["thanh_tien"] for d in vong_21h.chay_vong(D4))
    truoc = don()
    so_sach.ghi_chinh(D5, "M01", 5000, "Khách đặt riêng")
    moi = du_bao.cong_chinh_tay(goc)
    assert moi["du_bao"].sum() - goc["du_bao"].sum() == pytest.approx(5000)
    assert du_bao.du_bao(D5, 10).equals(goc)                                  # phần máy đoán không bị đụng
    assert don() > truoc
    so_sach.ghi_chinh(D5, "M01", 0, "Khách đặt riêng")
    assert du_bao.chinh_tay() == {} and don() == truoc
    with pytest.raises(ValueError):
        so_sach.ghi_chinh(D5, "M01", 5, "")


def test_bot_nhieu_hon_so_doan_thi_ve_0(quan):
    so_sach.ghi_chinh(D5, "M01", -9999, "Thời tiết")
    b = du_bao.cong_chinh_tay(du_bao.du_bao(D5, 1)).set_index("ma_mon")["du_bao"]
    assert b["M01"] == 0


def test_doan_va_ban_chi_lay_ngay_chua_hoc(quan):
    assert so_sach.doan_va_ban(date(2022, 7, 3)) == []                       # mô hình đã học tới 3/7
    c = so_sach.doan_va_ban(D4)
    assert [x["ngay"] for x in c] == [D4]
    b = luu_tru.doc_bang("BanHang")
    assert c[0]["ban"] == b[b["ngay"].astype(str).str[:10] == "2022-07-04"]["so_luong"].sum()
    assert c[0]["doan"] == pytest.approx(du_bao.du_bao(D4, 1)["du_bao"].sum())


def test_giao_dung_chi_dem_chuyen_co_phieu(quan):
    assert so_sach.giao_dung(D4) == {}                                        # chưa có hóa đơn nào thì không khen ai
    _cho(*DU)
    xu_ly.xu_ly_nut("dung:x")
    assert so_sach.giao_dung(D4) == {"NCC02": (1, 1)}
    _dung(("NL01", "Bột", 250, "kg", 19950), ma="y")
    assert so_sach.giao_dung(D4) == {"NCC02": (1, 1), "NCC01": (0, 1)}


def test_khong_chinh_thi_don_y_nguyen(quan):
    """Bảng chỉnh tay trống thì bảng dự báo đi qua nguyên vẹn, nên kết quả 89 đêm không đổi."""
    b = du_bao.du_bao(D5, 10)
    assert du_bao.cong_chinh_tay(b) is b


def test_nhan_vien_khong_bi_bao_bam_nut_khong_co(quan):
    """Nút Báo chỉ chủ quán có, nên nhân viên đọc câu khác."""
    thong_bao.NGUOI.set("nv")
    try:
        ra = _dung(("NL02", "Bơ lạt", 5, "kg", 210000), *DU[1:], ncc="NCC02") or quan[-1][0]
    finally:
        thong_bao.NGUOI.set("chu")
    assert "Chủ quán chọn xong" in ra and "Chị bấm Báo" not in ra
