"""Chạy trọn kịch bản demo 2 điện thoại qua đúng bộ xử lý Telegram (mạng giả, AI giả)."""
import asyncio
import json
import shutil

import pytest

import cau_hinh
import luu_tru
import thong_bao
import vong_21h
from bot import xu_ly

CHU, NCC, LA = 111, 222, 999


class May:
    """Giả lập Telegram: ghi lại mọi tin bot gửi, và gửi tin/nút/ảnh vào bot."""

    def __init__(self, mp):
        from telegram.ext import Application
        self.tin, self.so, self.up = [], 1000, 0
        mp.setattr(thong_bao.requests, "post", self._post)
        mp.setattr("telegram.request.HTTPXRequest.do_request", self._do_request)
        mp.setattr(Application, "run_polling", lambda app, *a, **k: setattr(self, "app", app))
        thong_bao.chay_bot(xu_ly.xu_ly_nut, xu_ly.xu_ly_anh, xu_ly.xu_ly_chu,
                           viec_hen_gio=[("21:00", vong_21h.chay_vong)])

    def _ghi(self, d):
        assert str(d.get("text", "")).strip(), "Telegram không nhận tin rỗng"
        self.so += 1
        self.tin.append((int(d["chat_id"]), d["text"], str(d.get("reply_markup") or "")))
        return {"message_id": self.so, "date": 0, "chat": {"id": int(d["chat_id"]), "type": "private"}}

    def _post(self, url, data=None, **_):
        kq = {"ok": True, "result": self._ghi(data)}
        return type("R", (), {"ok": True, "text": "", "json": lambda s: kq})()

    async def _do_request(self, url, method, request_data=None, **_):
        ham = url.rsplit("/", 1)[-1]
        d = request_data.parameters if request_data else {}
        if ham == "getMe":
            kq = {"id": 1, "is_bot": True, "first_name": "S", "username": "s_bot"}
        elif ham == "sendMessage":
            kq = self._ghi(d)
        else:
            kq = True
        return 200, json.dumps({"ok": True, "result": kq}).encode()

    def _dua(self, goi):
        from telegram import Update
        self.up += 1
        loi = []

        async def chay():
            async def bat(_u, ctx):
                loi.append(ctx.error)
            self.app.add_error_handler(bat)
            await self.app.bot.initialize()
            self.app._initialized = True
            await self.app.process_update(Update.de_json({"update_id": self.up, **goi}, self.app.bot))
        truoc = len(self.tin)
        asyncio.run(chay())
        assert not loi, loi
        return self.tin[truoc:]

    def _msg(self, ai, **k):
        self.so += 1
        return {"message_id": self.so, "date": 0, "chat": {"id": ai, "type": "private"},
                "from": {"id": ai, "is_bot": False, "first_name": "x"}, **k}

    def nhan(self, ai, chu):
        k = {"entities": [{"type": "bot_command", "offset": 0, "length": len(chu)}]} if chu[0] == "/" else {}
        return self._dua({"message": self._msg(ai, text=chu, **k)})

    def bam(self, ai, ma):
        return self._dua({"callback_query": {"id": "1", "chat_instance": "1", "data": ma,
                          "from": {"id": ai, "is_bot": False, "first_name": "x"},
                          "message": self._msg(ai, text="x")}})


@pytest.fixture
def may(monkeypatch, tmp_path):
    sao = tmp_path / "q.xlsx"
    shutil.copyfile(cau_hinh.FILE_EXCEL, sao)
    for ten, gt in {"FILE_EXCEL": sao, "AI_GIA": True, "TELEGRAM_TOKEN": "1:a", "TELEGRAM_CONSOLE": False,
                    "NGAY_GIA_LAP": "2022-07-03", "TELEGRAM_CHAT_ID": str(CHU),
                    "ZALO_BOT_TOKEN": "",      # máy có Zalo thật thì tin không đi đường Telegram giả
                    "TELEGRAM_NCC_CHAT_IDS": {f"NCC0{i}": str(NCC) for i in range(1, 5)}}.items():
        monkeypatch.setattr(cau_hinh, ten, gt)
    monkeypatch.setattr(thong_bao, "gui_ncc", thong_bao._gui_ncc)
    monkeypatch.setattr(vong_21h, "DON_DEMO", True)
    xu_ly._CHO_NHAP_SO.clear()
    thong_bao._TIN_NCC.clear()
    thong_bao._NCC_GAN_NHAT.clear()
    return May(monkeypatch)


def _don(ma="D20220703"):
    d = luu_tru.doc_bang("DonDeXuat")
    return d[d["ma_don"] == ma].set_index("ma_nl")


def test_kich_ban_demo(may):
    # 1. Đơn 21h bị chặn, bấm Duyệt bị từ chối, không tin nào tới NCC
    ra = may.nhan(CHU, "chạy ngay")
    assert len(ra) == 1 and "cần sửa trước khi duyệt" in ra[0][1] and "duyet:D20220703" in ra[0][2]
    ra = may.bam(CHU, "duyet:D20220703")
    assert "chưa duyệt được" in ra[0][1] and {x[0] for x in ra} == {CHU}
    # 2. Sửa món bằng nút: 900 → 300kg
    assert "suamot:D20220703:NL01" in may.bam(CHU, "suamon:D20220703")[0][2]
    may.bam(CHU, "suamot:D20220703:NL01")
    ra = may.nhan(CHU, "300")
    assert "từ 900 thành 300 kg" in ra[0][1] and "53%" in ra[0][1]
    # 3. Duyệt: tin bay sang máy NCC, mỗi NCC một tin
    ra = may.bam(CHU, "duyet:D20220703")
    sang_ncc = [x[1] for x in ra if x[0] == NCC]
    assert len(sang_ncc) == 2 and "Bột mì số 11: 300 kg" in sang_ncc[0] and "sáng 04/07" in sang_ncc[0]
    assert "Đã duyệt" in ra[-1][1] and set(_don()["trang_thai"]) == {"da_gui"}
    # 4. NCC báo hết bơ → chủ quán nhận gợi ý Đại Phát
    ra = may.nhan(NCC, "Bơ lạt hết rồi")
    assert {x[0] for x in ra} == {CHU} and "Đại Phát" in ra[0][1] and "225.000đ" in ra[0][1]
    assert "doi_ncc:D20220703:NL02:NCC03" in ra[0][2]
    # 5. Bấm Đặt → đơn mới sang Đại Phát, dòng cũ bỏ
    ra = may.bam(CHU, "doi_ncc:D20220703:NL02:NCC03")
    assert any(x[0] == NCC and "Đại Phát" in x[1] and "Bơ lạt" in x[1] for x in ra)
    assert _don().loc["NL02", "trang_thai"] == "da_bo"
    assert _don("D20220703-2").loc["NL02", "trang_thai"] == "da_gui"
    # 6. Hỏi tiền tuần (nút cố định) và câu bẫy
    assert "đã chi 7,6 triệu" in may.nhan(CHU, xu_ly.NUT_DAY[1])[0][1]
    assert "không có sữa" in may.nhan(CHU, "sao đặt nhiều sữa")[0][1]
    # 7. 21h chạy lại không được đè đơn đã gửi
    vong_21h.chay_vong()
    assert "đã duyệt rồi" in may.tin[-1][1] and _don().loc["NL01", "trang_thai"] == "da_gui"


def test_nguoi_la_va_ncc_khong_duyet_duoc(may):
    may.nhan(CHU, "chạy ngay")
    for ai in (LA, NCC):
        assert may.bam(ai, "bo:D20220703") == []
    assert set(_don()["trang_thai"]) == {"cho_duyet"}
    assert "chỉ phục vụ chủ quán" in may.nhan(LA, "đơn tối nay")[0][1]


def test_doan_ncc_khi_1_may_dong_nhieu_vai(may):
    may.nhan(CHU, "chạy ngay")
    xu_ly.xu_ly_chu("sửa bột 300")
    may.bam(CHU, "duyet:D20220703")                       # gửi Phú Hưng trước, Minh Anh sau
    doan = lambda chu, goc=None: thong_bao.doan_ncc(str(NCC), chu, goc)
    assert doan("Bột chỉ còn 20kg thôi") == "NCC01"
    assert doan("bot mi het roi") == "NCC01"
    assert doan("bo het roi chi oi") == "NCC02"
    assert doan("ok chị") == "NCC02"                      # không nêu món → NCC được gửi gần nhất
    goc = next(k[1] for k, v in thong_bao._TIN_NCC.items() if v == "NCC01")
    assert doan("ok chị", goc) == "NCC01"                 # trả lời thẳng vào tin của Phú Hưng


def test_vong_that_khong_demo(may, monkeypatch):
    monkeypatch.setattr(vong_21h, "DON_DEMO", False)
    ra = may.nhan(CHU, "chạy ngay")
    assert ra and "Đơn tối 03/07" in ra[0][1]
    assert (_don()["muc"] != "chan").all()


def test_ngan_sach_cong_khai():
    from agents import kiem_soat
    so, nguon = kiem_soat.ngan_sach_tuan(cau_hinh.date(2022, 7, 3))
    assert so == 14_794_227 and "30%" in nguon
    assert kiem_soat.da_chi_tuan(cau_hinh.date(2022, 7, 3)) == 0


def test_hoa_don_dung_sai_bam_lai_va_bat_lai_bot(may):
    def gui_anh():
        assert xu_ly.xu_ly_anh(b"anh") == ""
        return may.tin[-1][2].split("dung:")[1].split('"')[0]
    ma = gui_anh()
    assert "Đã ghi 1 dòng" in may.bam(CHU, f"dung:{ma}")[0][1]
    assert "đã ghi vào kho rồi" in may.bam(CHU, f"sai:{ma}")[0][1]
    assert len(luu_tru.doc_bang("NhapKho")) == 1
    ma = gui_anh()
    assert "chưa ghi kho" in may.bam(CHU, f"sai:{ma}")[0][1]
    assert "đã bấm Sai" in may.bam(CHU, f"dung:{ma}")[0][1]
    ma = gui_anh()
    xu_ly._CHO_XAC_NHAN.clear()                           # như vừa tắt bật bot
    assert "khởi động lại" in may.bam(CHU, f"dung:{ma}")[0][1]
    assert len(luu_tru.doc_bang("NhapKho")) == 1


def test_mot_noi_loi_van_nhan_noi_khac(may, monkeypatch):
    """Nhà đầu tiên rớt mạng thì các nhà sau vẫn phải nhận được đơn."""
    monkeypatch.setitem(cau_hinh.TELEGRAM_NCC_CHAT_IDS, "NCC01", "")
    may.nhan(CHU, "chạy ngay")
    may.bam(CHU, "suamot:D20220703:NL01")
    may.nhan(CHU, "300")
    ra = may.bam(CHU, "duyet:D20220703")[-1][1]
    assert "Đã gửi: Bơ Sữa Minh Anh" in ra and "Chưa gửi được: Phú Hưng" in ra and "Lý do: " in ra
    tt = _don().groupby("ma_ncc")["trang_thai"].first().to_dict()
    assert tt["NCC01"] == "da_duyet" and tt["NCC02"] == "da_gui"


def test_ncc_xac_nhan_khong_can_ai_va_thieu_may(may, monkeypatch):
    from agents import lien_lac_ncc

    def cam(*_a, **_k):
        raise AssertionError("câu đồng ý ngắn không được gọi AI")
    monkeypatch.setitem(cau_hinh.TELEGRAM_NCC_CHAT_IDS, "NCC02", "")      # Minh Anh chưa có máy
    may.nhan(CHU, "chạy ngay")
    may.bam(CHU, "suamot:D20220703:NL01")
    may.nhan(CHU, "300")
    ra = may.bam(CHU, "duyet:D20220703")
    assert "Đã gửi: Phú Hưng (2 món)" in ra[-1][1] and "Chưa gửi được: Bơ Sữa Minh Anh" in ra[-1][1]
    monkeypatch.setattr(lien_lac_ncc.goi_ai, "hoi", cam)
    ra = may.nhan(NCC, "xác nhận")
    assert ra == [(CHU, "<b>✅ Phú Hưng xác nhận giao sáng 04/07.</b>", "")]
    for tin in ("ok chị", "dạ em xác nhận đơn nha chị", "Ok mai em giao nha", "vâng ạ"):
        assert lien_lac_ncc.phan_loai(tin)["loai"] == "xac_nhan", tin
    monkeypatch.undo()
    for tin in ("em không xác nhận được", "ok nhưng mốt mới giao", "ok chị, chỉ còn 20kg", "giao mai", "đơn nào chị"):
        assert lien_lac_ncc._tu_khoa(tin) is None, tin


def test_1_acc_dong_2_ncc_ghi_ten(may, monkeypatch):
    """Đúng tình huống Mẫn gặp 24/12: 1 acc nhắn thay cho 2 NCC, không được gọi AI."""
    from agents import lien_lac_ncc
    may.nhan(CHU, "chạy ngay")
    may.bam(CHU, "suamot:D20220703:NL01")
    may.nhan(CHU, "300")
    may.bam(CHU, "duyet:D20220703")

    def cam(*_a, **_k):
        raise AssertionError("không được gọi AI")
    monkeypatch.setattr(lien_lac_ncc.goi_ai, "hoi", cam)
    assert "Phú Hưng xác nhận giao sáng 04/07" in may.nhan(NCC, "Phú Hưng xác nhận")[0][1]
    ra = may.nhan(NCC, "Minh Anh hết bơ lạt rồi")
    assert "Minh Anh báo HẾT bơ lạt" in ra[0][1] and "Đại Phát" in ra[0][1]
    assert "Phú Hưng báo HẾT bột mì" in may.nhan(NCC, "phu hung: het bot mi roi chi")[0][1]
    for tin in ("sắp hết bơ rồi", "hết bơ, còn 2kg thôi", "em giao hết bơ rồi nha", "hết bơ với sữa rồi"):
        assert lien_lac_ncc._tu_khoa(tin) is None, tin


def test_ghi_nen_xuong_dung_file(may):
    may.nhan(CHU, "chạy ngay")
    may.bam(CHU, "bo:D20220703")
    luu_tru.ghi_het()
    import pandas as pd
    dia = pd.read_excel(cau_hinh.FILE_EXCEL, sheet_name="DonDeXuat")
    assert len(dia) == 3 and set(dia["trang_thai"]) == {"da_bo"}
    dia["trang_thai"] = "cho_duyet"                       # sửa tay file khi bot đang chạy
    import time
    time.sleep(0.6)
    luu_tru.ghi_het()
    luu_tru._ghi_dia(cau_hinh.FILE_EXCEL, {"DonDeXuat": dia})
    assert set(_don()["trang_thai"]) == {"cho_duyet"}


def test_ai_treo_thi_bo_qua(monkeypatch, tmp_path):
    import goi_ai
    dong_ho = [0.0]
    from types import SimpleNamespace                     # đồng hồ giả chỉ cho goi_ai
    monkeypatch.setattr(goi_ai, "time", SimpleNamespace(
        time=lambda: dong_ho[0], sleep=lambda s: dong_ho.__setitem__(0, dong_ho[0] + s)))
    for k, v in {"AI_GIA": False, "AI_NHO": False, "GEMINI_API_KEY": "x", "MISTRAL_API_KEY": "", "GROQ_API_KEY": "",
                 "OPENROUTER_API_KEY": "", "GEMINI_MODELS": ["flash", "flash-lite"]}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    goi = []

    def treo(_c, _a, _m, _t, model):
        goi.append(model)
        dong_ho[0] += 12
        raise RuntimeError("503 UNAVAILABLE")
    monkeypatch.setattr(goi_ai, "_gemini", treo)
    with pytest.raises(goi_ai.LoiAI):
        goi_ai.hoi("x")
    assert goi[0] == "flash-lite" and dong_ho[0] <= 35


def test_gui_ncc_hong_thi_noi_ro_ly_do(may, monkeypatch):
    may.nhan(CHU, "chạy ngay")
    may.bam(CHU, "suamot:D20220703:NL01")
    may.nhan(CHU, "300")
    that = thong_bao.requests.post

    def hong(url, data=None, **k):
        if str(data["chat_id"]) == str(NCC):
            return type("R", (), {"ok": False, "text": '{"ok":false,"description":"Bad Request: chat not found"}'})()
        return that(url, data=data, **k)
    monkeypatch.setattr(thong_bao.requests, "post", hong)
    ra = may.bam(CHU, "duyet:D20220703")[-1][1]
    assert "Lý do: số Chat ID của máy nhà cung cấp sai" in ra
    assert set(_don()["trang_thai"]) == {"da_duyet"}

    monkeypatch.setitem(cau_hinh.TELEGRAM_NCC_CHAT_IDS, "NCC04", "")
    assert thong_bao._gui_ncc("NCC04", "x") is False and "chưa khai số máy" in thong_bao.LY_DO_NCC

    def dut_mang(*_a, **_k):
        raise thong_bao.requests.ConnectionError("https://api.telegram.org/bot1:a/sendMessage")
    monkeypatch.setattr(thong_bao.requests, "post", dut_mang)
    assert thong_bao._gui_ncc("NCC01", "x") is False and "mạng" in thong_bao.LY_DO_NCC
    assert not luu_tru.doc_bang("NhatKy")["chi_tiet"].astype(str).str.contains("bot1:a").any()   # không lộ token
