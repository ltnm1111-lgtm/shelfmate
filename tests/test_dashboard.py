"""Các trang Dashboard mở được, không ô nào báo lỗi, và số khớp với lần chạy agent thật."""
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


def _chu(a):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", " ".join(m.value for m in a.markdown)))


def test_trang_ket_qua():
    """Một trang gom đủ bằng chứng, và vẫn nói thẳng chỗ nào là giả định."""
    chu = _mo("trang_ket_qua")
    for c in ("0 lượt", "72 lượt", "51,6 triệu", "6,6 triệu", "31,5 triệu", "Nói thẳng", "19,0%", "30,1%", "đơn sai bị chặn", "Kaggle", "2 so với 63", "không phải từ AI"):
        assert c in chu, c


def test_trang_dau():
    chu = _mo("trang_dau")
    assert "soạn sẵn mỗi tối" in chu and "72" in chu and "6,6 triệu" in chu and "giá nguyên liệu là giả định" in chu


def test_tiem_3d_dung_dung_buoc_dang_cho(monkeypatch):
    """Cảnh 3D phải theo việc thật: chờ duyệt thì dừng ở chủ quán, chưa duyệt thì không diễn cảnh gửi tin."""
    from datetime import timedelta

    import luu_tru
    monkeypatch.syspath_prepend(str(cau_hinh.THU_MUC_GOC / "dashboard"))
    import canh_3d
    import streamlit as st
    monkeypatch.setattr(vong_21h, "gui", lambda *a, **k: None)
    for bang in ("DonDeXuat", "NhatKy"):
        luu_tru.ghi_bang(bang, luu_tru.doc_bang(bang).iloc[0:0])
    nay = cau_hinh.hom_nay()
    st.cache_data.clear()
    assert canh_3d.dem_nay(nay) == {}                          # chưa chạy 21h, chưa có hàng về: không có gì dở
    don = vong_21h.chay_vong(nay)
    st.cache_data.clear()
    r = canh_3d.dem_nay(nay)
    assert r["dung"] == "chu" and len(r["don"]) == len(don) and not r["nhan"]
    d = canh_3d.du_lieu(r, {})
    assert len(d["lich_su"]) == 7 and all(v > 0 for v in d["lich_su"]) and len(d["luat"]) == 4 and "do" not in d["luat"]
    assert ("y" in d["luat"]) == bool(d["luu_y"]) and "ngày tới cần" in d["vi_du"]
    b = luu_tru.doc_bang("DonDeXuat")
    luu_tru.ghi_bang("DonDeXuat", b.assign(trang_thai="da_duyet"))
    r = canh_3d.dem_nay(nay)
    assert r["dung"] == "lien" and r["chua_gui"]               # duyệt rồi mà tin chưa đi thì nói thật
    luu_tru.ghi_bang("DonDeXuat", b.assign(trang_thai="da_gui"))
    assert not canh_3d.dem_nay(nay)["chua_gui"]
    assert canh_3d.dem_nay(nay + timedelta(days=1))["dung"] == "kho"          # sáng hôm sau: hàng về, chờ hóa đơn
    luu_tru.ghi_bang("DonDeXuat", b.assign(trang_thai="cho_duyet", muc="chan", ly_do_soat="Tổng chi tuần 20 triệu = 138% ngân sách"))
    r = canh_3d.dem_nay(nay)
    assert r["dung"] == "soat" and canh_3d.du_lieu(r, {})["luat"] == ["on", "do", "on", "on"]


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
    # Nút về tối 3/7 luôn có, kể cả khi đang ở đúng tối 3/7; bấm thì hỏi lại chứ chưa xóa gì
    n = len(luu_tru.doc_bang("DonDeXuat"))
    a.button(key="ve_dau").click().run()
    assert not a.exception and a.button(key="chay_lai") and len(luu_tru.doc_bang("DonDeXuat")) == n


def test_ngay_mai_va_kho_khop_so(tmp_path, monkeypatch):
    """Khối Ngày mai cộng đúng bằng dự báo; Excel kho khớp kho trên web; mỗi lối tắt có đúng một chỗ để nhảy tới."""
    import io
    import sys
    from datetime import timedelta

    import pandas as pd
    from streamlit.testing.v1 import AppTest
    thu_muc = str(cau_hinh.THU_MUC_GOC / "dashboard")
    monkeypatch.syspath_prepend(thu_muc)
    a = AppTest.from_string(f"import sys\nsys.path.insert(0, {thu_muc!r})\nimport trang_chu_quan\ntrang_chu_quan.hien_thi()", default_timeout=120).run()
    assert not a.exception and not a.warning, [x.value for x in a.warning]
    html = " ".join(m.value for m in a.markdown)
    neo = re.findall(r'<a href="#([\w-]+)"', html)
    assert {"toi-nay", "ngay-mai", "kho", "ca-tuan"} <= set(neo) and all(html.count(f'id="{n}"') == 1 for n in neo)

    import phieu
    import trang_chu_quan
    nay = cau_hinh.hom_nay()
    me = trang_chu_quan.loi_khuyen(nay)["me"][nay + timedelta(days=1)].fillna(0).round().astype(int)
    so = [int(x.replace(".", "")) for x in re.findall(r'class="lam-so">([\d.]+)<', html)]
    assert sorted(so) == sorted(me) and f'{sum(so):,} cái'.replace(",", ".") in html
    kho = trang_chu_quan.kho_hom_nay(nay)
    x = pd.read_excel(io.BytesIO(phieu.excel_kho(kho, nay)), header=3).set_index("Mã")
    assert len(x) == len(kho)
    for r in kho.itertuples():
        assert x.at[r.ma_nl, "Đang còn"] == pytest.approx(r.ton, abs=0.006)
