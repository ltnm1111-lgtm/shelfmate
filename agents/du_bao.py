"""AGENT DỰ BÁO – bạn Dự báo phụ trách.

Giao kèo (GIAO_KEO.md mục 2):
    du_bao(ngay: date, so_ngay: int = 7) -> pd.DataFrame
        cột: ngay (date), ma_mon (str "M01".."M10"), du_bao (float, số cái), do_lech (float)
        ngay chạy từ `ngay` tới `ngay + so_ngay - 1`.
        CHỈ được dùng dữ liệu bán hàng TỚI ngày (ngay - 1). Không gọi AI.

Mô hình: LightGBM, train bằng train_du_bao.py → mo_hinh/du_bao.pkl.
File này chỉ load mô hình và dự báo. Các hàm tao_dac_trung / chuan_bi_chuoi
được train_du_bao.py dùng lại để lúc train và lúc dự báo tính y hệt nhau.
Mọi đặc trưng bán hàng đều có độ trễ >= 7 ngày; các đặc trưng còn lại là lịch (biết trước).
"""
import pickle
from datetime import date

import numpy as np
import pandas as pd
from dateutil.easter import easter

import cau_hinh
import luu_tru

TEN_FILE_MO_HINH = "du_bao.pkl"
CAC_LAG = [7, 14, 21, 28]          # chỉ dùng độ trễ >= 7 ngày
DAC_TRUNG = ["item_code", "dow", "holiday", "summer",
             "lag7", "lag14", "lag21", "lag28", "mean4", "woy"]
CUA_SO_NGAY = 35                   # nhìn lại 35 ngày là đủ cho lag28

_mo_hinh_da_nap = None             # nạp 1 lần, các lần gọi sau dùng lại


# ------------------------------------------------------------------ Ngày lễ Pháp
def _ngay_le_phap(nam_dau: int, nam_cuoi: int) -> pd.DatetimeIndex:
    ngay = []
    for nam in range(nam_dau, nam_cuoi + 1):
        phuc_sinh = pd.Timestamp(easter(nam))
        ngay += [
            pd.Timestamp(nam, 1, 1),                  # Tết Dương lịch
            phuc_sinh + pd.Timedelta(days=1),         # Thứ Hai Phục sinh
            pd.Timestamp(nam, 5, 1),                  # Quốc tế Lao động
            pd.Timestamp(nam, 5, 8),                  # Chiến thắng 1945
            phuc_sinh + pd.Timedelta(days=39),        # Lễ Thăng thiên
            phuc_sinh + pd.Timedelta(days=50),        # Thứ Hai Hiện xuống
            pd.Timestamp(nam, 7, 14),                 # Quốc khánh Pháp
            pd.Timestamp(nam, 8, 15),                 # Đức Mẹ lên trời
            pd.Timestamp(nam, 11, 1),                 # Lễ Các Thánh
            pd.Timestamp(nam, 11, 11),                # Đình chiến 1918
            pd.Timestamp(nam, 12, 25),                # Giáng sinh
        ]
    return pd.DatetimeIndex(sorted(ngay))


NGAY_LE = _ngay_le_phap(2019, 2032)


# ------------------------------------------------------------------ Chuẩn bị dữ liệu
def chuan_bi_chuoi(ban: pd.DataFrame, truoc_ngay) -> pd.DataFrame:
    """Biến bảng BanHang thành bảng rộng: mỗi dòng 1 ngày, mỗi cột 1 món.

    - CHỈ lấy các ngày < truoc_ngay (không nhìn tương lai).
    - Ngày quán đóng cửa → NaN (không phải 0, vì đóng cửa không có nghĩa là bán ế).
    - Ngày mở cửa mà món không có dòng bán → 0.
    - Chỉ số ngày liên tục, kết thúc đúng ở truoc_ngay - 1.
    """
    truoc_ngay = pd.Timestamp(truoc_ngay).normalize()
    ban = ban.copy()
    ban["ngay"] = pd.to_datetime(ban["ngay"]).dt.normalize()
    ban["so_luong"] = pd.to_numeric(ban["so_luong"], errors="coerce").fillna(0)
    ban["dong_cua"] = pd.to_numeric(ban["dong_cua"], errors="coerce").fillna(0)
    ban["ma_mon"] = ban["ma_mon"].astype(str)
    ban = ban[(ban["ngay"] < truoc_ngay) & (ban["dong_cua"] == 0)]
    if ban.empty:
        raise ValueError(f"Chưa có dữ liệu bán hàng nào trước ngày {truoc_ngay.date()}")

    rong = ban.pivot_table(index="ngay", columns="ma_mon", values="so_luong",
                           aggfunc="sum", fill_value=0)
    rong.index.name = None
    rong.columns.name = None
    ngay_day_du = pd.date_range(rong.index.min(), truoc_ngay - pd.Timedelta(days=1))
    return rong.reindex(ngay_day_du).astype(float)


def tao_dac_trung(qty: pd.DataFrame, ma_mon: list) -> pd.DataFrame:
    """Tạo đặc trưng cho MỌI (ngày, món) trong bảng rộng `qty`.

    qty: index là các ngày liên tục, cột là mã món (ô trống = NaN).
    Trả về bảng dài: ngay, ma_mon, qty, lag7/14/21/28, mean4,
    item_code, dow, holiday, summer, woy (tuần trong năm).
    """
    cac_bang = []
    for ma in ma_mon:
        if ma in qty.columns:
            s = qty[ma]
        else:
            s = pd.Series(np.nan, index=qty.index)
        b = pd.DataFrame({"ngay": qty.index, "ma_mon": ma, "qty": s.values})
        for L in CAC_LAG:
            b[f"lag{L}"] = s.shift(L).values       # lùi L ngày (index liên tục nên đúng)
        cac_bang.append(b)

    df = pd.concat(cac_bang, ignore_index=True)
    df["mean4"] = df[[f"lag{L}" for L in CAC_LAG]].mean(axis=1)   # TB 4 tuần cùng thứ (bỏ qua ô trống)
    df["item_code"] = df["ma_mon"].map({m: i for i, m in enumerate(ma_mon)}).astype(int)
    df["dow"] = df["ngay"].dt.day_of_week
    df["holiday"] = df["ngay"].isin(NGAY_LE).astype(int)
    df["summer"] = df["ngay"].dt.month.isin([7, 8]).astype(int)
    df["woy"] = df["ngay"].dt.isocalendar().week.astype(int)      # tuần trong năm (1–53)
    return df


# ------------------------------------------------------------------ Nạp mô hình
def _nap_mo_hinh() -> dict:
    global _mo_hinh_da_nap
    if _mo_hinh_da_nap is None:
        duong_dan = cau_hinh.THU_MUC_MO_HINH / TEN_FILE_MO_HINH
        if not duong_dan.exists():
            raise FileNotFoundError(
                f"Chưa có mô hình {duong_dan.name}. Chạy 'python train_du_bao.py' trước.")
        with open(duong_dan, "rb") as f:
            _mo_hinh_da_nap = pickle.load(f)
    return _mo_hinh_da_nap


def chinh_tay() -> dict:
    """{(ngày, ma_mon): (thêm bớt mấy cái, lý do)} chủ quán đã chỉnh. Chỉnh lại thì lần sau cùng thắng."""
    b = luu_tru.doc_bang("ChinhDuBao")
    kq = {(pd.Timestamp(r.ngay).date(), r.ma_mon): (int(r.them), str(r.ly_do)) for r in b.itertuples(index=False)}
    return {k: v for k, v in kq.items() if v[0]}


def cong_chinh_tay(bang: pd.DataFrame) -> pd.DataFrame:
    """Cộng phần chủ quán chỉnh vào bảng dự báo. Tách khỏi du_bao() để lúc chấm điểm vẫn chấm đúng phần máy đoán."""
    chinh = chinh_tay()
    if not chinh:
        return bang
    ngay = pd.to_datetime(bang["ngay"]).dt.date
    them = [chinh.get((n, m), (0,))[0] for n, m in zip(ngay, bang["ma_mon"])]
    return bang.assign(du_bao=(bang["du_bao"] + them).clip(lower=0))


# ------------------------------------------------------------------ Hàm giao kèo
def du_bao(ngay: date, so_ngay: int = 7) -> pd.DataFrame:
    """Dự báo so_ngay ngày, bắt đầu từ `ngay`. Chỉ dùng dữ liệu bán trước `ngay`."""
    goi = _nap_mo_hinh()
    mo_hinh, ma_mon = goi["mo_hinh"], goi["ma_mon"]
    ti_le_lech = goi.get("ti_le_lech", {})
    cot_dac_trung = goi.get("dac_trung", DAC_TRUNG)       # đúng bộ cột lúc train

    ngay_dau = pd.Timestamp(ngay).normalize()
    ngay_cuoi = ngay_dau + pd.Timedelta(days=so_ngay - 1)

    # 1) Lịch sử bán: CHỈ các ngày < ngay. Rồi kéo dài bảng tới hết ngày cần dự báo (ô trống = NaN).
    qty = chuan_bi_chuoi(luu_tru.doc_bang("BanHang"), truoc_ngay=ngay_dau)
    qty = qty.reindex(pd.date_range(qty.index.min(), ngay_cuoi))
    qty = qty.reindex(columns=ma_mon)

    # 2) Dự báo theo từng khối 7 ngày. Mọi đặc trưng bán hàng lùi >= 7 ngày nên cả khối chỉ cần
    #    dữ liệu trước ngày đầu khối. Nếu so_ngay > 7 thì khối sau dùng số đã dự báo của khối trước.
    dong = []
    for lui in range(0, so_ngay, 7):
        d0 = ngay_dau + pd.Timedelta(days=lui)
        d1 = min(d0 + pd.Timedelta(days=6), ngay_cuoi)
        cua_so = qty.loc[d0 - pd.Timedelta(days=CUA_SO_NGAY): d1]
        dac_trung = tao_dac_trung(cua_so, ma_mon)
        hang = dac_trung[(dac_trung["ngay"] >= d0) & (dac_trung["ngay"] <= d1)]
        hang = hang.sort_values(["ngay", "ma_mon"])
        du = np.clip(mo_hinh.predict(hang[cot_dac_trung]), 0, None)

        for d, ma, p in zip(hang["ngay"], hang["ma_mon"], du):
            p = float(p)
            qty.loc[d, ma] = p
            ti_le = ti_le_lech.get(ma)
            do_lech = p * ti_le if ti_le is not None else float(np.sqrt(p))
            dong.append({"ngay": d.date(), "ma_mon": str(ma),
                         "du_bao": round(p, 2), "do_lech": round(float(do_lech), 2)})

    return pd.DataFrame(dong, columns=["ngay", "ma_mon", "du_bao", "do_lech"])
