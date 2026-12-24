"""Hai trang Dashboard mở được, không ô nào báo lỗi, và số khớp với lần chạy agent thật."""
import re

import pytest

import cau_hinh
import vong_21h

APP = str(cau_hinh.THU_MUC_GOC / "dashboard" / "app.py")


def _mo(trang=None):
    pytest.importorskip("plotly")
    from streamlit.testing.v1 import AppTest
    ma = f"""
import runpy, sys
sys.path.insert(0, {str(cau_hinh.THU_MUC_GOC / "dashboard")!r})
import streamlit as st
import {trang}
{trang}.hien_thi()
"""
    a = AppTest.from_string(ma, default_timeout=120).run()
    assert not a.exception and not a.warning and not a.error, [x.value for x in a.warning]
    return re.sub(r"<[^>]+>", " ", " ".join(m.value for m in a.markdown))


def test_trang_ket_qua():
    chu = _mo("trang_ket_qua")
    assert "12 vs 14" in chu and "28,5 triệu" in chu and "4,5 triệu" in chu
    assert "50" not in re.findall(r"(\d+) vs", chu)          # không còn số mô phỏng cũ


def test_trang_chu_quan_co_don_bi_chan(monkeypatch):
    monkeypatch.setattr(vong_21h, "DON_DEMO", True)
    monkeypatch.setattr(vong_21h, "gui", lambda *a, **k: None)
    vong_21h.chay_vong()
    import streamlit as st
    st.cache_data.clear()
    chu = _mo("trang_chu_quan")
    assert "Chưa nên duyệt đơn này" in chu and "20,4 triệu" in chu and "138%" in chu


def test_trang_chu_quan_sau_khi_gui_don(monkeypatch):
    import luu_tru
    import streamlit as st
    don = luu_tru.doc_bang("DonDeXuat")
    don["trang_thai"] = "da_gui"
    luu_tru.ghi_bang("DonDeXuat", don)
    st.cache_data.clear()
    chu = _mo("trang_chu_quan")
    assert "Đã gửi đơn 3 món" in chu and "Sắp hết · đã đặt bù" in chu
    don["trang_thai"] = "da_duyet"                             # duyệt rồi nhưng tin chưa tới NCC
    luu_tru.ghi_bang("DonDeXuat", don)
    st.cache_data.clear()
    chu = _mo("trang_chu_quan")
    assert "3 món chưa gửi được" in chu and "Đã gửi đơn" not in chu


def test_khung_chat_web(monkeypatch):
    """Bấm và nhắn trong khung chat = đúng 3 hàm của bot; tin không chạy qua Telegram."""
    import sys
    from streamlit.testing.v1 import AppTest
    import thong_bao
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    monkeypatch.setattr(cau_hinh, "MA_WEB", "1234")
    monkeypatch.setattr(thong_bao, "CHU_TREN_WEB", True)
    monkeypatch.setattr(vong_21h, "DON_DEMO", True)
    monkeypatch.setattr(thong_bao, "HOP_THU", [])
    import luu_tru
    luu_tru.ghi_bang("DonDeXuat", luu_tru.doc_bang("DonDeXuat").iloc[0:0])
    luu_tru.ghi_bang("TinNhanNCC", luu_tru.doc_bang("TinNhanNCC").iloc[0:0])
    sys.path.insert(0, str(cau_hinh.THU_MUC_GOC / "dashboard"))
    a = AppTest.from_string("import khung_chat; khung_chat.hien()", default_timeout=60).run()
    a.button[0].click().run()
    assert not a.chat_input                                    # chưa nhập mã thì chưa chat được
    a.text_input(key="chat_ma").input("sai").run()
    assert not a.chat_input
    a.text_input(key="chat_ma").input("1234").run()
    a.chat_input[0].set_value("chạy ngay").run()
    assert not a.exception
    assert "20,4 triệu" in thong_bao.HOP_THU[-1]["tin"]
    next(b for b in a.button if b.label == "✅ Duyệt").click().run()
    assert "chưa duyệt được" in thong_bao.HOP_THU[-1]["tin"]
