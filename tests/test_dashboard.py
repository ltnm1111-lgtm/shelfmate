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


def _mo_man(man):
    pytest.importorskip("plotly")
    from streamlit.testing.v1 import AppTest
    ma = f"""
import sys
sys.path.insert(0, {str(cau_hinh.THU_MUC_GOC / "dashboard")!r})
import streamlit as st
import trang_ket_qua
trang_ket_qua.hien_thi()
"""
    a = AppTest.from_string(ma, default_timeout=120)
    a.session_state["man"] = man
    a.run()
    assert not a.exception and not a.warning and not a.error, [x.value for x in a.warning]
    return a


def _chu(a):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", " ".join(m.value for m in a.markdown)))


@pytest.mark.parametrize("man, phai_co", [
    (1, ["51,6 triệu", "31,5 triệu"]),
    (2, ["770 cái", "AI học máy", "Bấm Duyệt", "Chụp hóa đơn"]),
    (3, ["89 đêm: không đêm nào hụt món gì", "Đêm T4 13/07"]),
    (4, ["0 lượt", "72 lượt", "51,6 triệu", "6,6 triệu", "31,5 triệu", "Nói thẳng"]),
    (5, ["19,0%", "30,1%", "Đơn sai bị chặn", "Kaggle", "2 so với 63", "không phải từ AI"]),
])
def test_trang_ket_qua(man, phai_co):
    chu = _chu(_mo_man(man))
    for c in phai_co:
        assert c in chu, (man, c)


def test_bam_tiep_di_tung_man_mot():
    """Từng lỗi: bấm Tiếp ở màn 4 nhảy qua luôn màn 5 vì hai nút trùng khóa."""
    a = _mo_man(1)
    for man in (2, 3, 4, 5):
        a.button(key="man_sau").click().run()
        assert a.session_state["man"] == man and not a.exception
    assert "Cái gì thật, cái gì giả định" in _chu(a)


def test_man_chay_thu_mo_duoc_ca_dem_khong_dat_gi():
    a = _mo_man(3)
    trong = next(r["ngay"] for r in __import__("chung").nhat_ky_89_dem() if not r["don"])
    a.session_state["dem_xem"] = trong
    a.run()
    assert not a.exception and not any("hụt kế tiếp" in b.label for b in a.button)      # không đêm nào hụt thì ẩn nút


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


def test_nut_toi_21h(monkeypatch):
    """Demo: chưa chạy tối nay thì nút đầu là "Tới 21h"; bấm xong có đơn và nút đổi thành "Sang ngày mai"."""
    pytest.importorskip("plotly")
    import luu_tru
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(cau_hinh, "DANG_DEMO", True)
    monkeypatch.setattr(cau_hinh, "MA_WEB", "")
    monkeypatch.setenv("SHELFMATE_CHAT", "1")
    luu_tru.ghi_bang("DonDeXuat", luu_tru.doc_bang("DonDeXuat").iloc[0:0])
    luu_tru.ghi_bang("NhatKy", luu_tru.doc_bang("NhatKy").iloc[0:0])
    st.cache_data.clear()
    a = AppTest.from_string(f"""
import sys
sys.path.insert(0, {str(cau_hinh.THU_MUC_GOC / "dashboard")!r})
import trang_chu_quan
trang_chu_quan.hien_thi()
""", default_timeout=120).run()
    assert "Bấm “Tới 21h”" in _chu(a)
    a.button(key="toi_21h").click().run()
    assert not a.exception and len(luu_tru.doc_bang("DonDeXuat")) > 3
    assert any("Sang ngày mai" in b.label for b in a.button)
