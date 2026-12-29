"""Zalo giả: làm quen bằng mã, nhận đơn, trả lời, người lạ và lỗi."""
import shutil

import pytest

import cau_hinh
import luu_tru
import thong_bao
import vong_21h
import zalo
from bot import xu_ly


@pytest.fixture
def z(monkeypatch, tmp_path):
    sao = tmp_path / "q.xlsx"
    shutil.copyfile(cau_hinh.FILE_EXCEL, sao)
    for k, v in {"FILE_EXCEL": sao, "AI_GIA": True, "ZALO_BOT_TOKEN": "9:bi-mat", "ZALO_BOT_LINK": "", "TELEGRAM_NCC_CHAT_IDS": {},
                 "NGAY_GIA_LAP": "2022-07-03"}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(zalo, "_TEP", tmp_path / "zalo_ncc.json")
    monkeypatch.setattr(thong_bao, "gui_ncc", thong_bao._gui_ncc)
    monkeypatch.setattr(thong_bao, "CHU_TREN_WEB", True)
    monkeypatch.setattr(thong_bao, "HOP_THU", [])
    monkeypatch.setattr(vong_21h, "DON_DEMO", True)
    for d in (zalo._SAI, thong_bao._NCC_GAN_NHAT, xu_ly._CHO_NHAP_SO):
        d.clear()
    zalo._DA_NHAN.clear()
    luu_tru.ghi_bang("DonDeXuat", luu_tru.doc_bang("DonDeXuat").iloc[0:0])
    luu_tru.ghi_bang("TinNhanNCC", luu_tru.doc_bang("TinNhanNCC").iloc[0:0])

    class Zalo:
        ra, n, hong = [], 0, None

        def goi(self, ham, d, cho=20):
            if self.hong:
                return self.hong
            self.ra.append((d["chat_id"], d["text"]))
            return {"ok": True, "result": {"message_id": "x", "date": 1}}

        def nhan(self, chu, ai="an", ten="Anh An"):      # đúng khuôn trong tài liệu getUpdates của Zalo
            self.n += 1
            zalo.nhan({"event_name": "message.text.received", "message": {
                "message_id": f"m{self.n}", "date": 1750316131602, "message_type": "CHAT_TEXT",
                "from": {"id": ai, "display_name": ten, "is_bot": False}, "chat": {"id": ai, "chat_type": "PRIVATE"}, "text": chu}})
    m = Zalo()
    m.ra = []
    monkeypatch.setattr(zalo, "_goi", m.goi)
    return m


def _duyet():
    xu_ly.xu_ly_chu("chạy ngay")
    xu_ly.xu_ly_chu("sửa bột 300")
    return xu_ly.xu_ly_nut("duyet:D20220703")


def test_lam_quen_roi_chay_tron(z):
    moi = dict(zalo.loi_moi())
    assert len(moi) == 4 and zalo.ma_moi("NCC01") in moi["Phú Hưng"] and "bi-mat" not in str(moi)
    assert "chưa kết nối Zalo" in _duyet()                                  # chưa quen thì nói rõ, không giả vờ đã gửi
    z.nhan("chào")
    assert "nhắn mã 6 số" in z.ra[-1][1]
    for ma in ("NCC01", "NCC02", "NCC03"):                                  # 1 Zalo đóng nhiều vai để test
        z.nhan(zalo.ma_moi(ma))
    assert "đã kết nối Zalo" in thong_bao.HOP_THU[-1]["tin"] and "Anh An" in thong_bao.HOP_THU[-1]["tin"]
    assert len(zalo.loi_moi()) == 1

    luu_tru.ghi_bang("DonDeXuat", luu_tru.doc_bang("DonDeXuat").iloc[0:0])
    luu_tru.ghi_bang("TinNhanNCC", luu_tru.doc_bang("TinNhanNCC").iloc[0:0])
    z.ra.clear()
    assert "Đã gửi:\n• Phú Hưng (2 món)\n• Bơ Sữa Minh Anh (1 món)" in _duyet()
    assert len(z.ra) == 2 and "Bột mì số 11: 300 kg" in z.ra[0][1]
    z.nhan("Phú Hưng xác nhận")
    assert "Phú Hưng xác nhận" in thong_bao.HOP_THU[-1]["tin"]
    z.nhan("Minh Anh hết bơ lạt rồi")
    tin = thong_bao.HOP_THU[-1]
    assert "Đại Phát" in tin["tin"] and tin["nut"]
    assert "Đã đặt Tổng hợp Đại Phát" in xu_ly.xu_ly_nut("doi_ncc:D20220703:NL02:NCC03")
    assert "Bơ lạt" in z.ra[-1][1]


def test_nguoi_la_va_do_ma(z):
    for i in range(12):
        z.nhan(f"{i:06d}", ai="la", ten="Kẻ lạ")
    assert len(z.ra) <= 6 and not zalo.danh_ba()                            # dò mã bị khóa, không tốn lượt bot
    z.nhan(zalo.ma_moi("NCC01"), ai="la")
    assert not zalo.danh_ba() and not thong_bao.HOP_THU


def test_tin_lap_va_loi_zalo(z):
    z.nhan(zalo.ma_moi("NCC01"))
    so = len(thong_bao.HOP_THU)
    z.n -= 1
    z.nhan(zalo.ma_moi("NCC01"))                                            # Zalo đưa lại đúng tin cũ
    assert len(thong_bao.HOP_THU) == so
    z.hong = {"ok": False, "error_code": 429, "description": "quota"}
    assert thong_bao._gui_ncc("NCC01", "x") is False and "hết lượt" in thong_bao.LY_DO_NCC


def test_mat_mang_khong_lo_token(monkeypatch, capsys):
    monkeypatch.setattr(cau_hinh, "ZALO_BOT_TOKEN", "9:bi-mat")

    def dut(url, **_k):
        raise zalo.requests.ConnectionError(url)
    monkeypatch.setattr(zalo.requests, "post", dut)
    assert "mạng tới Zalo" in zalo.gui("a", "b")
    with pytest.raises(ConnectionError) as loi:
        zalo._goi("getMe", {})
    assert "bi-mat" not in str(loi.value)


def test_mang_chap_chon_thi_thu_lai(monkeypatch):
    """Tối 29/12 mạng rớt một nhịp là cả đơn báo lỗi. Chưa bắt tay được thì thử lại; đã nối rồi mới đứt thì KHÔNG, kẻo gửi trùng."""
    from urllib3.exceptions import MaxRetryError, NameResolutionError
    monkeypatch.setattr(zalo.time, "sleep", lambda _s: None)
    goi = []

    class Duoc:
        def json(self):
            return {"ok": True}

    def chap_chon(url, **_k):
        goi.append(1)
        if len(goi) < 3:
            raise zalo.requests.ConnectionError(MaxRetryError(None, "/", NameResolutionError("h", None, OSError())))
        return Duoc()
    monkeypatch.setattr(zalo.requests, "post", chap_chon)
    assert zalo.gui("a", "b") is None and len(goi) == 3

    goi.clear()

    def dut_giua_chung(url, **_k):
        goi.append(1)
        raise zalo.requests.ReadTimeout("x")
    monkeypatch.setattr(zalo.requests, "post", dut_giua_chung)
    assert "có thể đã đi" in zalo.gui("a", "b") and len(goi) == 1
