"""Sổ sách, phiếu, lời khuyên và tiệm 3D: số in ra phải khớp sổ, nhân viên không thấy tiền của chủ quán."""
import io
import json
import re
import shutil
import sys
from datetime import date, timedelta

import pandas as pd
import pytest

import cau_hinh
import luu_tru
import so_sach
from vong_21h import ton_kho_hien_tai

D3, D4 = date(2022, 7, 3), date(2022, 7, 4)
sys.path.insert(0, str(cau_hinh.THU_MUC_GOC / "dashboard"))


@pytest.fixture
def quan(tmp_path, monkeypatch):
    """Quán riêng cho từng test, có một đơn Phú Hưng đã gửi tối 3/7 và về sáng 4/7."""
    f = tmp_path / "quan.xlsx"
    shutil.copyfile(cau_hinh.FILE_EXCEL, f)
    monkeypatch.setattr(cau_hinh, "FILE_EXCEL", f)
    for t in luu_tru.BANG_MOI:
        b = luu_tru.doc_bang(t)
        luu_tru.ghi_bang(t, b.iloc[0:0])
    from agents import du_bao, kiem_soat, mua_hang
    don = kiem_soat.soat(mua_hang.lap_don(du_bao.du_bao(D4, so_ngay=mua_hang.SO_NGAY_CAN_DU_BAO), ton_kho_hien_tai(D3), D3))
    luu_tru.ghi_bang("DonDeXuat", pd.DataFrame([{**d, "ma_don": "D20220703", "ngay_lap": str(D3), "trang_thai": "da_gui"} for d in don],
                                              columns=luu_tru.BANG_MOI["DonDeXuat"]))
    return f


def test_bang_chu():
    import phieu
    for n, c in ((0, "Không đồng"), (6688000, "Sáu triệu sáu trăm tám mươi tám nghìn đồng"), (1005000, "Một triệu không trăm lẻ năm nghìn đồng"), (21000, "Hai mươi mốt nghìn đồng")):
        assert phieu.bang_chu(n) == c


def test_phieu_khop_so(quan):
    """Mỗi phiếu là PDF một trang; tổng phiếu nhập = tiền hàng về trong sổ = số nợ."""
    import phieu
    pdfium = pytest.importorskip("pypdfium2")
    h = so_sach.nhap_hang(D4)
    tong = h[h["ma_ncc"] == "NCC01"]["thanh_tien"].sum()
    assert tong > 0 and so_sach.cong_no(D4).at["NCC01", "no"] == pytest.approx(tong)
    don = luu_tru.doc_bang("DonDeXuat")
    from agents import tu_van
    cac = {"PHIẾU ĐẶT HÀNG": phieu.dat_hang(don[don["ma_ncc"] == "NCC01"]), "PHIẾU NHẬP KHO": phieu.nhap_kho(D4, "NCC01"), "PHIẾU XUẤT KHO": phieu.xuat_kho(D4), "BÁO CÁO TUẦN": phieu.bao_cao_tuan(D4, tu_van.tu_van(D4))}
    for ten, b in cac.items():
        t = pdfium.PdfDocument(b)
        chu = re.sub(r"\s+", " ", t[0].get_textpage().get_text_range())
        assert len(t) == 1 and ten in chu and "TIỆM BÁNH MÂY" in chu.upper()
        if ten.startswith(("PHIẾU ĐẶT", "PHIẾU NHẬP")):
            assert f"{tong:,.0f}".replace(",", ".") in chu
    s = pd.read_excel(io.BytesIO(phieu.excel(D4, D4)), sheet_name=None, header=None)
    assert len(s) == 4


def test_tra_tien_giam_no(quan):
    no = so_sach.cong_no(D4).at["NCC01", "no"]
    so_sach.ghi_tra_tien(D4, "NCC01", 1_000_000, "")
    assert so_sach.cong_no(D4).at["NCC01", "no"] == pytest.approx(no - 1_000_000)
    assert so_sach.cong_no(D4).at["NCC04", "no"] == 0             # mối chợ trả tiền mặt


def test_kiem_kho_sua_ton(quan):
    truoc = ton_kho_hien_tai(D4).set_index("ma_nl")["ton_hien_tai"]
    lech = so_sach.ghi_kiem_kho(D4, {"NL01": 200.0}, so_sach.LY_DO_LECH[0], "Lan")
    sau = ton_kho_hien_tai(D4).set_index("ma_nl")["ton_hien_tai"]
    assert len(lech) == 1 and sau["NL01"] == pytest.approx(200)
    assert sau.drop("NL01").to_dict() == pytest.approx(truoc.drop("NL01").to_dict())


def test_so_ban_tu_file(quan):
    b = pd.DataFrame({"Ngày": ["04/07/2022"] * 3, "Tên món": ["Croissant bơ", "croissant bo", "Món lạ"], "Số lượng": [30, 5, 9]})
    kq = so_sach.doc_file_ban("may.csv", b.to_csv(index=False).encode("utf-8-sig"))
    assert kq["la"] == ["Món lạ"] and list(kq["ngay"]) == [D4] and sum(kq["ngay"][D4].values()) == 35
    b["Số lượng"] = [30, 1.2, 9]
    with pytest.raises(ValueError, match="Dòng 3"):
        so_sach.doc_file_ban("may.csv", b.to_csv(index=False).encode())
    so_sach.ghi_so_ban(D4, kq["ngay"][D4])
    assert so_sach.so_ban(D4)["so_luong"].sum() == 35


def test_loi_khuyen_dung_so(quan):
    from agents import tu_van
    t = tu_van.tu_van(D3)
    assert t["lai_gop"] == pytest.approx(t["doanh_thu"] - t["nguyen_lieu"]) and t["loi_nhuan"] == pytest.approx(t["lai_gop"] - t["co_dinh"])
    assert t["loi_thap"] < t["loi_nhuan"] < t["loi_cao"] and t["me"].to_numpy().sum() == pytest.approx(t["tong"])
    assert 3 <= len(t["khuyen"]) <= 5 and all(k["viec"] and k["vi_sao"] for k in t["khuyen"])
    so_sach.luu_cai_dat(thue=10 ** 9)
    x = tu_van.tu_van(D3)
    assert x["loi_nhuan"] < 0 and x["chi_phi_da_nhap"] and any("khỏi lỗ" in k["viec"] for k in x["khuyen"])
    g = tu_van.goi_y_gia(20000, 11800, .6)                         # bán ít đi đúng mức đó thì lời bằng cũ
    assert (g["gia_moi"] - 11800) * (1 - g["duoc_mat_khach"]) == pytest.approx(20000 - 11800)


def _so_sach(monkeypatch, ma=None):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    monkeypatch.setattr(cau_hinh, "MA_WEB", "chu1")
    monkeypatch.setattr(cau_hinh, "MA_NHAN_VIEN", "nv1")
    monkeypatch.setattr(cau_hinh, "hom_nay", lambda: D4)
    a = AppTest.from_string("import trang_so_sach; trang_so_sach.hien_thi()", default_timeout=90).run()
    if ma:
        a.text_input(key="so_ma").input(ma).run()
    assert not a.exception
    return a


def test_quyen_trang_so_sach(quan, monkeypatch):
    import streamlit as st
    st.cache_data.clear()
    assert not _so_sach(monkeypatch).get("button_group")             # chưa nhập mã thì không thấy gì
    nv, chu = _so_sach(monkeypatch, "nv1"), _so_sach(monkeypatch, "chu1")
    muc = lambda a: [o for g in a.get("button_group") for o in g.options]
    assert "Công nợ" in str(muc(chu)) and "Báo cáo tuần" in str(muc(chu))
    assert "Kiểm kho" in str(muc(nv)) and "Công nợ" not in str(muc(nv)) and "Báo cáo tuần" not in str(muc(nv)) and "Cài đặt" not in str(muc(nv))


def test_nhan_vien_khong_thay_tien_trong_chat(quan, monkeypatch):
    """Nhân viên nhắn hỏi tiền hay duyệt đơn đều bị từ chối, và không đọc được phần chat của chủ quán."""
    from streamlit.testing.v1 import AppTest
    import thong_bao
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    monkeypatch.setattr(cau_hinh, "MA_WEB", "chu1")
    monkeypatch.setattr(cau_hinh, "MA_NHAN_VIEN", "nv1")
    monkeypatch.setattr(thong_bao, "CHU_TREN_WEB", True)
    monkeypatch.setattr(thong_bao, "HOP_THU", [])
    thong_bao.vao_hop_thu("bot", "Lời 30 triệu", [[("✅ Duyệt", "duyet:D1")]])
    a = AppTest.from_string("import khung_chat; khung_chat.hien()", default_timeout=60).run()
    a.button[0].click().run()
    a.text_input(key="chat_ma").input("nv1").run()
    man = " ".join(m.value for m in a.markdown)
    assert "30 triệu" not in man and not [b for b in a.button if "Duyệt" in b.label or "Tiền" in b.label]
    a.chat_input[0].set_value("tiền tuần này").run()
    assert not a.exception and "chỉ chủ quán" in thong_bao.HOP_THU[-1]["tin"]


def test_tiem_3d_du_89_dem():
    """Dữ liệu gửi cho cảnh 3D khớp nhật ký, đủ 11 món trên kệ, file cần thiết nằm sẵn trong máy (không tải từ mạng)."""
    import canh_3d
    import chung
    ncc = luu_tru.doc_bang("NhaCungCap").set_index("ma_ncc")["ten_ncc"].to_dict()
    for r in chung.nhat_ky_89_dem():
        d = canh_3d.du_lieu(r, ncc)
        json.dumps(d)
        assert d["so_du_bao"] == r["du_bao"] and len(d["don"]) == len(r["don"]) and len(d["ncc"]) == len(r["tin"])
        assert len(d["kho"]) == 11 and all(0 <= m["truoc"] <= m["sau"] + 1e-6 <= 1.001 for m in d["kho"])
    thu_muc = cau_hinh.THU_MUC_GOC / "dashboard" / "tiem_3d"
    html = (thu_muc / "index.html").read_text(encoding="utf-8") + (thu_muc / "tiem.js").read_text(encoding="utf-8")
    assert "http" not in html.replace("http-equiv", "") and (thu_muc / "three.min.js").stat().st_size > 300_000


def test_don_sai_trong_3d_dung_luat():
    """Câu trong cảnh "Thử đơn sai" phải đúng với điều Kiểm soát thật sự chặn."""
    from agents import kiem_soat
    d = kiem_soat.soat(json.loads((cau_hinh.THU_MUC_GOC / "du_lieu" / "don_bat_thuong.json").read_text(encoding="utf-8")))[0]
    assert d["muc"] == "chan" and d["so_luong"] == 900 and "ngân sách" in d["ly_do_soat"] and "1 tuần một lần" in d["ly_do_soat"]
