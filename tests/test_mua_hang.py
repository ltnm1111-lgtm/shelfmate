"""Kiểm thử agents/mua_hang.py – 5 tình huống, số tính tay ghi ngay trong chú thích.

Chạy:  python -m pytest tests/test_mua_hang.py -v

Test dùng dữ liệu GIẢ trong bộ nhớ (thay luu_tru.doc_bang) nên không đụng file Excel thật.

Dữ liệu giả dùng chung
  Món M01 dùng 100 g NL01 (bột mì, kg, quy đổi 1000 g/kg, hạn 180 ngày)
       → dự báo 70 cái/ngày = 7 kg/ngày; độ lệch 10 cái = 1 kg/ngày.
  Món M02 dùng 200 g NL02 (sữa, lít, quy đổi 1000 g/lít, hạn 1 ngày)
       → dự báo 70 cái/ngày = 14 lít/ngày; độ lệch 10 cái = 2 lít/ngày.
  NCC01 Phú Hưng : giao 1 ngày, Thứ 2–Thứ 7 (không giao CN), tối thiểu 500.000đ, chiết khấu 5%
  NCC02          : giao 1 ngày, mọi ngày, không tối thiểu, không ưu đãi
  NCC03 Đại Phát : giao 1 ngày, mọi ngày, chỉ là dự phòng
Lịch (2022): 5/7 Thứ Ba · 9/7 Thứ Bảy · 10/7 Chủ nhật · 11/7 Thứ Hai · 12/7 Thứ Ba
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # để import được luu_tru, agents

import luu_tru
from agents import mua_hang

CAC_TRUONG = {"ma_nl", "ten_nl", "ma_ncc", "so_luong", "don_vi", "don_gia", "thanh_tien", "ngay_giao", "ly_do"}

NHA_CUNG_CAP = pd.DataFrame([
    {"ma_ncc": "NCC01", "thoi_gian_giao_ngay": 1, "lich_giao": "Thứ 2–Thứ 7",
     "don_toi_thieu_vnd": 500000, "uu_dai_rieng": "Chiết khấu 5%"},
    {"ma_ncc": "NCC02", "thoi_gian_giao_ngay": 1, "lich_giao": "Thứ 2–Chủ nhật",
     "don_toi_thieu_vnd": 0, "uu_dai_rieng": ""},
    {"ma_ncc": "NCC03", "thoi_gian_giao_ngay": 1, "lich_giao": "Thứ 2–Chủ nhật",
     "don_toi_thieu_vnd": 0, "uu_dai_rieng": float("nan")},
])
NGUYEN_LIEU = pd.DataFrame([
    {"ma_nl": "NL01", "ten_nl": "Bột mì số 11", "don_vi_mua": "kg", "quy_doi_1_don_vi_mua": 1000, "han_dung_ngay": 180},
    {"ma_nl": "NL02", "ten_nl": "Sữa tươi", "don_vi_mua": "lít", "quy_doi_1_don_vi_mua": 1000, "han_dung_ngay": 1},
])
DINH_LUONG = pd.DataFrame([
    {"ma_mon": "M01", "ma_nl": "NL01", "luong_tren_1_mon": 100},
    {"ma_mon": "M02", "ma_nl": "NL02", "luong_tren_1_mon": 200},
])


def gia(ma_nl, ma_ncc, don_gia_vnd, goi):
    return {"ma_nl": ma_nl, "ma_ncc": ma_ncc, "don_gia_vnd": don_gia_vnd, "so_luong_dat_toi_thieu": goi}


def dat_du_lieu(monkeypatch, bang_gia):
    """Thay luu_tru.doc_bang bằng bảng giả."""
    bang = {"NhaCungCap": NHA_CUNG_CAP, "NguyenLieu": NGUYEN_LIEU, "DinhLuong": DINH_LUONG,
            "BangGia": pd.DataFrame(bang_gia)}
    monkeypatch.setattr(luu_tru, "doc_bang", lambda ten: bang[ten].copy())


def tao_du_bao(ngay, mon, do_lech=10):
    """Dự báo 7 ngày từ ngày mai, mỗi ngày bán đều `mon[ma_mon]` cái."""
    return pd.DataFrame([
        {"ngay": ngay + timedelta(days=i), "ma_mon": ma_mon, "du_bao": float(so_cai), "do_lech": float(do_lech)}
        for i in range(1, 8) for ma_mon, so_cai in mon.items()
    ])


def tao_ton(ma_nl, ton, dang_ve=0):
    return pd.DataFrame([{"ma_nl": ma_nl, "ton_hien_tai": float(ton), "dang_ve": float(dang_ve)}])


GIA_BOT_MI = [gia("NL01", "NCC01", 22000, 25), gia("NL01", "NCC02", 21000, 10), gia("NL01", "NCC03", 19000, 10)]


# ===================================================================== (1)
def test_1_ngay_thuong(monkeypatch):
    """Tối Thứ Ba 5/7, bột mì, tồn 3 kg, không có hàng đang về.

    Tính tay:
      NCC01 giá 22.000 trừ 5% = 20.900đ/kg; NCC02 21.000; NCC03 19.000 (dự phòng, bỏ qua)
      → chọn NCC01 (20.900 < 21.000). Hàng về Thứ Tư 6/7; lô sau (đặt tối mai) về Thứ Năm 7/7.
      Tồn 3 kg không đủ tới lô sau → tới lúc đặt. Bột là hàng khô nên đặt đủ 7 ngày (6/7 tới 12/7):
      dùng 49 kg; dự phòng = 1 × √7 = 2,6 kg.
      Cần đặt = 49 + 2,6 − 3 = 48,6 kg → làm tròn lên gói 25 kg = 50 kg.
      Thành tiền = 50 × 20.900 = 1.045.000đ (≥ 500.000 nên không phải bù).
    """
    dat_du_lieu(monkeypatch, GIA_BOT_MI)
    ngay = date(2022, 7, 5)
    don = mua_hang.lap_don(tao_du_bao(ngay, {"M01": 70}), tao_ton("NL01", 3), ngay)

    assert len(don) == 1
    d = don[0]
    assert set(d) == CAC_TRUONG
    assert (d["ma_nl"], d["ten_nl"], d["ma_ncc"], d["don_vi"]) == ("NL01", "Bột mì số 11", "NCC01", "kg")
    assert d["so_luong"] == 50.0
    assert d["don_gia"] == 20900
    assert d["thanh_tien"] == 1045000
    assert d["ngay_giao"] == "2022-07-06"
    assert "Tồn 3 kg" in d["ly_do"]


# ===================================================================== (2)
def test_2a_toi_thu_bay_ton_du_cho_chu_nhat(monkeypatch):
    """Tối Thứ Bảy 9/7, tồn 8 kg. Phú Hưng không giao Chủ nhật.

    Tính tay:
      NCC01: đặt Thứ Bảy → Chủ nhật không giao → hàng về Thứ Hai 11/7.
      Trước khi hàng về phải dùng Chủ nhật 10/7 = 7 kg; tồn 8 ≥ 7 → kịp. Còn dư 8 − 7 = 1 kg.
      Lô sau: đặt Chủ nhật cũng về Thứ Hai (không sau lô này), đặt Thứ Hai mới về Thứ Ba 12/7.
      Hàng khô: đủ 7 ngày kể từ Thứ Hai, cộng Chủ nhật chờ hàng = 8 ngày: dùng 56 kg; dự phòng = 1 × √8 = 2,8 kg.
      Cần đặt = 56 + 2,8 − 8 = 50,8 kg → 3 gói 25 kg = 75 kg. Thành tiền 75 × 20.900 = 1.567.500đ.
      Ngày giao phải là Thứ Hai 2022-07-11 (không phải Chủ nhật).
    """
    dat_du_lieu(monkeypatch, GIA_BOT_MI)
    ngay = date(2022, 7, 9)
    don = mua_hang.lap_don(tao_du_bao(ngay, {"M01": 70}), tao_ton("NL01", 8), ngay)

    assert len(don) == 1
    d = don[0]
    assert d["ma_ncc"] == "NCC01"
    assert d["ngay_giao"] == "2022-07-11"
    assert d["so_luong"] == 75.0
    assert d["thanh_tien"] == 1567500
    assert "Chủ nhật" in d["ly_do"] and "Thứ Hai" in d["ly_do"]


def test_2b_toi_thu_bay_ton_khong_du_cho_chu_nhat(monkeypatch):
    """Tối Thứ Bảy 9/7, tồn chỉ 5 kg (< 7 kg dùng ngày Chủ nhật).

    Tính tay:
      NCC01 về Thứ Hai, trước đó Chủ nhật dùng 7 kg > tồn 5 → KHÔNG kịp.
      NCC02 giao cả Chủ nhật: đặt tối nay, về sáng Chủ nhật 10/7 → kịp (không có ngày nào trước khi hàng về).
      NCC03 rẻ hơn (19.000) nhưng chỉ là dự phòng, và đã có NCC02 kịp → không dùng.
      Hàng khô: đủ 7 ngày kể từ Chủ nhật: dùng 49 kg; dự phòng 1 × √7 = 2,6 kg.
      Cần đặt = 49 + 2,6 − 5 = 46,6 kg → gói 10 kg = 50 kg. Thành tiền 50 × 21.000 = 1.050.000đ
      (NCC02 không có mức đơn tối thiểu).
    """
    dat_du_lieu(monkeypatch, GIA_BOT_MI)
    ngay = date(2022, 7, 9)
    don = mua_hang.lap_don(tao_du_bao(ngay, {"M01": 70}), tao_ton("NL01", 5), ngay)

    assert len(don) == 1
    d = don[0]
    assert d["ma_ncc"] == "NCC02"
    assert d["ngay_giao"] == "2022-07-10"
    assert d["so_luong"] == 50.0
    assert d["don_gia"] == 21000
    assert d["thanh_tien"] == 1050000
    assert "NCC01" in d["ly_do"] and "không kịp" in d["ly_do"]


# ===================================================================== (3)
def test_3_don_duoi_muc_toi_thieu(monkeypatch):
    """Tối Thứ Ba 5/7, tồn 3 kg, nhưng bột mì NCC01 rẻ nên đơn nhỏ.

    Tính tay:
      NCC01 giá 8.000 trừ 5% = 7.600đ/kg (NCC02 21.000, NCC03 19.000) → chọn NCC01, gói 25 kg.
      Cần đặt đủ 7 ngày = 49 + 2,6 − 3 = 48,6 kg → 50 kg. Thành tiền = 50 × 7.600 = 380.000đ < 500.000đ.
      Thiếu 120.000đ. Một gói trị 25 × 7.600 = 190.000đ ≥ 120.000 → bù 1 gói.
      Kết quả: 50 + 25 = 75 kg; thành tiền = 75 × 7.600 = 570.000đ.
    """
    gia_bot_mi = [gia("NL01", "NCC01", 8000, 25), gia("NL01", "NCC02", 21000, 10), gia("NL01", "NCC03", 19000, 10)]
    dat_du_lieu(monkeypatch, gia_bot_mi)
    ngay = date(2022, 7, 5)
    don = mua_hang.lap_don(tao_du_bao(ngay, {"M01": 70}), tao_ton("NL01", 3), ngay)

    assert len(don) == 1
    d = don[0]
    assert d["ma_ncc"] == "NCC01"
    assert d["don_gia"] == 7600
    assert d["so_luong"] == 75.0
    assert d["thanh_tien"] == 570000
    assert d["thanh_tien"] >= 500000
    assert "tối thiểu" in d["ly_do"]


# ===================================================================== (4)
def test_4_nguyen_lieu_sap_het_han(monkeypatch):
    """Tối Thứ Ba 5/7, sữa tươi hạn dùng 1 ngày, tồn 0, gói 15 lít.

    Tính tay:
      NCC01 giá 40.000 trừ 5% = 38.000đ/lít (NCC02 41.000, NCC03 42.000) → chọn NCC01.
      Hàng về Thứ Tư 6/7, lô sau về Thứ Năm 7/7 → phủ 1 ngày: dùng 14 lít; dự phòng = 2 × √1 = 2 lít.
      Cần đặt = 14 + 2 − 0 = 16 lít → làm tròn lên: 2 gói = 30 lít.
      Hạn dùng 1 ngày: lô nhận 6/7 dùng được tới 7/7 → 2 ngày × 14 = 28 lít. 30 > 28 → dùng không kịp.
      Cắt xuống số gói nguyên vừa đủ: 28 ÷ 15 = 1,87 → 1 gói = 15 lít.
      Thành tiền = 15 × 38.000 = 570.000đ (≥ 500.000 nên không phải bù).
    """
    gia_sua = [gia("NL02", "NCC01", 40000, 15), gia("NL02", "NCC02", 41000, 10), gia("NL02", "NCC03", 42000, 10)]
    dat_du_lieu(monkeypatch, gia_sua)
    ngay = date(2022, 7, 5)
    don = mua_hang.lap_don(tao_du_bao(ngay, {"M02": 70}), tao_ton("NL02", 0), ngay)

    assert len(don) == 1
    d = don[0]
    assert d["ma_nl"] == "NL02" and d["don_vi"] == "lít"
    assert d["ma_ncc"] == "NCC01"
    assert d["so_luong"] == 15.0          # nếu không cắt theo hạn dùng sẽ là 30.0
    assert d["don_gia"] == 38000
    assert d["thanh_tien"] == 570000
    assert d["ngay_giao"] == "2022-07-06"
    assert "hạn dùng" in d["ly_do"]


# ===================================================================== (5)
def test_5_ton_kho_da_du(monkeypatch):
    """Tối Thứ Ba 5/7. Cần phủ 1 ngày: dùng 7 kg + dự phòng 1 kg = 8 kg.

    Tính tay:
      (a) Tồn 20 kg: 8 − 20 = −12 ≤ 0 → không cần đặt → danh sách rỗng.
      (b) Tồn 3 kg + đang về 17 kg = 20 kg: giống (a) → cũng rỗng (hàng đang về được tính).
      (c) Đối chứng: tồn 7 kg, đang về 0: 8 − 7 = 1 > 0 → phải có đúng 1 dòng (không đặt thừa, cũng không bỏ sót).
    """
    dat_du_lieu(monkeypatch, GIA_BOT_MI)
    ngay = date(2022, 7, 5)
    du_bao = tao_du_bao(ngay, {"M01": 70})

    assert mua_hang.lap_don(du_bao, tao_ton("NL01", 20), ngay) == []
    assert mua_hang.lap_don(du_bao, tao_ton("NL01", 3, dang_ve=17), ngay) == []
    assert len(mua_hang.lap_don(du_bao, tao_ton("NL01", 7), ngay)) == 1


# ===================================================================== (6) nhịp đặt hàng giống quán thật
HAI_MON_KHO = pd.DataFrame([
    {"ma_nl": "NL01", "ten_nl": "Bột mì số 11", "don_vi_mua": "kg", "quy_doi_1_don_vi_mua": 1000, "han_dung_ngay": 180},
    {"ma_nl": "NL02", "ten_nl": "Đường", "don_vi_mua": "kg", "quy_doi_1_don_vi_mua": 1000, "han_dung_ngay": 365},
])


def _hai_mon(monkeypatch, ton_bot, ton_duong):
    monkeypatch.setattr(sys.modules[__name__], "NGUYEN_LIEU", HAI_MON_KHO)
    dat_du_lieu(monkeypatch, [gia("NL01", "NCC01", 22000, 25), gia("NL02", "NCC01", 22000, 5)])
    ngay = date(2022, 7, 5)
    ton = pd.concat([tao_ton("NL01", ton_bot), tao_ton("NL02", ton_duong)])
    return {d["ma_nl"]: d for d in mua_hang.lap_don(tao_du_bao(ngay, {"M01": 70, "M02": 70}), ton, ngay)}


def test_6a_da_goi_ncc_thi_gom_luon_mon_khac(monkeypatch):
    """Đường (14 kg/ngày) còn 60 kg, đủ 4 ngày: chưa gấp. Bột còn 3 kg: phải đặt. Cùng Phú Hưng nên gom một chuyến.
    Đường cần 7 × 14 + 2 × √7 − 60 = 43,3 kg → gói 5 kg = 45 kg."""
    don = _hai_mon(monkeypatch, 3, 60)
    assert don["NL01"]["so_luong"] == 50.0 and don["NL02"]["so_luong"] == 45.0
    assert "gom chung chuyến" in don["NL02"]["ly_do"] and "gom chung" not in don["NL01"]["ly_do"]


def test_6b_chua_mon_nao_gap_thi_khong_goi_ncc(monkeypatch):
    assert _hai_mon(monkeypatch, 30, 60) == {}


def test_6c_ncc_du_phong_chi_mua_du_qua_con(monkeypatch):
    """Tồn 0, tối Thứ Bảy, chỉ Đại Phát kịp giao Chủ nhật (giá cao) → mua đủ 2 ngày, không ôm cả tuần."""
    dat_du_lieu(monkeypatch, [gia("NL01", "NCC01", 22000, 25), gia("NL01", "NCC03", 24000, 1)])
    ngay = date(2022, 7, 9)
    d, = mua_hang.lap_don(tao_du_bao(ngay, {"M01": 70}), tao_ton("NL01", 0), ngay)
    assert d["ma_ncc"] == "NCC03" and d["so_luong"] == 16.0            # 14 + √2 = 15,4 → 16 kg


def test_7_hang_sap_het_han_khong_tinh_la_con(monkeypatch):
    """Từng lỗi: tối còn 4,66 hộp sữa nên không đặt, sáng ra cả 4,66 hộp hết hạn, quán hết sữa.
    Sữa 14 lít/ngày, còn 40 lít. Hạn còn dài: đủ, khỏi đặt. Hết hạn ngay tối nay: coi như còn 0, phải đặt."""
    dat_du_lieu(monkeypatch, [gia("NL02", "NCC02", 41000, 1)])
    ngay = date(2022, 7, 5)
    dat = lambda lo: mua_hang.lap_don(tao_du_bao(ngay, {"M02": 70}), tao_ton("NL02", 40).assign(lo=lo), ngay)
    assert dat("2022-07-20:40") == []
    d, = dat("2022-07-05:40")
    assert d["so_luong"] >= 14 and "sắp hết hạn nên không tính là còn" in d["ly_do"]
    du = lambda lo: mua_hang.du_dung_may_ngay(tao_du_bao(ngay, {"M02": 70}), tao_ton("NL02", 40).assign(lo=lo))["NL02"]
    assert du("2022-07-20:40") > 2.8 and du("2022-07-05:40") == 0
