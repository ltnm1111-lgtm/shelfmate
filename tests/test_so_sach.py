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
    assert 1 <= len(t["khuyen"]) <= 5 and all(k["viec"] and k["vi_sao"] for k in t["khuyen"])
    so_sach.luu_cai_dat(thue=10 ** 9)
    x = tu_van.tu_van(D3)
    assert x["loi_nhuan"] < 0 and x["chi_phi_da_nhap"] and any("khỏi lỗ" in k["viec"] for k in x["khuyen"])
    g = tu_van.goi_y_gia(20000, 11800, .6)                         # bán ít đi đúng mức đó thì lời bằng cũ
    assert (g["gia_moi"] - 11800) * (1 - g["duoc_mat_khach"]) == pytest.approx(20000 - 11800)


def _so_sach(monkeypatch, ma=None, viec="don"):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    monkeypatch.setattr(cau_hinh, "MA_WEB", "chu1")
    monkeypatch.setattr(cau_hinh, "MA_NHAN_VIEN", "nv1")
    monkeypatch.setattr(cau_hinh, "hom_nay", lambda: D4)
    a = AppTest.from_string("import trang_so_sach; trang_so_sach.hien_thi()", default_timeout=90).run()
    if ma:
        a.session_state["viec_so"] = viec
        a.text_input(key="so_ma").input(ma).run()
    assert not a.exception
    return a


def test_quyen_trang_so_sach(quan, monkeypatch):
    import streamlit as st
    st.cache_data.clear()
    assert not _so_sach(monkeypatch).get("button_group")             # chưa nhập mã thì không thấy gì
    nv, chu = _so_sach(monkeypatch, "nv1", "phieu"), _so_sach(monkeypatch, "chu1", "phieu")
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


def test_kho_bao_da_cap_nhat(quan, monkeypatch):
    """Sáng 4/7: chưa có hóa đơn thì nói là tạm cộng; ghi hóa đơn rồi thì báo đã nhập đúng số thật nhận."""
    import chung
    import trang_chu_quan
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-04")
    chung.doc.clear()
    assert not any(chot for chot, _, _ in trang_chu_quan.kho_doi_hom_nay(D4))
    don = luu_tru.doc_bang("DonDeXuat")
    r = don.iloc[0]
    luu_tru.them_dong("NhapKho", {"luc": "2022-07-04 08:15:00", "anh": "x", "ma_ncc": r.ma_ncc, "ma_nl": r.ma_nl, "so_luong": 1, "don_vi": r.don_vi,
                                  "thanh_tien": 1000, "trang_thai": "da_xac_nhan", "ngay_kho": str(D4), "cong_kho": 1})
    chung.doc.clear()
    chot = [d for d in trang_chu_quan.kho_doi_hom_nay(D4) if d[0]]
    assert len(chot) == 1 and "08:15" in chot[0][1] and f"{r.ten_nl} +1 {r.don_vi}" in chot[0][2]
    chung.doc.clear()


def test_hanh_trinh_don(quan, monkeypatch):
    """Một đơn đi hết 4 bước, giao thiếu thì hiện đúng món thiếu, tiền trả trừ đúng chuyến, đêm thật dựng được cho tiệm 3D."""
    don = luu_tru.doc_bang("DonDeXuat")
    luu_tru.ghi_bang("TinNhanNCC", pd.DataFrame([{"luc": "2022-07-03 21:05:00", "ma_don": "D20220703", "ma_ncc": "NCC01", "chieu": "di", "noi_dung": "đặt"}]))   # sổ thật lúc vừa gửi đơn chưa có cột loai
    toi = so_sach.hanh_trinh(D3)
    assert {h["ma_ncc"] for h in toi} == set(don["ma_ncc"]) and all(h["buoc"][1][1] == "Đã gửi" and h["buoc"][2][1] == "Giao 04/07" for h in toi)
    ma = toi[0]["ma_ncc"]
    sang = {h["ma_ncc"]: h for h in so_sach.hanh_trinh(D4)}
    assert sang[ma]["buoc"][2] == ("dang", "Chờ hóa đơn")
    import canh_3d
    assert canh_3d.dem_that(D4) == {}
    for i, r in enumerate(don.itertuples()):
        q = r.so_luong * (0.9 if r.ma_ncc == ma and i == list(don["ma_ncc"]).index(ma) else 1)
        luu_tru.them_dong("NhapKho", {"luc": "2022-07-04 08:00:00", "ma_ncc": r.ma_ncc, "ma_nl": r.ma_nl, "so_luong": q, "don_vi": r.don_vi, "thanh_tien": q * r.don_gia,
                                      "trang_thai": "da_xac_nhan", "ngay_kho": str(D4), "cong_kho": q})
    sang = {h["ma_ncc"]: h for h in so_sach.hanh_trinh(D4)}
    lech = [d for d in sang[ma]["dong"] if d["lech"]]
    assert sang[ma]["buoc"][2] == ("loi", "Nhận thiếu 1 món") and len(lech) == 1 and lech[0]["lech"] == pytest.approx(-0.1 * lech[0]["so_luong"])
    assert all(h["buoc"][2][1] == "Nhận đủ" for m, h in sang.items() if m != ma)
    assert sum(h["con_no"] for h in sang.values()) == pytest.approx(so_sach.cong_no(D4)["no"].sum(), abs=2)
    r = canh_3d.dem_that(D4)
    assert r["ngay"] == str(D3) and len(r["lech"]) == 1 and r["ban_that"] > 0
    assert canh_3d.du_lieu(r, {})["lech"] == r["lech"]
    so_sach.ghi_tra_tien(D4, ma, int(so_sach.cong_no(D4).at[ma, "no"]))
    assert next(h for h in so_sach.hanh_trinh(D4) if h["ma_ncc"] == ma)["buoc"][3] == ("xong", "Đã trả tiền")


def test_ly_do_gon():
    import trang_chu_quan
    assert trang_chu_quan.ly_do_gon({"ly_do": "Tồn 40 kg, 7 ngày tới dùng 278.6 kg + dự phòng 24.7 kg → đặt 275 kg"}) == "Còn 40 kg, 7 ngày tới cần khoảng 278,6 kg"


def test_khuyen_chi_khi_co_can_cu(quan):
    """Tuần bình thường thì chỉ nói giữ mẻ. Chuyện tuần nào cũng vậy không được nhắc lại."""
    from datetime import timedelta
    from agents import tu_van
    t = tu_van.tu_van(D3)
    tuan = [t["tu"] + timedelta(days=i) for i in range(7)]
    mon = t["mon"].assign(sl_truoc=t["mon"]["sl"])
    yen = t | {"mon": mon, "tong_truoc": t["tong"], "doi": 0.0, "nghi": 0, "tu": t["tu"].replace(day=20), "gia_tang": [], "loi_nhuan": 1e6, "loi_thap": 1e5,
               "thuong": {d.weekday(): t["theo_ngay"][d] for d in tuan}}
    assert [k["loai"] for k in tu_van._loi_khuyen(yen)] == ["me"]
    dong = max(tuan, key=lambda d: t["theo_ngay"][d])
    ds = tu_van._loi_khuyen(yen | {"thuong": yen["thuong"] | {dong.weekday(): t["theo_ngay"][dong] / 1.5}})
    assert [k["loai"] for k in ds] == ["me", "nguoi"] and f"{dong:%d/%m}" in ds[1]["viec"]
    g = {"ten": "Bơ lạt", "dv": "kg", "ncc": "Minh Anh", "ngay": D3, "cu": 100000.0, "moi": 120000.0, "them_tuan": 90000.0, "banh": []}
    ds = tu_van._loi_khuyen(yen | {"gia_tang": [g]})
    assert "bơ lạt" in ds[1]["viec"] and "tăng 20%" in ds[1]["vi_sao"]


def test_file_mau_doi_theo_o_ngay_ban(quan, monkeypatch):
    """Đổi ô Ngày bán thì file mẫu phải là của ngày đó, không phải ngày hiện tại của sổ."""
    from datetime import date
    from streamlit.testing.v1 import AppTest
    monkeypatch.syspath_prepend(str(cau_hinh.THU_MUC_GOC / "dashboard"))
    monkeypatch.setattr(cau_hinh, "DANG_DEMO", True)
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", cau_hinh.NGAY_GIA_LAP)      # đồng hồ demo đổi ngày: trả lại sau test, khỏi lệch test khác
    from mo_phong import dong_ho
    dong_ho.sang_ngay_moi()
    dong_ho.toi_21h()
    dong_ho.sang_ngay_moi()                                              # sáng 5/7, ca ngày
    a = AppTest.from_string("import trang_so_sach; trang_so_sach._so_ban(__import__('cau_hinh').hom_nay())", default_timeout=90).run()
    nut = lambda: [n.proto.label for n in a.get("download_button")]
    assert not a.exception and a.date_input[0].value == date(2022, 7, 5) and nut() == ["Tải file mẫu ngày 05/07"]
    assert not a.number_input                                            # đang chọn tải file thì không hiện ô gõ tay
    a.date_input[0].set_value(date(2022, 7, 4)).run()
    assert not a.exception and nut() == ["Tải file mẫu ngày 04/07"]
    a.button_group[0].set_value("tay").run()
    a.date_input[0].set_value(date(2022, 7, 5)).run()
    assert not a.exception and a.number_input and not nut()
    [b for b in a.button if b.label == "Lưu số bán"][0].click().run()    # còn trống mà lỡ bấm Lưu: không ghi 0 cái
    assert "Chưa điền" in a.error[0].value
    import trang_so_sach
    assert set(so_sach.doc_file_ban("x.xlsx", trang_so_sach._file_ban_mau(date(2022, 7, 4)))["ngay"]) == {date(2022, 7, 4)}
