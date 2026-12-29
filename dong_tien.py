"""DÒNG TIỀN VÀ LÃI LỖ. Thuần Python, không gọi AI, không vẽ giao diện.

    but_toan(den)            → sổ quỹ: mỗi dòng một lần tiền vào hoặc ra
    bao_cao(tu, den)         → lãi lỗ, dòng tiền, tài sản và nguồn vốn của một khoảng ngày
    ghi_khoan / xoa_khoan_cuoi → chủ quán ghi tay khoản thu chi

Hai câu hỏi khác nhau, không được trộn:
    Quỹ còn bao nhiêu?  Bán hàng là tiền vào. Chỉ khi TRẢ tiền mới là tiền ra. Nhận hàng chưa trả thì là nợ, quỹ chưa đổi.
    Lời hay lỗ?         Doanh thu trừ nguyên liệu ĐÃ DÙNG (không phải đã mua) và chi phí của đúng những ngày đó, dù đã trả hay chưa.
Tài sản luôn phải bằng nợ + vốn + lời; lệch là sổ sai.

Các mục xếp theo sổ S2c-HKD (doanh thu, chi phí) và S2e-HKD (sổ chi tiết tiền) của Thông tư 152/2025/TT-BTC,
để sau này chép sang dễ. Đây là sổ quản trị nội bộ, KHÔNG phải tờ khai thuế: chưa tính thuế, bao bì, khấu hao, và chi phí chưa kiểm chứng từ.
"""
import calendar
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd

import cau_hinh
import luu_tru
import so_sach
from mo_phong import ton_kho

MOT = timedelta(days=1)
QUY = {"tien_mat": "Tiền mặt", "ngan_hang": "Ngân hàng"}
CO_DINH = {"thue": "Tiền thuê mặt bằng", "luong": "Lương nhân viên", "dien_khac": "Điện, nước, khác"}
# loại khoản chủ quán ghi tay: (tên, +1 tiền vào / -1 tiền ra)
LOAI = {**{k: (v, -1) for k, v in CO_DINH.items()}, "chi_khac": ("Chi khác (bao bì, sửa chữa...)", -1), "thu_khac": ("Thu khác", 1),
        "gop_von": ("Chủ quán bỏ thêm vốn", 1), "rut_von": ("Chủ quán rút tiền về nhà", -1),
        "nop_nh": ("Nộp tiền mặt vào ngân hàng", 0), "rut_nh": ("Rút ngân hàng về tiền mặt", 0)}
COT = ["ngay", "loai", "dien_giai", "quy", "thu", "chi"]


def _ngay(cot) -> pd.Series:
    return pd.to_datetime(cot).dt.date


def doanh_thu(den: date) -> pd.Series:
    """{ngày: tiền bán}, chỉ những ngày đã chốt số bán. Đang ca ngày thì chưa có hôm nay."""
    b = luu_tru.doc_bang("BanHang")
    gia = luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")["gia_ban_vnd"].astype(float)
    b["ngay"] = _ngay(b["ngay"])
    b = b[(b["ngay"] > ton_kho.MOC) & (b["ngay"] <= min(den, ton_kho.ngay_chot(cau_hinh.hom_nay())))]
    return (b["so_luong"] * b["ma_mon"].map(gia)).groupby(b["ngay"]).sum().round()


def _ghi_tay(den: date) -> pd.DataFrame:
    d = luu_tru.doc_bang("SoQuy")
    if d.empty:
        return d
    d["ngay"] = _ngay(d["ngay"])
    return d[d["ngay"] <= den]


def but_toan(den: date) -> pd.DataFrame:
    """Mọi lần tiền vào, tiền ra tới hết ngày `den`, xếp theo ngày. Chưa gồm vốn ban đầu (nằm trong cài đặt)."""
    ds, n, ck = [], so_sach.ncc(), so_sach.cai_dat()["ban_ck"] / 100
    h = so_sach.nhap_hang(den)
    h = h[h["ma_ncc"].map(n["tien_mat"]).fillna(False).astype(bool)]             # mối chợ: nhận hàng là trả tiền ngay
    for (ngay, ma), t in h.groupby(["ngay", "ma_ncc"])["thanh_tien"].sum().items():
        if t > 0:
            ds.append((ngay, "ncc", f"Trả {n.at[ma, 'ten']} khi nhận hàng", "tien_mat", 0, t))
    for r in _tra_ncc(den).itertuples():
        ds.append((r.ngay, "ncc", f"Trả nợ {n.at[r.ma_ncc, 'ten']}", r.quy, 0, r.so_tien))
    for r in _ghi_tay(den).itertuples():
        ten, dau = LOAI[r.loai]
        ghi = "" if pd.isna(r.ghi_chu) or not str(r.ghi_chu).strip("' ") else ": " + str(r.ghi_chu).lstrip("'")
        if dau:
            ds.append((r.ngay, r.loai, ten + ghi, r.quy, r.so_tien if dau > 0 else 0, r.so_tien if dau < 0 else 0))
        else:
            tu, toi = ("tien_mat", "ngan_hang") if r.loai == "nop_nh" else ("ngan_hang", "tien_mat")
            ds += [(r.ngay, "chuyen", ten + ghi, tu, 0, r.so_tien), (r.ngay, "chuyen", ten + ghi, toi, r.so_tien, 0)]
    for ngay, t in doanh_thu(den).items():
        nh = round(t * ck)
        for quy, q in (("tien_mat", t - nh), ("ngan_hang", nh)):
            if q > 0:
                ds.append((ngay, "ban", "Bán bánh trong ngày", quy, q, 0))
    d = pd.DataFrame(ds, columns=COT)
    d[["thu", "chi"]] = d[["thu", "chi"]].astype(float)
    return d.sort_values("ngay", kind="stable", ignore_index=True)


def _tra_ncc(den: date) -> pd.DataFrame:
    """Các lần trả nợ. Bỏ qua mối trả tiền mặt vì đã trừ lúc nhận hàng, nếu tính nữa là trừ hai lần."""
    t, n = luu_tru.doc_bang("ThanhToanNCC"), so_sach.ncc()
    if t.empty:
        return pd.DataFrame(columns=["ngay", "ma_ncc", "so_tien", "quy"])
    t["ngay"], t["so_tien"] = _ngay(t["ngay"]), pd.to_numeric(t["so_tien"])
    t["quy"] = t["quy"].where(t["quy"].isin(QUY), "ngan_hang") if "quy" in t else "ngan_hang"      # sổ cũ chưa có cột quỹ
    return t[(t["ngay"] <= den) & t["ma_ncc"].isin(n.index[~n["tien_mat"]])]


def _gia_von(den: date) -> pd.DataFrame:
    """Tiền hàng từng ngày theo giá bình quân: mỗi ngày một dòng (dung, huy, lech, ton). Giá mua lấy từ số nợ thật nên khớp công nợ."""
    dau, gia = luu_tru.doc_bang("TonKhoBanDau").set_index("ma_nl")["ton_hien_tai"].astype(float), so_sach.gia_mua()
    luong, tien = dau.to_dict(), (dau * gia.reindex(dau.index)).to_dict()
    nhap = defaultdict(list)
    for r in so_sach.nhap_hang(den).itertuples():
        nhap[max(r.ngay, ton_kho.MOC), r.ma_nl].append((r.sl_giao, r.thanh_tien))
    ra = []
    for ngay, g in so_sach.the_kho(den).groupby("ngay"):
        tong = dict(ngay=ngay, dung=0.0, huy=0.0, lech=0.0)
        for r in g.itertuples():
            m = r.ma_nl
            for q, t in nhap[ngay, m]:
                luong[m] += q
                tien[m] += t
            bq = tien[m] / luong[m] if luong[m] > 1e-9 else float(gia[m])
            for ten, q in (("dung", r.da_dung), ("huy", r.huy), ("lech", -r.dieu_chinh)):
                tong[ten] += q * bq
                luong[m] -= q
                tien[m] -= q * bq
            if abs(luong[m] - r.ton_hien_tai) > 1e-3:
                raise ArithmeticError(f"Kho và sổ tiền lệch nhau: {m} ngày {ngay}")
        ra.append({**tong, "ton": sum(tien.values())})
    return pd.DataFrame(ra).set_index("ngay")


def _co_dinh(tu: date, den: date) -> dict:
    """Chi phí cố định của đúng những ngày trong khoảng: tiền một tháng chia đều cho số ngày của tháng đó."""
    cd, d, phan = so_sach.cai_dat(), tu, 0.0
    while d <= den:
        phan += 1 / calendar.monthrange(d.year, d.month)[1]
        d += MOT
    return {k: cd[k] * phan for k in CO_DINH}


def con_phai_tra_thang(loai: str, ngay: date) -> int:
    """Tháng này còn phải trả bao nhiêu cho một khoản cố định, làm tròn nghìn. Tháng đầu chỉ tính từ ngày bắt đầu ghi sổ."""
    dau = max(ngay.replace(day=1), ton_kho.MOC + MOT)
    cuoi = ngay.replace(day=calendar.monthrange(ngay.year, ngay.month)[1])
    t = _ghi_tay(ngay)
    da = float(t.loc[(t["loai"] == loai) & (t["ngay"] >= dau), "so_tien"].sum()) if len(t) else 0
    return int(max(0, round(_co_dinh(dau, cuoi)[loai] - da, -3)))


def bao_cao(tu: date, den: date) -> dict:
    """Số của một khoảng ngày. Khoản nào cũng tính từ sổ gốc, tài sản và nguồn vốn được soát phải bằng nhau."""
    dau_so = ton_kho.MOC + MOT
    tu, chot = max(tu, dau_so), min(den, ton_kho.ngay_chot(cau_hinh.hom_nay()))
    cd, bt, dt, von = so_sach.cai_dat(), but_toan(den), doanh_thu(den), _gia_von(den)
    von_quy = {"tien_mat": cd["von_tien_mat"], "ngan_hang": cd["von_ngan_hang"]}
    cong = lambda d, loai, cot: float(d.loc[d["loai"] == loai, cot].sum())

    def lai_lo(a, b):
        k, t, v = dt[(dt.index >= a) & (dt.index <= b)], bt[(bt["ngay"] >= a) & (bt["ngay"] <= b)], von[(von.index >= a) & (von.index <= b)]
        x = {"doanh_thu": float(k.sum()), "so_ngay": len(k), "nguyen_lieu": float(v["dung"].sum()), "huy": float(v["huy"].sum()), "lech": float(v["lech"].sum()),
             **_co_dinh(max(a, dau_so), min(b, chot)), "chi_khac": cong(t, "chi_khac", "chi"), "thu_khac": cong(t, "thu_khac", "thu")}
        x["lai_gop"] = x["doanh_thu"] - x["nguyen_lieu"] - x["huy"] - x["lech"]
        x["loi"] = x["lai_gop"] + x["thu_khac"] - sum(x[c] for c in CO_DINH) - x["chi_khac"]
        return x

    ky, truoc = bt[bt["ngay"] >= tu], bt[bt["ngay"] < tu]
    quy_dau = {q: v + float((truoc["thu"] - truoc["chi"])[truoc["quy"] == q].sum()) for q, v in von_quy.items()}
    quy_cuoi = {q: v + float((ky["thu"] - ky["chi"])[ky["quy"] == q].sum()) for q, v in quy_dau.items()}
    tien = {"dau": sum(quy_dau.values()), "ban": cong(ky, "ban", "thu"), "ncc": cong(ky, "ncc", "chi"), **{k: cong(ky, k, "chi") for k in (*CO_DINH, "chi_khac", "rut_von")},
            **{k: cong(ky, k, "thu") for k in ("thu_khac", "gop_von")}, "cuoi": sum(quy_cuoi.values())}

    n = so_sach.ncc()
    h = so_sach.nhap_hang(den)
    chiu = h[~h["ma_ncc"].map(n["tien_mat"]).fillna(False).astype(bool)]
    no_ncc = float(chiu["thanh_tien"].sum() - _tra_ncc(den)["so_tien"].sum())
    phai = _co_dinh(dau_so, chot)
    no_cd = {k: phai[k] - cong(bt, k, "chi") for k in CO_DINH}                    # dương: đã tới ngày mà chưa trả; âm: trả trước
    toan = lai_lo(ton_kho.MOC, den)
    hang_dau = float((luu_tru.doc_bang("TonKhoBanDau").set_index("ma_nl")["ton_hien_tai"] * so_sach.gia_mua()).sum())
    ts = {**quy_cuoi, "hang": float(von["ton"].iloc[-1]), "tra_truoc": sum(-v for v in no_cd.values() if v < 0),
          "no_ncc": no_ncc, "chua_tra": sum(v for v in no_cd.values() if v > 0),
          "von_dau": sum(von_quy.values()) + hang_dau, "gop_von": cong(bt, "gop_von", "thu"), "rut_von": cong(bt, "rut_von", "chi"), "loi": toan["loi"]}
    ts["tai_san"] = ts["tien_mat"] + ts["ngan_hang"] + ts["hang"] + ts["tra_truoc"]
    ts["nguon_von"] = ts["no_ncc"] + ts["chua_tra"] + ts["von_dau"] + ts["gop_von"] - ts["rut_von"] + ts["loi"]
    if abs(ts["tai_san"] - ts["nguon_von"]) > 1:
        raise ArithmeticError(f"Tài sản và nguồn vốn lệch {ts['tai_san'] - ts['nguon_von']:,.0f}đ")
    return {"tu": tu, "den": den, "chot": chot, "lai_lo": lai_lo(tu, den), "tien": tien, "quy_dau": quy_dau, "quy_cuoi": quy_cuoi, "tai_san": ts, "so_quy": ky, "gia_dinh": gia_dinh()}


def gia_dinh() -> list:
    """Những số chủ quán chưa tự nhập, để in kèm báo cáo."""
    cd, ra = so_sach.cai_dat(), []
    if not cd["da_sua_von"]:
        ra.append("vốn ban đầu và tỷ lệ khách chuyển khoản")
    if not cd["da_sua"]:
        ra.append("tiền thuê, lương, điện nước")
    return ra


def ghi_khoan(ngay: date, loai: str, so_tien: int, quy: str = "ngan_hang", ghi_chu: str = "") -> None:
    if loai not in LOAI or quy not in QUY:
        raise ValueError("Chọn loại khoản và quỹ")
    if int(so_tien) != so_tien or not 0 < so_tien <= 10 ** 11:
        raise ValueError("Số tiền phải lớn hơn 0")
    luu_tru.them_dong("SoQuy", dict(luc=so_sach._luc(), ngay=str(ngay), loai=loai, quy=quy, so_tien=int(so_tien), ghi_chu=f"'{ghi_chu}" if ghi_chu else ""))
    luu_tru.ghi_nhat_ky("chu_quan", "Ghi thu chi", f"{ngay} {LOAI[loai][0]}: {int(so_tien)}")


def xoa_khoan_cuoi() -> str:
    """Bỏ khoản ghi tay gần nhất khi lỡ gõ sai. Trả tên khoản vừa bỏ."""
    d = luu_tru.doc_bang("SoQuy")
    if d.empty:
        return ""
    ten = LOAI[d["loai"].iloc[-1]][0]
    luu_tru.ghi_bang("SoQuy", d.iloc[:-1])
    luu_tru.ghi_nhat_ky("chu_quan", "Bỏ khoản thu chi ghi nhầm", ten)
    return ten
