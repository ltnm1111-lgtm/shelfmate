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
                    "von_tien_mat": 20_000_000, "von_ngan_hang": 100_000_000, "ban_ck": 50,      # tiền có tối 3/7, bao nhiêu % khách chuyển khoản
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
    kq["da_sua_von"] = bool(len(d)) and bool(d["khoa"].isin(["von_tien_mat", "von_ngan_hang", "ban_ck"]).any())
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
        q, t = ton_kho.luong_phieu(r), pd.to_numeric(r.thanh_tien, errors="coerce")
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


def hanh_trinh(hom_nay: date, don: pd.DataFrame = None) -> list:
    """Mỗi đơn của mỗi nhà cung cấp đang ở bước nào, mới nhất đứng trước. Trang Chủ quán và Sổ sách cùng đọc từ đây.

    buoc: 4 cặp (trạng thái, chữ) cho Duyệt, Gửi, Nhận hàng, Trả tiền. Trạng thái: xong | dang | loi | cho.
    dong: từng món, nhan = None khi hàng chưa về, co_hd = đã thấy trên hóa đơn.
    Trả tiền: tiền đã trả được trừ vào chuyến giao cũ nhất trước.
    """
    mau = don is not None                           # đơn xem thử, không có trong sổ
    don = don if mau else luu_tru.doc_bang("DonDeXuat")
    don = don[don["trang_thai"].isin(["cho_duyet", *ton_kho.DA_DUYET])] if len(don) else don
    if don.empty:
        return []
    n = ncc()
    giao_cua = {k: ton_kho.ngay_cua(g["ngay_giao"].iloc[0]) for k, g in don.groupby(["ma_don", "ma_ncc"])}
    ve = nhap_hang(hom_nay) if not mau else pd.DataFrame(columns=["ngay", "ma_ncc", "ma_don", "ma_nl", "sl_dat", "sl_giao", "co_hoa_don", "thanh_tien", "ten_nl", "don_vi"])

    def cua_don(r):                                 # hàng giao ngoài đơn thì xếp vào đơn giao cùng đợt của bên đó
        if r.ma_don:
            return r.ma_don
        gan = [k[0] for k, g in giao_cua.items() if k[1] == r.ma_ncc and 0 <= (r.ngay - g).days <= 2]
        return max(gan, default="")
    ve = ve.assign(thuoc=[cua_don(r) for r in ve.itertuples()])
    t = luu_tru.doc_bang("ThanhToanNCC")
    con_tra = pd.to_numeric(t["so_tien"], errors="coerce").groupby(t["ma_ncc"]).sum().to_dict() if len(t) else {}
    no = {}
    for (_, ma_ncc, ma_don), g in ve.groupby(["ngay", "ma_ncc", "thuoc"]):
        tien = float(g["thanh_tien"].sum())
        tra = tien if ma_ncc in n.index and n.at[ma_ncc, "tien_mat"] else min(tien, con_tra.get(ma_ncc, 0))
        con_tra[ma_ncc] = con_tra.get(ma_ncc, 0) - tra
        no[ma_don, ma_ncc] = no.get((ma_don, ma_ncc), 0) + tien - tra
    tin = luu_tru.doc_bang("TinNhanNCC")
    chu = lambda x: "" if pd.isna(x) else str(x or "")
    da_bao = [(r["ma_don"], r["ma_ncc"], chu(r.get("noi_dung")), chu(r.get("chi_tiet"))) for r in tin.to_dict("records") if r.get("loai") == "bao_loi"]       # cột loai chỉ có sau tin đầu tiên cần tới nó
    kq = []
    for (ma_don, ma_ncc), g in don.groupby(["ma_don", "ma_ncc"]):
        giao, tt = giao_cua[ma_don, ma_ncc], set(g["trang_thai"])
        v = ve[(ve["thuoc"] == ma_don) & (ve["ma_ncc"] == ma_ncc)]
        da_ve = "cho_duyet" not in tt and giao <= hom_nay
        dong = []
        for r in g.to_dict("records"):
            x = v[(v["ma_nl"] == r["ma_nl"]) & (v["ma_don"] != "")]
            dong.append({**r, "nhan": float(x["sl_giao"].sum()) if da_ve and len(x) else None, "co_hd": bool(len(x) and x["co_hoa_don"].any())})
        for r in v[v["ma_don"] == ""].itertuples():
            dong.append({"ma_nl": r.ma_nl, "ten_nl": r.ten_nl, "don_vi": r.don_vi, "so_luong": 0.0, "nhan": float(r.sl_giao), "co_hd": True, "muc": "on", "ly_do": "", "ly_do_soat": ""})
        for d in dong:
            chenh = (d["nhan"] or 0) - float(d["so_luong"])
            d["lech"] = 0.0 if d["nhan"] is None or abs(chenh) <= 0.01 * float(d["so_luong"]) else chenh
        co_hd = any(d["co_hd"] for d in dong)
        thieu, du = sum(d["lech"] < 0 for d in dong), sum(d["lech"] > 0 for d in dong)
        chua_thay = sum(co_hd and not d["co_hd"] for d in dong)
        bu = ton_kho.la_giao_bu(ma_don)
        # Đơn mới và hàng bù về chung một phiếu thì chỉ nhắn một tin, ghi theo mã đơn mới. Tin đó có kể đủ món sai của đơn này thì cũng là đã báo.
        sai = [d["ten_nl"] for d in dong if d["lech"] or (co_hd and not d["co_hd"])]
        bao = [ct for m, n_, nd, ct in da_bao if n_ == ma_ncc and (m == ma_don or (sai and giao_cua.get((m, n_)) == giao and all(f"- {x}:" in nd for x in sai)))]
        b1 = ("xong", "Hẹn giao bù") if bu else ("dang", "Chờ duyệt") if "cho_duyet" in tt else ("xong", "Đã duyệt")
        b2 = ("cho", "Gửi đơn") if "cho_duyet" in tt else ("xong", "Đã gửi") if tt == {"da_gui"} else ("loi", "Chưa gửi được")
        if not da_ve:
            b3 = ("cho", f"Giao {giao:%d/%m}")
        elif not co_hd:
            b3 = ("dang", "Chờ hóa đơn")
        elif thieu or du or chua_thay:
            b3 = ("loi", "Nhận " + ", ".join(([f"thiếu {thieu + chua_thay} món"] if thieu + chua_thay else []) + ([f"dư {du} món"] if du else [])))
        else:
            b3 = ("xong", "Nhận đủ")
        con_no = no.get((ma_don, ma_ncc), 0.0)
        tien_mat = bool(n.at[ma_ncc, "tien_mat"])
        b4 = ("cho", "Trả tiền") if not da_ve else ("xong", "Trả tiền mặt" if tien_mat else "Đã trả tiền") if con_no < 1 else ("dang", "Chưa trả tiền")
        kq.append({"ma_don": ma_don, "ma_ncc": ma_ncc, "ten": n.at[ma_ncc, "ten"], "ngay_lap": ton_kho.ngay_cua(g["ngay_lap"].iloc[0]), "ngay_giao": giao, "cho_duyet": "cho_duyet" in tt,
                   "tien_dat": float(pd.to_numeric(g["thanh_tien"]).sum()), "tien_nhan": float(v["thanh_tien"].sum()), "con_no": con_no, "da_ve": da_ve, "co_hd": co_hd,
                   "da_bao": bool(bao), "chot": bao[-1] if bao else "", "giao_bu": bu, "lech": bool(thieu or du or chua_thay), "buoc": [b1, b2, b3, b4], "dong": dong})
    return sorted(kq, key=lambda h: (-h["ngay_lap"].toordinal(), h["ma_ncc"]))


def gom_chuyen(cac: list) -> list:
    """Gom các đơn của hanh_trinh theo (nhà cung cấp, ngày giao): sáng đó bên này phải giao tổng cộng những gì, bao nhiêu là đơn mới, bao nhiêu là giao bù.

    Trả [{ma_ncc, ten, ngay_giao, cac: [đơn], tien, cho_duyet, da_ve, co_hd, dong: [{ma_nl, ten_nl, don_vi, moi, bu, tong, nhan}]}], giữ thứ tự gặp trước.
    """
    nhom = {}
    for h in cac:
        nhom.setdefault((h["ma_ncc"], h["ngay_giao"]), []).append(h)
    ra = []
    for (ma, ngay), hs in nhom.items():
        hs.sort(key=lambda h: h["giao_bu"])                # đơn mới trước, hàng bù sau
        mon = {}
        for h in hs:
            for d in h["dong"]:
                x = mon.setdefault(d["ma_nl"], {"ma_nl": d["ma_nl"], "ten_nl": d["ten_nl"], "don_vi": d["don_vi"], "moi": 0.0, "bu": 0.0, "nhan": None})
                x["bu" if h["giao_bu"] else "moi"] += float(d["so_luong"])
                if d["nhan"] is not None and h["co_hd"]:
                    x["nhan"] = (x["nhan"] or 0.0) + float(d["nhan"])
        ra.append({"ma_ncc": ma, "ten": hs[0]["ten"], "ngay_giao": ngay, "cac": hs, "tien": sum(h["tien_dat"] for h in hs), "cho_duyet": any(h["cho_duyet"] for h in hs),
                   "da_ve": all(h["da_ve"] for h in hs), "co_hd": any(h["co_hd"] for h in hs), "dong": [{**x, "tong": x["moi"] + x["bu"]} for x in mon.values()]})
    return ra


def giao_dung(hom_nay: date) -> dict:
    """{ma_ncc: (số chuyến đúng, số chuyến đã đối chiếu)}. Chỉ đếm chuyến CÓ hóa đơn; chưa có hóa đơn thì không biết nên không khen."""
    h = nhap_hang(hom_nay)
    h = h[(h["ma_don"] != "") & h["co_hoa_don"] & ~h["ma_don"].map(ton_kho.la_giao_bu).astype(bool)]
    ra = {}
    for (_, ma_ncc), g in h.groupby(["ma_don", "ma_ncc"]):
        dung, tong = ra.get(ma_ncc, (0, 0))
        ra[ma_ncc] = (dung + bool(((g["sl_giao"] - g["sl_dat"]).abs() <= 0.01 * g["sl_dat"]).all()), tong + 1)
    return ra


def gia_mua() -> pd.Series:
    """Giá rẻ nhất đang có của một đơn vị mua, dùng để quy hàng trong kho ra tiền."""
    return luu_tru.doc_bang("BangGia").groupby("ma_nl")["don_gia_vnd"].min().astype(float)


def _cho_doi() -> pd.DataFrame:
    n = luu_tru.doc_bang("NhapKho")
    if n.empty or "cong_phieu" not in n:
        return n.iloc[0:0]
    du = pd.to_numeric(n["cong_phieu"], errors="coerce") - pd.to_numeric(n["cong_kho"], errors="coerce")
    return n.assign(du=du)[(du > 0.005) & (n["doi"].fillna("").astype(str) != "xong")]


def tien_doi(hom_nay: date) -> list:
    """Phiếu tính tiền nhiều hơn hàng nhận thật, nhà cung cấp chưa trừ lại. Công nợ tính theo hàng thật nên ĐÃ không gồm các khoản này."""
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    return [{"ma_ncc": r.ma_ncc, "ngay": ton_kho.ngay_cua(r.ngay_kho), "ten_nl": nl.at[r.ma_nl, "ten_nl"], "don_vi": nl.at[r.ma_nl, "don_vi_mua"],
             "thieu": float(r.du), "tien": round(float(r.thanh_tien) * float(r.du) / ton_kho.luong_phieu(r))}
            for r in _cho_doi().itertuples() if ton_kho.ngay_cua(r.ngay_kho) <= hom_nay]


def ghi_da_doi(ma_ncc: str) -> None:
    n, cho = luu_tru.doc_bang("NhapKho"), _cho_doi()
    n["doi"] = n["doi"].astype(object)
    n.loc[cho.index[cho["ma_ncc"] == ma_ncc], "doi"] = "xong"
    luu_tru.ghi_bang("NhapKho", n)
    luu_tru.ghi_nhat_ky("chu_quan", "Đã đòi xong khoản tính dư", ma_ncc)


def doan_va_ban(hom_nay: date, so_ngay: int = 7) -> list:
    """Mỗi ngày gần đây: đoán bao nhiêu, bán bao nhiêu. Chỉ lấy ngày mô hình CHƯA học, để không khoe số đã biết trước.

    [{ngay, doan, ban, mon: DataFrame(doan, ban) theo ma_mon}], ngày mới nhất đứng cuối."""
    from agents import du_bao
    moc = date.fromisoformat(str(du_bao._nap_mo_hinh()["ngay_cuoi_train"])[:10])
    b = luu_tru.doc_bang("BanHang")
    b["ngay"] = pd.to_datetime(b["ngay"]).dt.date
    b = b[pd.to_numeric(b["dong_cua"], errors="coerce").fillna(0) == 0]
    ra = []
    for i in range(so_ngay - 1, -1, -1):
        d = hom_nay - MOT * i
        that = b[b["ngay"] == d]
        if d <= moc or that.empty:
            continue
        m = pd.DataFrame({"doan": du_bao.du_bao(d, 1).set_index("ma_mon")["du_bao"], "ban": that.groupby("ma_mon")["so_luong"].sum()}).fillna(0)
        ra.append({"ngay": d, "doan": float(m["doan"].sum()), "ban": float(m["ban"].sum()), "mon": m})
    return ra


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
    ghi_nhieu_ngay({ngay: so_luong})


def ghi_nhieu_ngay(cac_ngay: dict) -> None:
    """{ngày: {ma_mon: số cái}}. Ghi một lần rồi tính lại tồn, để đơn soạn sau đó dùng đúng kho mới."""
    for ngay, so_luong in sorted(cac_ngay.items()):
        _ghi_mot_ngay(ngay, so_luong)
    nay = cau_hinh.hom_nay()
    if nay > ton_kho.MOC and min(cac_ngay) <= nay:
        try:
            ton_kho.cap_nhat_ton_kho(nay)
        except ValueError as loi:                    # còn ngày chưa nhập số bán thì chưa tính được tồn, nhập đủ sẽ tính
            print("Chưa tính lại tồn:", loi)


def _ghi_mot_ngay(ngay: date, so_luong: dict) -> None:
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


def da_nhap_ban(ngay: date):
    """Số cái chủ quán đã tự nhập hoặc tải lên cho ngày này, None nếu chưa. Đọc nhật ký vì sổ demo có sẵn số bán mọi ngày."""
    nk = luu_tru.doc_bang("NhatKy")
    if nk.empty or not ((nk["viec"] == "Nhập số bán") & nk["chi_tiet"].astype(str).str.startswith(f"{ngay}:")).any():
        return None
    return int(so_ban(ngay)["so_luong"].sum())


def sau_khi_ban(ngay: date) -> dict:
    """Số bán của một ngày kéo theo những gì: {tong, doan (None nếu mô hình đã học ngày đó), tien, dung: [(tên, lượng, đơn vị)] nhiều tiền đứng trước}."""
    b = so_ban(ngay)
    d = doan_va_ban(ngay, 1)
    nl, _, gia, can = ton_kho.du_lieu()
    dung = [(nl.at[m, "ten_nl"], float(q), nl.at[m, "don_vi_mua"], float(q) * float(gia[m])) for m, q in can.loc[ngay].items() if q > 0]
    return {"tong": int(b["so_luong"].sum()), "doan": round(d[0]["doan"]) if d else None, "tien": float((b["so_luong"] * b["gia_ban_vnd"]).sum()),
            "dung": [x[:3] for x in sorted(dung, key=lambda x: -x[3])]}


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


LY_DO_CHINH = ["Khách đặt riêng", "Khuyến mãi", "Thời tiết", "Lễ hoặc sự kiện gần quán", "Lý do khác"]


def ghi_chinh(ngay: date, ma_mon: str, them: int, ly_do: str) -> None:
    """Chủ quán biết điều máy không biết: thêm (hoặc bớt) mấy cái cho một món của một ngày. them = 0 là bỏ chỉnh."""
    ten = luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")["ten_mon"]
    if ma_mon not in ten.index or int(them) != them or abs(them) > 10_000:
        raise ValueError("Số thêm bớt phải là số nguyên, tối đa 10.000 cái")
    if ly_do not in LY_DO_CHINH:
        raise ValueError("Chọn lý do để sau này còn biết vì sao đã chỉnh")
    luu_tru.them_dong("ChinhDuBao", dict(luc=_luc(), ngay=str(ngay), ma_mon=ma_mon, them=int(them), ly_do=ly_do))
    luu_tru.ghi_nhat_ky("chu_quan", "Chỉnh số bánh", f"{ngay} {ten[ma_mon]}: {int(them):+d} cái, {ly_do}")


def ghi_tra_tien(ngay: date, ma_ncc: str, so_tien: int, ghi_chu: str = "", quy: str = "ngan_hang") -> None:
    no = cong_no(ngay)
    if ma_ncc not in no.index or so_tien <= 0:
        raise ValueError("Số tiền trả phải lớn hơn 0")
    if so_tien > no.at[ma_ncc, "no"] + 0.5:
        raise ValueError(f"Chỉ còn nợ {no.at[ma_ncc, 'no']:,.0f}đ, không trả dư được".replace(",", "."))
    luu_tru.them_dong("ThanhToanNCC", dict(luc=_luc(), ngay=str(ngay), ma_ncc=ma_ncc, so_tien=int(so_tien), ghi_chu=ghi_chu, quy=quy))
