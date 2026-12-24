"""SỔ SÁCH – các con số để in phiếu, kiểm kho, tính công nợ. Thuần Python, không gọi AI, không vẽ giao diện.

Mọi số lấy từ cùng một sổ kho với đội agent (mo_phong/ton_kho.py) nên phiếu và web không bao giờ nói khác nhau.
    chung_tu(hom_nay)        → bảng nhập kho, bảng xuất kho, tồn đầu/cuối từng ngày
    ghi_so_ban / ghi_kiem_kho / ghi_tra_tien / luu_cai_dat  → chủ quán nhập tay
"""
import re
from datetime import date, timedelta

import pandas as pd

import cau_hinh
import luu_tru
from mo_phong import ton_kho

MOT = timedelta(days=1)
THU = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
LY_DO_LECH = ["Đếm lại thấy lệch", "Hư, vỡ, đổ", "Dùng thử món mới", "Nhập thiếu sổ"]
# Mức giả định của nhóm cho một tiệm bánh nhỏ ở TP.HCM, chủ quán sửa được ngay trên web
CAI_DAT_MAC_DINH = {"thue": 25_000_000, "luong": 60_000_000, "dien_khac": 7_000_000,
                    "dia_chi": "TP. Hồ Chí Minh", "dien_thoai": "", "nguoi_lap": ""}


def ten_gon(chu) -> str:
    """Bỏ chữ '(tên giả)' trong tên nhà cung cấp khi in phiếu."""
    return re.sub(r"\s*\(tên giả\)", "", str(chu))


def ncc() -> pd.DataFrame:
    d = luu_tru.doc_bang("NhaCungCap").set_index("ma_ncc")
    d["ten"] = d["ten_ncc"].map(ten_gon)
    d["tien_mat"] = d["uu_dai_rieng"].astype(str).str.contains("tiền mặt", case=False)      # trả ngay, không nợ
    return d


# ------------------------------------------------------------------ cài đặt của quán
def cai_dat() -> dict:
    """Chi phí cố định mỗi tháng + thông tin in trên phiếu. da_sua = chủ quán đã tự nhập chi phí."""
    kq = dict(CAI_DAT_MAC_DINH)
    d = luu_tru.doc_bang("CaiDat")
    for r in d.itertuples(index=False):
        if r.khoa in kq:
            kq[r.khoa] = int(float(r.gia_tri or 0)) if isinstance(CAI_DAT_MAC_DINH[r.khoa], int) else str(r.gia_tri).lstrip("'")
    kq["da_sua"] = bool(len(d)) and bool(d["khoa"].isin(["thue", "luong", "dien_khac"]).any())
    return kq


def luu_cai_dat(**moi) -> None:
    d = luu_tru.doc_bang("CaiDat")
    for k, v in moi.items():
        if k not in CAI_DAT_MAC_DINH:
            raise KeyError(k)
        if isinstance(CAI_DAT_MAC_DINH[k], int):
            v = int(v)
            if v < 0:
                raise ValueError("Chi phí không được âm")
    giu = d[~d["khoa"].isin(moi)] if len(d) else d
    them = pd.DataFrame([{"khoa": k, "gia_tri": f"'{v}" if isinstance(v, str) else v} for k, v in moi.items()])
    luu_tru.ghi_bang("CaiDat", them if giu.empty else pd.concat([giu, them], ignore_index=True))


# ------------------------------------------------------------------ chứng từ: nhập, xuất, tồn
def _don_da_duyet() -> pd.DataFrame:
    d = luu_tru.doc_bang("DonDeXuat")
    return d[d["trang_thai"].isin(ton_kho.DA_DUYET)]


def nhap_hang(den: date) -> pd.DataFrame:
    """Hàng đã về kho tới hết ngày `den`: mỗi dòng một món của một chuyến. sl_dat = số trên đơn, sl_giao = số giao thật."""
    da_duyet = [r for r in _don_da_duyet().itertuples(index=False) if ton_kho.ngay_cua(r.ngay_lap) <= den]
    thuc, them = ton_kho._ghep_hoa_don(da_duyet, den)
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    nhap = luu_tru.doc_bang("NhapKho")
    gia_hd = {}                                       # giá trên hóa đơn đã bấm Đúng, đổi về đơn vị mua
    for r in nhap.itertuples(index=False):
        q, t = pd.to_numeric(r.cong_kho, errors="coerce"), pd.to_numeric(r.thanh_tien, errors="coerce")
        if q > 0 and t > 0:
            gia_hd[str(r.ngay_kho)[:10], r.ma_ncc, r.ma_nl] = float(t) / float(q)
    dong = []
    for i, r in enumerate(da_duyet):
        ngay = ton_kho.ngay_cua(r.ngay_giao)
        if ngay > den:
            continue
        dat = float(r.so_luong)
        giao = float(thuc.get(i, dat))
        gia = next((g for (n, c, m), g in gia_hd.items() if c == r.ma_ncc and m == r.ma_nl and 0 <= (date.fromisoformat(n) - ngay).days <= 2),
                   float(r.thanh_tien) / dat)
        dong.append(dict(ngay=ngay, ma_ncc=r.ma_ncc, ma_don=r.ma_don, ma_nl=r.ma_nl, sl_dat=dat, sl_giao=giao, don_gia=round(gia), co_hoa_don=i in thuc))
    for ngay, ds in them.items():
        for ma_nl, q, g in ds:
            hd = nhap[(nhap["ma_nl"] == ma_nl) & (nhap["ngay_kho"].astype(str).str[:10] == str(ngay))]
            dong.append(dict(ngay=ngay, ma_ncc=hd["ma_ncc"].iloc[-1] if len(hd) else "", ma_don="", ma_nl=ma_nl, sl_dat=0.0, sl_giao=q,
                             don_gia=round(g), co_hoa_don=True))
    d = pd.DataFrame(dong, columns=["ngay", "ma_ncc", "ma_don", "ma_nl", "sl_dat", "sl_giao", "don_gia", "co_hoa_don"])
    d["ten_nl"], d["don_vi"] = d["ma_nl"].map(nl["ten_nl"]), d["ma_nl"].map(nl["don_vi_mua"])
    d["thanh_tien"] = (d["sl_giao"] * d["don_gia"]).round().astype(int) if len(d) else []
    return d.sort_values(["ngay", "ma_ncc", "ma_nl"], ignore_index=True)


def the_kho(den: date) -> pd.DataFrame:
    """Mỗi dòng = một món một ngày: tồn đầu, nhập, dùng, hủy, điều chỉnh kiểm kho, tồn cuối. Kèm đơn giá và tên."""
    d = ton_kho.tao_lai(den)
    for c in ("ton_dau", "nhap", "da_dung", "huy", "dieu_chinh", "thieu"):
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0) if c in d else 0.0
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    bg = luu_tru.doc_bang("BangGia")
    d["ten_nl"], d["don_vi"] = d["ma_nl"].map(nl["ten_nl"]), d["ma_nl"].map(nl["don_vi_mua"])
    d["don_gia"] = d["ma_nl"].map(bg.groupby("ma_nl")["don_gia_vnd"].min())
    return d


def cong_no(hom_nay: date) -> pd.DataFrame:
    """Mỗi nhà cung cấp: đã mua bao nhiêu, đã trả bao nhiêu, còn nợ. Chỗ mua tiền mặt thì coi như trả ngay."""
    mua = nhap_hang(hom_nay).groupby("ma_ncc")["thanh_tien"].sum()
    t = luu_tru.doc_bang("ThanhToanNCC")
    tra = pd.to_numeric(t["so_tien"], errors="coerce").groupby(t["ma_ncc"]).sum() if len(t) else pd.Series(dtype=float)
    n = ncc()
    d = pd.DataFrame({"ten": n["ten"], "tien_mat": n["tien_mat"], "mua": mua, "tra": tra}).reindex(n.index)
    d[["mua", "tra"]] = d[["mua", "tra"]].fillna(0)
    d.loc[d["tien_mat"], "tra"] = d["mua"]
    d["no"] = d["mua"] - d["tra"]
    return d[(d["mua"] > 0) | (d["tra"] > 0)]


# ------------------------------------------------------------------ chủ quán nhập tay
def _luc() -> str:
    return cau_hinh.bay_gio().strftime("%Y-%m-%d %H:%M:%S")


def so_ban(ngay: date) -> pd.DataFrame:
    """Số bán của một ngày, đủ mọi món theo thứ tự thực đơn. da_co = ngày này đã có số trong sổ."""
    mon = luu_tru.doc_bang("DanhMucMon")[["ma_mon", "ten_mon", "gia_ban_vnd"]]
    b = luu_tru.doc_bang("BanHang")
    b = b[pd.to_datetime(b["ngay"]).dt.date == ngay]
    kq = mon.assign(so_luong=mon["ma_mon"].map(b.set_index("ma_mon")["so_luong"]))
    kq.attrs["da_co"] = bool(len(b))
    kq["so_luong"] = kq["so_luong"].fillna(0).astype(int)
    return kq


def ghi_so_ban(ngay: date, so_luong: dict) -> None:
    """so_luong: {ma_mon: số cái}. Ghi đè đúng ngày đó, các ngày khác giữ nguyên."""
    mon = luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")["ten_mon"]
    if set(so_luong) != set(mon.index):
        raise ValueError("Phải có số của đủ mọi món (món không bán thì ghi 0)")
    if any(int(v) != v or v < 0 or v > 100_000 for v in so_luong.values()):
        raise ValueError("Số bán phải là số nguyên, không âm")
    b = luu_tru.doc_bang("BanHang")
    b["ngay"] = pd.to_datetime(b["ngay"])
    moi = pd.DataFrame([{"ngay": pd.Timestamp(ngay), "thu": THU[ngay.weekday()], "ma_mon": m, "ten_mon": mon[m], "so_luong": int(so_luong[m]),
                         "dong_cua": int(sum(so_luong.values()) == 0)} for m in mon.index])
    b = pd.concat([b[b["ngay"].dt.date != ngay], moi], ignore_index=True).sort_values(["ngay", "ma_mon"], ignore_index=True)
    luu_tru.ghi_bang("BanHang", b)
    luu_tru.ghi_nhat_ky("chu_quan", "Nhập số bán", f"{ngay}: {sum(so_luong.values())} cái")


def doc_file_ban(ten_file: str, du_lieu: bytes) -> dict:
    """File xuất từ máy tính tiền (Excel hoặc CSV) → {ngày: {ma_mon: số cái}}, kèm danh sách tên món không nhận ra.

    Chỉ cần 3 cột: ngày, tên món (hoặc mã món), số lượng. Tên cột viết kiểu gì cũng được miễn có các chữ đó.
    """
    from io import BytesIO
    df = pd.read_csv(BytesIO(du_lieu), sep=None, engine="python") if ten_file.lower().endswith(".csv") else pd.read_excel(BytesIO(du_lieu))
    bo = lambda s: luu_tru_bo_dau(str(s))
    cot = {}
    for c in df.columns:
        k = bo(c)
        for loai, tu in (("ngay", ("ngay", "date")), ("sl", ("so luong", "sl", "qty", "quantity")), ("mon", ("ma mon", "ten mon", "mon", "ten hang", "san pham", "item"))):
            if loai not in cot and any(t in k for t in tu):
                cot[loai] = c
                break
    thieu = [t for k, t in (("ngay", "ngày"), ("mon", "tên món"), ("sl", "số lượng")) if k not in cot]
    if thieu:
        raise ValueError("File thiếu cột " + ", ".join(thieu))
    mon = luu_tru.doc_bang("DanhMucMon")
    tra = {bo(r.ten_mon): r.ma_mon for r in mon.itertuples()} | {bo(r.ma_mon): r.ma_mon for r in mon.itertuples()}
    ngay = pd.to_datetime(df[cot["ngay"]], errors="coerce", dayfirst=not df[cot["ngay"]].astype(str).str.match(r"\d{4}-").all())
    sl = pd.to_numeric(df[cot["sl"]], errors="coerce")
    ma = df[cot["mon"]].map(lambda x: tra.get(bo(x)))
    if ngay.isna().any() or sl.isna().any():
        raise ValueError(f"Dòng {int((ngay.isna() | sl.isna()).idxmax()) + 2} trong file có ngày hoặc số lượng không đọc được")
    if ((sl < 0) | (sl % 1 != 0)).any():            # "1.200" mà đọc thành 1,2 thì thà báo lỗi còn hơn ghi sai
        raise ValueError(f"Dòng {int(((sl < 0) | (sl % 1 != 0)).idxmax()) + 2} trong file có số lượng không phải số nguyên")
    la = sorted(set(df[cot["mon"]][ma.isna()].astype(str)))
    kq = {}
    for n, m, q in zip(ngay.dt.date, ma, sl):
        if isinstance(m, str):                       # món lạ ra NaN hoặc None tùy bản pandas
            kq.setdefault(n, {x: 0 for x in mon["ma_mon"]})[m] += int(q)
    return {"ngay": kq, "la": la}


def luu_tru_bo_dau(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").replace("_", " ").replace("-", " ").split())


def ghi_kiem_kho(ngay: date, dem: dict, ly_do: str = "", nguoi: str = "") -> list:
    """dem: {ma_nl: số đếm được}. Chỉ ghi món lệch so với sổ. Trả [(tên, theo sổ, đếm được, đơn vị)]."""
    so = ton_kho.xem_ton(ngay).set_index("ma_nl")["ton_hien_tai"]
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    lech = []
    for m, q in dem.items():
        q = float(q)
        if q < 0:
            raise ValueError("Số đếm không được âm")
        if abs(q - so[m]) >= 0.005:
            lech.append(dict(luc=_luc(), ngay=str(ngay), ma_nl=m, so_sach=round(float(so[m]), 4), so_dem=q, ly_do=ly_do, nguoi=nguoi))
    if lech:
        luu_tru.them_dong("KiemKho", lech)
        ton_kho.cap_nhat_ton_kho(ngay)
        luu_tru.ghi_nhat_ky("thu_kho", "Kiểm kho", f"{ngay}: sửa {len(lech)} món")
    return [(nl.at[x["ma_nl"], "ten_nl"], x["so_sach"], x["so_dem"], nl.at[x["ma_nl"], "don_vi_mua"]) for x in lech]


def ghi_tra_tien(ngay: date, ma_ncc: str, so_tien: int, ghi_chu: str = "") -> None:
    no = cong_no(ngay)
    if ma_ncc not in no.index or so_tien <= 0:
        raise ValueError("Số tiền trả phải lớn hơn 0")
    if so_tien > no.at[ma_ncc, "no"] + 0.5:
        raise ValueError(f"Chỉ còn nợ {no.at[ma_ncc, 'no']:,.0f}đ, không trả dư được".replace(",", "."))
    luu_tru.them_dong("ThanhToanNCC", dict(luc=_luc(), ngay=str(ngay), ma_ncc=ma_ncc, so_tien=int(so_tien), ghi_chu=ghi_chu))
