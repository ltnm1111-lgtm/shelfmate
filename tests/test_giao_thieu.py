"""Hóa đơn so với đơn đã đặt: báo thiếu, báo giá lệch, món không giao thì trừ khỏi kho."""
import shutil
from datetime import date

import pytest

import cau_hinh
import luu_tru
import thong_bao
import vong_21h
from bot import xu_ly
from mo_phong import ton_kho


@pytest.fixture(autouse=True)
def so_trong_ram(monkeypatch):
    """Ghi sổ trong RAM như lúc web chạy, khỏi mở lại Excel mỗi lần ghi: test nhanh hơn nhiều lần."""
    monkeypatch.setattr(luu_tru, "_GHI_NEN", True)
    monkeypatch.setattr(luu_tru, "_nho", {})
    monkeypatch.setattr(luu_tru, "_cho_ghi", {})


@pytest.fixture
def quan(tmp_path, monkeypatch):
    sao = tmp_path / "a.xlsx"
    shutil.copyfile(cau_hinh.THU_MUC_GOC / "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx", sao)
    for k, v in {"FILE_EXCEL": sao, "NGAY_GIA_LAP": "2022-07-03", "DANG_DEMO": True}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(vong_21h, "DON_DEMO", False)
    monkeypatch.setattr(thong_bao, "gui_ncc", None)         # test không bao giờ được nhắn Zalo thật
    monkeypatch.setattr(vong_21h, "gui", lambda *a, **k: None)
    tin = []
    monkeypatch.setattr(xu_ly, "_gui", lambda t, nut=None: tin.append((t, nut)) or True)
    vong_21h.chay_vong()
    don = luu_tru.doc_bang("DonDeXuat")
    don["trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    xu_ly.xu_ly_chu("sang ngày mai")                       # 04/07: hàng tối qua đã về
    return tin


def _dung(*dong, ncc="NCC01", ma="x"):
    xu_ly._CHO_XAC_NHAN[ma] = {"ma_ncc": ncc, "ngay": "2026-12-14", "do_tin_cay": 1.0, "dong": [
        {"ma_nl": m, "ten_tren_anh": t, "so_luong": q, "don_vi": dv, "don_gia": g, "thanh_tien": q * g} for m, t, q, dv, g in dong]}
    return xu_ly.xu_ly_nut(f"dung:{ma}")


def _ton(ma):
    return ton_kho.doc_ton_kho(date(2022, 7, 4)).set_index("ma_nl")["ton_hien_tai"][ma]


HD05 = [("NL02", "Bơ lạt", 5, "kg", 210000), ("NL06", "Trứng gà", 30, "quả", 3200),
        ("NL07", "Sữa tươi không đường", 12, "hộp", 32000), ("NL08", "Sô-cô-la thanh", 1, "kg", 190000)]


def test_anh_hd05_giao_thieu_bo(quan):
    """Đúng ảnh hd05 trong bộ mẫu, dùng để demo: Minh Anh giao thiếu bơ và sô-cô-la, trứng sữa đủ."""
    bo = _ton("NL02")
    ra = _dung(*HD05, ncc="NCC02") or quan[-1][0]
    assert "Bơ Sữa Minh Anh giao khác đơn đã đặt" in ra
    assert "Bơ lạt: đặt 6 kg, giao 5 kg, thiếu 1 kg" in ra and "Sô-cô-la thanh: đặt 4 kg, giao 1 kg, thiếu 3 kg" in ra
    assert "Trứng gà: đặt" not in ra
    assert _ton("NL02") == pytest.approx(bo - 1)


def test_doc_tien_kieu_nghin():
    """hd05 in thành tiền bơ là "1.050k". Từng bị đổi thành 1.050đ nên bot chê ảnh mờ."""
    from agents.thu_kho import _doc_tien
    assert [_doc_tien(x) for x in ("1.050k", "1,050k", "96k", "1,5k", "1.720.000 đ")] == [1050000, 1050000, 96000, 1500, 1720000]


def test_anh_hd05_du_tin_cay(quan, monkeypatch):
    """Câu AI trả thật khi đọc hd05 → phải ra bảng hàng và nút xác nhận, không đòi chụp lại."""
    from agents import thu_kho
    dong = [("Bơ lạt", "5", "kg", "210.000", "1.050k"), ("Trứng gà", "30", "quả", "3.200", "96k"),
            ("Sữa tươi không đường", "12", "hộp", "32.000", "384k"), ("Sô-cô-la thanh", "1", "kg", "190.000", "190k")]
    ten = ("ten_tren_anh", "so_luong", "don_vi", "don_gia", "thanh_tien")
    monkeypatch.setattr(cau_hinh, "AI_GIA", False)
    monkeypatch.setattr(thu_kho, "ai_doc_anh", lambda *a, **k: {
        "ten_ncc": "Bơ Sữa Minh Anh", "ngay": "2026-12-19", "dong": [dict(zip(ten, d)) for d in dong], "tong_tien": "1.720.000 đ", "doc_ro": True})
    assert xu_ly.xu_ly_anh(b"anh") == ""
    tin, nut = quan[-1]
    assert "1.050.000đ" in tin and "⚠️" not in tin and nut[0][0][1].startswith("dung:")


def test_quen_mon_va_giao_mon_la(quan):
    bot, duong = _ton("NL01"), _ton("NL04")
    assert _dung(("NL01", "Bột", 250, "kg", 21000), ("NL03", "Men", 10, "gói", 71250), ("NL05", "Muối", 5, "kg", 7600),
                 ("NL09", "Hạt", 3, "kg", 80750), ("NL02", "Bơ", 1, "kg", 210000)) == ""
    tin, nut = quan[-1]
    assert "Bột mì số 11: đặt 275 kg, giao 250 kg, thiếu 25 kg" in tin
    assert "Chưa thấy trên hóa đơn:\n• Đường cát trắng: 10 kg" in tin and "Không có trong đơn:\n• Bơ lạt: 1 kg" in tin
    assert _ton("NL01") == pytest.approx(bot - 25) and _ton("NL04") == pytest.approx(duong)
    assert [m.rsplit(":", 1)[1] for hang in nut for _, m in hang] == ["bu", "khoi", "giu", "tra"]      # có thiếu, có dư thì hỏi cả hai
    xu_ly.xu_ly_nut(nut[0][1][1])
    assert _ton("NL04") == pytest.approx(duong)            # chưa chốt xong thì chưa trừ món chưa thấy
    xu_ly.xu_ly_nut(nut[1][0][1])
    assert _ton("NL04") == pytest.approx(duong - 10)
    assert "đã xử lý rồi" in xu_ly.xu_ly_nut("khonggiao:D20220703:NCC01")


def test_giao_du_dung_gia(quan):
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[(don["ma_don"] == "D20220703") & (don["ma_ncc"] == "NCC01")]
    truoc = _ton("NL01")
    ra = _dung(*[(r.ma_nl, r.ten_nl, r.so_luong, r.don_vi, r.don_gia) for r in don.itertuples()])
    assert "Phú Hưng giao đúng như đơn đã đặt" in ra
    assert _ton("NL01") == pytest.approx(truoc)


def test_giao_hai_chuyen_thi_cong_lai(quan):
    _dung(("NL01", "Bột", 200, "kg", 19950), ma="a")
    assert "thiếu 75 kg" in quan[-1][0]
    _dung(("NL01", "Bột", 75, "kg", 19950), ("NL03", "Men", 1, "gói", 71250), ma="b")
    assert "Bột mì số 11: đặt" not in quan[-1][0]


def test_khong_co_don_thi_khong_so(quan):
    assert "đơn đã đặt" not in _dung(("NL09", "Hạt", 2, "kg", 92000), ncc="NCC03")


def test_tin_nhan_moi_y_mot_dong(quan, monkeypatch):
    """Tiền tuần, lịch giao, tổng kết ngày: không dồn nhiều nhà cung cấp hay nhiều món vào một dòng."""
    monkeypatch.setattr(cau_hinh, "NGAY_GIA_LAP", "2022-07-03")          # tối gom đơn: cả 3 nhà cung cấp
    tien, giao = xu_ly.xu_ly_chu("tiền tuần này"), xu_ly.xu_ly_chu("mai giao gì")
    assert "\n• Phú Hưng: " in tien and "\n• Bơ Sữa Minh Anh: " in tien and "▓" not in tien
    assert "\n• Bột mì số 11: 275 kg" in giao
    ten_ncc = ["Phú Hưng", "Minh Anh", "Cô Ba", "Đại Phát"]
    for dong in (tien + "\n" + giao).split("\n"):
        assert sum(t in dong for t in ten_ncc) <= 1, dong


# ---------- Vòng khép kín: phiếu lỗi → báo nhà cung cấp → tính lại đơn tối nay ----------
def _nut(quan, duoi):
    return next(m for hang in quan[-1][1] for _, m in hang if m.endswith(duoi) or m.startswith(duoi))


def test_bao_loi_roi_gom_dat_lai(quan, monkeypatch):
    """Phú Hưng thiếu 25 kg bột, quên 10 kg đường. Chủ quán chưa bấm Báo thì không gửi gì."""
    import thong_bao
    gui, lap = [], []
    monkeypatch.setattr(thong_bao, "gui_ncc", lambda ma, tin: gui.append((ma, tin)) or True)
    monkeypatch.setattr(vong_21h, "gui", lambda t, nut=None: lap.append(t))
    xu_ly.xu_ly_chu("chạy ngay")                           # phiếu gửi trễ, tối lập đơn xong mới có
    lap.clear()
    truoc = luu_tru.doc_bang("DonDeXuat")
    assert "NL04" not in set(truoc[truoc["ma_don"] == "D20220704"]["ma_nl"])
    assert _dung(("NL01", "Bột", 250, "kg", 19950), ("NL03", "Men", 10, "gói", 71250), ("NL05", "Muối", 5, "kg", 7600),
                 ("NL09", "Hạt", 3, "kg", 80750)) == ""
    assert gui == []
    ma = _nut(quan, ":khoi")
    ra = xu_ly.xu_ly_nut(ma)
    assert len(gui) == 1 and gui[0][0] == "NCC01"
    assert "đặt 275 kg, nhận 250 kg, thiếu 25 kg" in gui[0][1] and "Đường cát trắng: đặt 10 kg, chưa nhận được" in gui[0][1]
    assert "NL0" not in gui[0][1] and "NCC" not in gui[0][1]
    sau = luu_tru.doc_bang("DonDeXuat")
    sau = sau[sau["ma_don"] == "D20220704"].set_index("ma_nl")
    assert sau.at["NL04", "so_luong"] >= 10 and "NL01" in sau.index and set(sau["trang_thai"]) == {"cho_duyet"}
    assert "Đường cát trắng: đơn tối nay đặt" in ra and len(lap) == 1
    assert "đã báo rồi" in xu_ly.xu_ly_nut(ma) and len(gui) == 1


def test_phieu_dung_khong_co_nut_bao(quan):
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[(don["ma_don"] == "D20220703") & (don["ma_ncc"] == "NCC02")]
    n = len(quan)
    ra = _dung(*[(r.ma_nl, r.ten_nl, r.so_luong, r.don_vi, r.don_gia) for r in don.itertuples()], ncc="NCC02")
    assert "giao đúng như đơn đã đặt" in ra and len(quan) == n


def test_bao_loi_mang_hong_thi_bam_lai_duoc(quan, monkeypatch):
    import thong_bao
    monkeypatch.setattr(thong_bao, "gui_ncc", lambda ma, tin: False)
    _dung(("NL10", "Chả", 1, "kg", 220000), ("NL11", "Trái cây", 1.5, "kg", 120000), ncc="NCC04")
    assert xu_ly.xu_ly_nut(_nut(quan, ":giu")) == "" and "chưa nhắn được" in quan[-1][0]
    ma = _nut(quan, "baoncc:")
    assert "bao_loi" not in set(luu_tru.doc_bang("TinNhanNCC")["loai"].dropna())
    gui = []
    monkeypatch.setattr(thong_bao, "gui_ncc", lambda m, tin: gui.append(tin) or True)
    xu_ly.xu_ly_nut(ma)
    assert "nhận 1,5 kg, dư 0,5 kg" in gui[0] and "giữ lại" in gui[0]      # bấm báo lại vẫn nhớ cách đã chốt


def test_da_duyet_don_toi_nay_thi_khong_lap_lai(quan, monkeypatch):
    import thong_bao
    monkeypatch.setattr(thong_bao, "gui_ncc", lambda ma, tin: True)
    xu_ly.xu_ly_chu("chạy ngay")
    don = luu_tru.doc_bang("DonDeXuat")
    don.loc[don["ma_don"] == "D20220704", "trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    _dung(*HD05, ncc="NCC02")
    assert "Lần lập đơn tới" in xu_ly.xu_ly_nut(_nut(quan, ":khoi"))
    assert len(luu_tru.doc_bang("DonDeXuat")) == len(don)


def test_pdf_nhieu_phieu_moi_trang_mot_anh():
    import io
    import sys
    pytest.importorskip("pypdfium2")
    from PIL import Image
    sys.path.insert(0, str(cau_hinh.THU_MUC_GOC / "dashboard"))
    import khung_chat
    b = io.BytesIO()
    Image.new("RGB", (300, 400), "white").save(b, "PDF", save_all=True, append_images=[Image.new("RGB", (300, 400), "gray")] * 2)

    class Tep:
        getvalue = staticmethod(b.getvalue)
    ra = khung_chat._tach_trang(Tep)
    assert len(ra) == 3 and all(a[:2] == b"\xff\xd8" for a in ra)
