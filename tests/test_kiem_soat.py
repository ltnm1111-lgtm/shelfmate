"""Test cho agents/kiem_soat.py. Chạy: python -m pytest tests/test_kiem_soat.py -v

Không đụng file Excel thật: test tự dựng dữ liệu giả rồi "đánh tráo" luu_tru.doc_bang.
Hôm nay giả = 2022-07-03 (Chủ nhật) → tuần này là 27/06–03/07.

Ngân sách tuần trong test (tỉ lệ 25%):
    tb4_nay = 49 triệu, cung_ky = 84 triệu, tb4_nam_truoc = 105 triệu
    du_kien = 84 × 49 / 105 = 39,2 triệu  →  ngân sách = 9.800.000đ
    110% = 10.780.000đ · 130% = 12.740.000đ · 140% = 13.720.000đ
Nhóm test: luật 1 (4) · luật 2 (6) · luật 3 (6) · luật 4 (4) · sạch (4) · bổ sung (1)
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cau_hinh
import luu_tru
from agents import kiem_soat

HOM_NAY = date(2022, 7, 3)
THU_HAI = date(2022, 6, 27)
NGAN_SACH = 9_800_000


def tuan_ban_hang(thu_hai, doanh_thu):
    """7 ngày bán M01 (giá 1000đ) sao cho tổng tuần = doanh_thu (doanh_thu chia hết cho 7000)."""
    sl = doanh_thu / 7000
    return [{"ngay": (thu_hai + timedelta(days=i)).isoformat(), "thu": "x", "ma_mon": "M01",
             "ten_mon": "Bánh", "so_luong": sl, "dong_cua": 0} for i in range(7)]


def tao_ban_hang():
    dong = []
    for k in range(1, 5):                                       # 4 tuần trước tuần này: 49 triệu/tuần
        dong += tuan_ban_hang(THU_HAI - timedelta(days=7 * k), 49_000_000)
    nam_truoc = THU_HAI - timedelta(days=364)
    dong += tuan_ban_hang(nam_truoc, 84_000_000)                # cùng kỳ năm trước
    for k in range(1, 5):                                       # 4 tuần trước cùng kỳ: 105 triệu/tuần
        dong += tuan_ban_hang(nam_truoc - timedelta(days=7 * k), 105_000_000)
    dong += tuan_ban_hang(THU_HAI + timedelta(days=7), 9_999_999_000)   # tuần TƯƠNG LAI: không được dùng
    return pd.DataFrame(dong)


class MoiTruong:
    def __init__(self):
        ngay_ton = ["2022-06-%02d" % d for d in range(10, 30)]
        self.bang = {
            # Lịch sử đơn: NL01 TB 50 (dòng tháng 5 quá cũ, không được tính); NL03 TB 100
            "DonDeXuat": pd.DataFrame([
                {"ma_don": "D1", "ngay_lap": "2022-05-01", "ma_nl": "NL01", "so_luong": 1000, "thanh_tien": 0, "trang_thai": "da_gui"},
                {"ma_don": "D2", "ngay_lap": "2022-06-20", "ma_nl": "NL01", "so_luong": 50, "thanh_tien": 0, "trang_thai": "da_gui"},
                {"ma_don": "D3", "ngay_lap": "2022-06-27", "ma_nl": "NL01", "so_luong": 50, "thanh_tien": 0, "trang_thai": "da_gui"},
                {"ma_don": "D4", "ngay_lap": "2022-06-20", "ma_nl": "NL03", "so_luong": 100, "thanh_tien": 0, "trang_thai": "da_gui"},
            ]),
            # Lượng dùng/ngày: NL01=10 · NL02=5 · NL03=10 · NL07=1 · NL08=2. NL02 còn dòng dat_hang cho luật 1.
            "TonKhoTheoNgay": pd.DataFrame(
                [{"ngay": d, "ma_nl": "NL01", "dat_hang_toi_nay": 0, "chinh_sach": "Agent", "can_dung_trong_ngay": 10} for d in ngay_ton]
                + [{"ngay": d, "ma_nl": "NL02", "dat_hang_toi_nay": 10, "chinh_sach": "Agent", "can_dung_trong_ngay": 5} for d in ngay_ton]
                + [{"ngay": d, "ma_nl": "NL02", "dat_hang_toi_nay": 999, "chinh_sach": "Co_dinh", "can_dung_trong_ngay": 5} for d in ngay_ton[:2]]
                + [{"ngay": d, "ma_nl": "NL03", "dat_hang_toi_nay": 0, "chinh_sach": "Agent", "can_dung_trong_ngay": 10} for d in ngay_ton]
                + [{"ngay": d, "ma_nl": "NL07", "dat_hang_toi_nay": 0, "chinh_sach": "Agent", "can_dung_trong_ngay": 1} for d in ngay_ton]
                + [{"ngay": d, "ma_nl": "NL08", "dat_hang_toi_nay": 0, "chinh_sach": "Agent", "can_dung_trong_ngay": 2} for d in ngay_ton]
            ),
            # NL05: có hạn dùng nhưng không có số liệu dùng · NL06: chỉ có trong TonKhoBanDau · NL09: không có trong bảng này
            "NguyenLieu": pd.DataFrame([
                {"ma_nl": "NL01", "han_dung_ngay": 30}, {"ma_nl": "NL02", "han_dung_ngay": 30},
                {"ma_nl": "NL03", "han_dung_ngay": 3}, {"ma_nl": "NL04", "han_dung_ngay": 365},
                {"ma_nl": "NL05", "han_dung_ngay": 2}, {"ma_nl": "NL06", "han_dung_ngay": 4},
                {"ma_nl": "NL07", "han_dung_ngay": 7}, {"ma_nl": "NL08", "han_dung_ngay": 3},
            ]),
            "TonKhoBanDau": pd.DataFrame([{"ma_nl": "NL06", "dung_tb_ngay_theo_don_vi_mua": 10.0}]),
            "BangGia": pd.DataFrame([
                {"ma_nl": "NL01", "ma_ncc": "NCC01", "don_gia_vnd": 1000, "so_luong_dat_toi_thieu": 1},
                {"ma_nl": "NL02", "ma_ncc": "NCC01", "don_gia_vnd": 1000, "so_luong_dat_toi_thieu": 1},
                {"ma_nl": "NL03", "ma_ncc": "NCC01", "don_gia_vnd": 1000, "so_luong_dat_toi_thieu": 1},
                {"ma_nl": "NL04", "ma_ncc": "NCC01", "don_gia_vnd": 10000, "so_luong_dat_toi_thieu": 1},
                {"ma_nl": "NL04", "ma_ncc": "NCC02", "don_gia_vnd": 12000, "so_luong_dat_toi_thieu": 1},
                {"ma_nl": "NL06", "ma_ncc": "NCC01", "don_gia_vnd": 1000, "so_luong_dat_toi_thieu": 1},
                {"ma_nl": "NL07", "ma_ncc": "NCC02", "don_gia_vnd": 32000, "so_luong_dat_toi_thieu": 12},   # chỉ 1 NCC bán
                {"ma_nl": "NL08", "ma_ncc": "NCC02", "don_gia_vnd": 190000, "so_luong_dat_toi_thieu": 10},  # NCC02 bán sỉ
                {"ma_nl": "NL08", "ma_ncc": "NCC03", "don_gia_vnd": 205000, "so_luong_dat_toi_thieu": 1},   # NCC03 bán lẻ
            ]),
            "BanHang": tao_ban_hang(),
            "DanhMucMon": pd.DataFrame([{"ma_mon": "M01", "gia_ban_vnd": 1000}]),
        }

    def them_don_cu(self, ngay_lap, thanh_tien, trang_thai, ma_nl="NL09"):
        dong = {"ma_don": "X", "ngay_lap": ngay_lap, "ma_nl": ma_nl, "so_luong": 1,
                "thanh_tien": thanh_tien, "trang_thai": trang_thai}
        self.bang["DonDeXuat"] = pd.concat([self.bang["DonDeXuat"], pd.DataFrame([dong])], ignore_index=True)


@pytest.fixture
def env(monkeypatch):
    m = MoiTruong()
    monkeypatch.setattr(luu_tru, "doc_bang", lambda ten: m.bang[ten].copy())
    monkeypatch.setattr(cau_hinh, "hom_nay", lambda: HOM_NAY)
    monkeypatch.setattr(cau_hinh, "NGAN_SACH_TUAN_VND", 15_000_000)
    monkeypatch.setattr(cau_hinh, "TY_LE_NGAN_SACH", 0.25, raising=False)
    return m


def dong(ma_nl, so_luong, don_gia=1000, ma_ncc="NCC01", thanh_tien=None):
    return {"ma_nl": ma_nl, "ten_nl": f"Nguyên liệu {ma_nl}", "ma_ncc": ma_ncc, "so_luong": float(so_luong),
            "don_vi": "kg", "don_gia": don_gia,
            "thanh_tien": thanh_tien if thanh_tien is not None else int(so_luong * don_gia),
            "ngay_giao": "2022-07-04", "ly_do": "test"}


def soat_mot(d):
    return kiem_soat.soat([d])[0]


def don_tong(thanh_tien):
    """Dòng NL04 (không dính luật 1/3/4) với tổng tiền chỉ định → chỉ thử luật 2."""
    return dong("NL04", 10, 10000, thanh_tien=thanh_tien)


# ============ Luật 1: gấp 3 lần trung bình 4 tuần → canh_bao ============
def test_l1_gap_hon_3_lan_canh_bao(env):            # NL01 TB 50 → ngưỡng 150
    r = soat_mot(dong("NL01", 160))
    assert r["muc"] == "canh_bao" and "gấp" in r["ly_do_soat"]

def test_l1_dung_3_lan_van_on(env):
    assert soat_mot(dong("NL01", 150))["muc"] == "on"

def test_l1_khong_co_lich_su_dung_ton_kho_agent(env):   # NL02 TB 10 (chỉ tính dòng Agent) → ngưỡng 30
    assert soat_mot(dong("NL02", 31))["muc"] == "canh_bao"

def test_l1_fallback_ton_kho_trong_nguong_thi_on(env):
    assert soat_mot(dong("NL02", 30))["muc"] == "on"


# ============ Luật 2: ngân sách co giãn theo doanh thu ============
def test_l2_co_cung_ky_ngan_sach_theo_cung_ky(env):
    env.them_don_cu("2022-06-29", 2_000_000, "da_duyet")          # đã duyệt có tính vào tổng
    assert soat_mot(don_tong(7_800_000))["muc"] == "on"           # 2.000.000 + 7.800.000 = đúng 9.800.000 → chưa vượt
    r = soat_mot(don_tong(7_800_001))
    assert r["muc"] == "canh_bao"
    assert "9.800.000đ" in r["ly_do_soat"] and "cùng kỳ năm trước" in r["ly_do_soat"]

def test_l2_thieu_cung_ky_dung_tb4(env):
    env.bang["BanHang"] = env.bang["BanHang"][env.bang["BanHang"]["ngay"] >= "2022-01-01"]   # bỏ dữ liệu 2021
    assert soat_mot(don_tong(12_250_000))["muc"] == "on"          # tb4 = 49 triệu × 25% = 12.250.000
    r = soat_mot(don_tong(12_250_001))
    assert r["muc"] == "canh_bao"
    assert "12.250.000đ" in r["ly_do_soat"] and "4 tuần" in r["ly_do_soat"]

def test_l2_thieu_ca_hai_dung_so_co_dinh(env):
    env.bang["BanHang"] = env.bang["BanHang"].iloc[0:0]
    assert soat_mot(don_tong(15_000_000))["muc"] == "on"
    r = soat_mot(don_tong(15_000_001))
    assert r["muc"] == "canh_bao"
    assert "15.000.000đ" in r["ly_do_soat"] and "cố định" in r["ly_do_soat"]

def test_l2_vuot_110_phan_tram_canh_bao(env):
    r = soat_mot(don_tong(10_780_000))
    assert r["muc"] == "canh_bao"
    assert "110%" in r["ly_do_soat"] and "9.800.000đ" in r["ly_do_soat"]

def test_l2_vuot_140_phan_tram_chan(env):
    r = soat_mot(don_tong(13_720_000))
    assert r["muc"] == "chan" and "140%" in r["ly_do_soat"]

def test_l2_dung_130_phan_tram_van_canh_bao(env):       # đúng ngưỡng chặn = chưa vượt
    assert soat_mot(don_tong(12_740_000))["muc"] == "canh_bao"
    assert soat_mot(don_tong(12_740_001))["muc"] == "chan"


# ============ Luật 3: hạn dùng, có xét đơn tối thiểu của NCC ============
def test_l3_dung_kip_thi_on(env):                       # NL03: 3 ngày × 10 = 30
    assert soat_mot(dong("NL03", 30))["muc"] == "on"

def test_l3_vuot_muc_toi_thieu_ma_du_thi_chan(env):     # đặt 31, tối thiểu NCC chỉ 1 → đặt bớt được
    r = soat_mot(dong("NL03", 31))
    assert r["muc"] == "chan" and "hết hạn" in r["ly_do_soat"]

def test_l3_dung_muc_toi_thieu_khong_ncc_le_hon_canh_bao_co_tien_hu(env):   # NL07: dùng kịp 7, đặt 12 = tối thiểu
    r = soat_mot(dong("NL07", 12, 32000, ma_ncc="NCC02"))
    assert r["muc"] == "canh_bao"
    assert "dự kiến hư" in r["ly_do_soat"] and "160.000đ" in r["ly_do_soat"]    # 5 hộp × 32.000đ
    assert "Gợi ý" not in r["ly_do_soat"]

def test_l3_dung_muc_toi_thieu_co_ncc_le_hon_goi_y_ten_ncc(env):             # NL08: dùng kịp 6, đặt 10 ở NCC02
    r = soat_mot(dong("NL08", 10, 190000, ma_ncc="NCC02"))
    assert r["muc"] == "canh_bao"
    assert "760.000đ" in r["ly_do_soat"]                # hư 4kg × 190.000đ
    assert "Gợi ý" in r["ly_do_soat"] and "NCC03" in r["ly_do_soat"]
    assert "1.230.000đ" in r["ly_do_soat"] and "1.900.000đ" in r["ly_do_soat"]  # 6 × 205.000 so với 10 × 190.000

def test_l3_thieu_han_dung_hoac_luong_dung_thi_bo_qua(env):
    assert soat_mot(dong("NL09", 1000))["muc"] == "on"  # NL09 không có trong NguyenLieu
    assert soat_mot(dong("NL05", 1000))["muc"] == "on"  # NL05 có hạn nhưng không có số liệu dùng

def test_l3_dinh_ca_luat_3_canh_bao_va_luat_2_chan_lay_chan(env):
    r = soat_mot(dong("NL07", 12, 32000, ma_ncc="NCC02", thanh_tien=13_000_000))   # 13 triệu > 130% ngân sách
    assert r["muc"] == "chan"
    assert "ngân sách" in r["ly_do_soat"] and "dự kiến hư" in r["ly_do_soat"]
    assert r["ly_do_soat"].index("ngân sách") < r["ly_do_soat"].index("dự kiến hư")   # lý do nặng đứng trước


# ============ Luật 4: giá tăng > 5% → canh_bao ============
def test_l4_gia_tang_hon_5_phan_tram_canh_bao(env):
    r = soat_mot(dong("NL04", 10, 10501))
    assert r["muc"] == "canh_bao" and "giá" in r["ly_do_soat"]

def test_l4_dung_5_phan_tram_van_on(env):
    assert soat_mot(dong("NL04", 10, 10500))["muc"] == "on"

def test_l4_so_voi_gia_cua_dung_ncc(env):           # NCC02 giá 12000: 12700 > +5%
    assert soat_mot(dong("NL04", 10, 12700, ma_ncc="NCC02"))["muc"] == "canh_bao"

def test_l4_ncc_khong_co_trong_bang_gia_thi_bo_qua(env):
    assert soat_mot(dong("NL04", 10, 99999, ma_ncc="NCC03"))["muc"] == "on"


# ============ Trường hợp sạch ============
def test_sach_don_binh_thuong(env):
    r = soat_mot(dong("NL04", 10, 10000))
    assert r["muc"] == "on" and r["ly_do_soat"] == ""

def test_sach_don_rong_tra_danh_sach_rong(env):
    assert kiem_soat.soat([]) == []

def test_sach_giu_nguyen_truong_goc_va_khong_sua_dau_vao(env):
    goc = dong("NL04", 10, 10000)
    ban_sao = dict(goc)
    r = kiem_soat.soat([goc])[0]
    assert all(r[k] == v for k, v in goc.items())
    assert set(r) - set(goc) == {"muc", "ly_do_soat"}
    assert goc == ban_sao

def test_sach_nhieu_dong_moi_dong_tu_xet(env):      # 1 dòng cảnh báo không làm dòng bên cạnh bị lây
    kq = kiem_soat.soat([dong("NL01", 160), dong("NL04", 10, 10000)])
    assert [d["muc"] for d in kq] == ["canh_bao", "on"]
    assert kq[1]["ly_do_soat"] == ""


# ============ Bổ sung: dữ liệu mới chạy (đêm đầu, chưa có lịch sử) ============
def test_bo_sung_dem_dau_dung_ton_kho_ban_dau(env):   # NL06: 4 ngày × 10 = 40
    assert soat_mot(dong("NL06", 41))["muc"] == "chan"
    assert soat_mot(dong("NL06", 40))["muc"] == "on"


def test_hang_kho_dat_qua_12_ngay_thi_chan(env):
    """NL04 hạn 365 ngày, dùng 10 kg/ngày. 110 kg = 11 ngày: ổn. 150 kg = 15 ngày, 1,5 triệu: chặn.
    Cùng 15 ngày mà chỉ 150.000đ (muối, hạt...) thì không đáng chặn."""
    env.bang["TonKhoBanDau"] = pd.DataFrame([{"ma_nl": "NL04", "dung_tb_ngay_theo_don_vi_mua": 10.0}])
    assert "1 tuần" not in soat_mot(dong("NL04", 110, 10000))["ly_do_soat"]
    r = soat_mot(dong("NL04", 150, 10000))
    assert r["muc"] == "chan" and "đủ dùng tới 15 ngày" in r["ly_do_soat"]
    assert "1 tuần" not in soat_mot(dong("NL04", 150, 1000))["ly_do_soat"]
