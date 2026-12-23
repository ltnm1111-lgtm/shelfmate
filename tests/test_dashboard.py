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
