"""Ô ngày đủ dùng: phải khớp với phép cộng trừ tay."""
from datetime import date

from agents import mua_hang
from test_mua_hang import GIA_BOT_MI, dat_du_lieu, tao_du_bao, tao_ton

T3 = date(2022, 7, 5)          # Thứ Ba


def _o(ton, dat, monkeypatch, giao="2022-07-06"):
    dat_du_lieu(monkeypatch, GIA_BOT_MI)
    don = [{"ma_nl": "NL01", "ngay_giao": giao, "so_luong": dat}] if dat else []
    ra = mua_hang.o_ngay(tao_du_bao(T3, {"M01": 70}), tao_ton("NL01", ton), don, T3)   # dùng 7 kg/ngày
    return [x for _, x in ra["NL01"]]


def test_du_toi_dau(monkeypatch):
    assert _o(3, 25, monkeypatch) == ["du"] * 4 + ["sau"]          # 28 kg = đúng 4 ngày
    assert _o(3, 0, monkeypatch)[:2] == ["thieu", "sau"]           # mai thiếu thật, ngày kia đặt tối mai vẫn kịp
    assert _o(40, 0, monkeypatch) == ["du"] * 5


def test_hang_ve_tre_thi_ngay_truoc_do_van_thieu(monkeypatch):
    assert _o(3, 50, monkeypatch, giao="2022-07-07")[0] == "thieu"
