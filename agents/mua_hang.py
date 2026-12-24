"""AGENT MUA HÀNG – bạn Mua hàng phụ trách. Thuần Python, không gọi AI.

Giao kèo (GIAO_KEO.md mục 3):
    lap_don(du_bao: pd.DataFrame, ton_kho: pd.DataFrame, ngay: date) -> list[dict]
        du_bao : bảng từ agents.du_bao.du_bao() (cột ngay, ma_mon, du_bao, do_lech)
        ton_kho: cột ma_nl, ton_hien_tai, dang_ve (đơn vị mua: kg, gói, hộp...)
                 + cột lo (không bắt buộc): hạn từng lô, để không tính hàng sắp hết hạn là "còn"
        ngay   : ngày lập đơn (tối nay, đặt lúc 21h)
        mỗi dòng trả về:
        {"ma_nl", "ten_nl", "ma_ncc", "so_luong", "don_vi", "don_gia", "thanh_tien",
         "ngay_giao" (str YYYY-MM-DD), "ly_do" (1 câu tiếng Việt)}
        Không cần đặt thì không có dòng.

Cách tính cho TỪNG nguyên liệu:
  1. Dùng mỗi ngày = dự báo món × định lượng (gram) ÷ quy đổi sang đơn vị mua.
  2. Chọn nhà cung cấp: rẻ nhất (giá sau chiết khấu) trong số NCC "kịp giao"
     (tồn + đang về đủ dùng tới sáng hôm hàng về). Đại Phát (NCC03) chỉ là dự phòng.
  3. "Lô sau" = lô đặt từ tối mai trở đi, về sớm nhất mà về SAU lô này.
  4. KHI NÀO đặt: tồn + đang về không đủ dùng tới lúc lô sau về, thêm SO_NGAY_PHU_THEM ngày + dự phòng.
     Nhờ ngày thêm này, món nào kho báo "sắp hết" (không đủ 2 ngày tới) thì agent cũng đặt.
     Dự phòng = độ lệch 1 ngày × căn bậc hai số ngày × HE_SO_AN_TOAN.
     ĐẶT BAO NHIÊU: đủ dùng theo nhóm hàng (SO_NGAY_TRU): hàng khô khoảng 1 tuần, đồ lạnh vài ngày, đồ tươi mua sát ngày.
     GOM ĐƠN: đã phải gọi một nhà cung cấp thì châm đầy luôn các món khác của họ, khỏi mai lại gọi.
     NCC dự phòng (giá cao, gọi lúc gấp) thì chỉ mua đủ qua cơn.
  5. Làm tròn LÊN theo gói tối thiểu; cắt bớt nếu không dùng kịp trước hạn dùng.
  6. Gộp theo NCC: đơn dưới mức tối thiểu thì bù thêm gói vào món dùng nhanh nhất (hết sớm, không chôn vốn).
"""
import math
import re
from datetime import date, timedelta

import pandas as pd

import luu_tru

# ---- Quy tắc nghiệp vụ: muốn đổi thì đổi ở đây ----
HE_SO_AN_TOAN = 1.0                 # dự phòng = 1 độ lệch chuẩn (giống bản mô phỏng tồn kho)
SO_NGAY_PHU_THEM = 1                # 0 = chỉ lo đủ tới lô sau, sát quá nên hay hụt hàng
SO_NGAY_TRU = ((30, 7), (7, 4), (0, 0))   # (hạn dùng TRÊN mấy ngày, mỗi lần đặt đủ dùng mấy ngày); 0 = mua sát ngày
NCC_DU_PHONG = {"NCC03"}            # Đại Phát: chỉ dùng khi không NCC chính nào kịp giao
SO_NGAY_CAN_DU_BAO = 10             # xin Dự báo 10 ngày: 7 ngày trữ + chờ giao qua Chủ nhật
SO_NGAY_XET_HAN_DUNG_TOI_DA = 30    # hạn dùng dài hơn mức này thì khỏi phải cắt bớt
SAI_SO = 1e-9
TEN_THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


# ------------------------------------------------------------------ Hàm nhỏ
def _so_hay(gia_tri, mac_dinh):
    """Số hoặc giá trị mặc định nếu ô trống (NaN/None)."""
    return mac_dinh if pd.isna(gia_tri) else float(gia_tri)


def _so(x):
    """In số gọn cho câu lý do: 7.0 → '7', 1.4142 → '1.4'."""
    s = f"{float(x):.1f}"
    return s[:-2] if s.endswith(".0") else s


def _tien(x):
    return f"{int(x):,}".replace(",", ".") + "đ"


def _co_giao_chu_nhat(lich_giao):
    """Lịch ghi 'Thứ 2–Thứ 7' nghĩa là không giao Chủ nhật; còn lại coi như giao mọi ngày."""
    chu = re.sub(r"\s*[-–—]\s*", "-", str(lich_giao).lower())
    return not ("thứ 2-thứ 7" in chu or "t2-t7" in chu)


def _chiet_khau(uu_dai):
    """Đọc '5%' trong cột uu_dai_rieng → 0.05. Không có % → 0."""
    if pd.isna(uu_dai):
        return 0.0
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", str(uu_dai))
    return float(m.group(1).replace(",", ".")) / 100 if m else 0.0


def _doc_ncc():
    """Bảng NhaCungCap → dict {ma_ncc: thông tin đã làm sạch}."""
    ket_qua = {}
    for _, r in luu_tru.doc_bang("NhaCungCap").iterrows():
        ket_qua[r["ma_ncc"]] = {
            "thoi_gian": max(int(_so_hay(r.get("thoi_gian_giao_ngay"), 1)), 1),
            "giao_cn": _co_giao_chu_nhat(r.get("lich_giao")),
            "toi_thieu": int(_so_hay(r.get("don_toi_thieu_vnd"), 0)),
            "chiet_khau": _chiet_khau(r.get("uu_dai_rieng")),
        }
    return ket_qua


def _doc_ton(ton_kho):
    """Bảng tồn kho → dict {ma_nl: (tồn hiện tại, đang về)}. Thiếu dòng = 0."""
    ket_qua = {}
    for _, r in ton_kho.iterrows():
        ket_qua[r["ma_nl"]] = (_so_hay(r.get("ton_hien_tai"), 0.0), _so_hay(r.get("dang_ve"), 0.0))
    return ket_qua


def _doc_lo(ton_kho):
    """Cột `lo` (không bắt buộc) → {ma_nl: [(ngày cuối còn dùng được, số lượng)]}, lô gần hết hạn đứng trước."""
    ket_qua = {}
    for r in ton_kho.to_dict("records"):
        chu = r.get("lo")
        if isinstance(chu, str) and chu:
            ket_qua[r["ma_nl"]] = sorted((date.fromisoformat(a), float(q)) for a, q in (x.split(":") for x in chu.split(";")))
    return ket_qua


def _se_hu(lo, ngay_dung, tu, den, tb):
    """Trong số hàng đang có, bao nhiêu sẽ HẾT HẠN trước khi kịp dùng, tính tới ngày `den` (dùng lô cũ trước)."""
    con, hu, x = [list(l) for l in lo], 0.0, tu
    while x <= den:
        hu += sum(q for han, q in con if han < x)
        con = [l for l in con if l[0] >= x]
        can = ngay_dung[x][0] if x in ngay_dung else tb
        for l in con:
            lay = min(l[1], can)
            l[1] -= lay
            can -= lay
        x += timedelta(days=1)
    return hu


# ------------------------------------------------------------------ Lịch giao hàng
def _ngay_ve(ngay_dat, ncc):
    """Đặt tối ngày_dat (21h) → sáng ngày nào hàng về. NCC không giao Chủ nhật thì lùi sang Thứ Hai."""
    ve = ngay_dat + timedelta(days=ncc["thoi_gian"])
    if ve.weekday() == 6 and not ncc["giao_cn"]:
        ve += timedelta(days=1)
    return ve


def _ngay_ve_lo_sau(ngay, a1, ncc):
    """Ngày về của 'lô sau': lô đặt từ tối mai trở đi, về sớm nhất mà về SAU ngày a1."""
    for k in range(1, 15):
        a = _ngay_ve(ngay + timedelta(days=k), ncc)
        if a > a1:
            return a
    return a1 + timedelta(days=1)


# ------------------------------------------------------------------ Nhu cầu
def _nhu_cau_theo_nl(du_bao, dinh_luong, nguyen_lieu):
    """Dự báo món → nhu cầu nguyên liệu (đơn vị mua).
    Trả về {ma_nl: {ngày: (lượng dùng, phương sai)}}.
    Phương sai cộng dồn giữa các món (coi các món sai lệch độc lập, như bản mô phỏng)."""
    db = du_bao.copy()
    db["ngay"] = pd.to_datetime(db["ngay"]).dt.date
    if "do_lech" not in db.columns:
        db["do_lech"] = 0.0
    db["do_lech"] = db["do_lech"].fillna(0.0)

    bang = db.merge(dinh_luong[["ma_mon", "ma_nl", "luong_tren_1_mon"]], on="ma_mon")
    bang["quy_doi"] = bang["ma_nl"].map(nguyen_lieu["quy_doi_1_don_vi_mua"])
    bang = bang.dropna(subset=["quy_doi"])

    he_so = bang["luong_tren_1_mon"] / bang["quy_doi"]          # gram/món → đơn vị mua/món
    bang["dung"] = bang["du_bao"] * he_so
    bang["phuong_sai"] = (bang["do_lech"] * he_so) ** 2
    gop = bang.groupby(["ma_nl", "ngay"])[["dung", "phuong_sai"]].sum()

    ket_qua = {}
    for (ma_nl, ngay_x), r in gop.iterrows():
        ket_qua.setdefault(ma_nl, {})[ngay_x] = (float(r["dung"]), float(r["phuong_sai"]))
    return ket_qua


def _dung(ngay_dung, tu, den, tb):
    """Tổng lượng dùng từ ngày `tu` tới ngày `den` (gồm cả 2 đầu).
    Ngày nào ngoài tầm dự báo thì lấy trung bình ngày `tb`."""
    tong, x = 0.0, tu
    while x <= den:
        tong += ngay_dung[x][0] if x in ngay_dung else tb
        x += timedelta(days=1)
    return tong


# ------------------------------------------------------------------ Chọn NCC
def _chon_phuong_an(ung_vien):
    """Rẻ nhất trong NCC chính kịp giao → rẻ nhất trong NCC dự phòng kịp giao
    → không ai kịp thì lấy NCC về sớm nhất (và sẽ có cảnh báo)."""
    chinh_kip = [p for p in ung_vien if p["kip"] and p["ma_ncc"] not in NCC_DU_PHONG]
    if chinh_kip:
        return min(chinh_kip, key=lambda p: (p["gia_sau"], p["a1"]))
    du_phong_kip = [p for p in ung_vien if p["kip"]]
    if du_phong_kip:
        return min(du_phong_kip, key=lambda p: (p["gia_sau"], p["a1"]))
    if ung_vien:
        return min(ung_vien, key=lambda p: (p["a1"], p["gia_sau"]))
    return None


# ------------------------------------------------------------------ Lập 1 dòng cho 1 nguyên liệu
def _so_ngay_tru(han):
    return next(so for tren, so in SO_NGAY_TRU if han > tren)


def _lap_mot_dong(ma_nl, nl, ngay_dung, ton, dang_ve, gia_nl, ncc, ngay, lo=(), tru=0):
    """tru = 0: vừa đủ tới lô sau (dùng để biết đã TỚI LÚC đặt chưa). tru > 0: đủ dùng ít nhất `tru` ngày kể từ lúc hàng về."""
    ngay_mai = ngay + timedelta(days=1)
    kha_dung = ton + dang_ve                                  # tồn + đang về
    tb = sum(v[0] for v in ngay_dung.values()) / len(ngay_dung)
    sd_ngay = math.sqrt(sum(v[1] for v in ngay_dung.values()) / len(ngay_dung))

    # --- Mỗi NCC bán nguyên liệu này: hàng về ngày nào, có kịp không, giá sau chiết khấu
    hu = lambda den: _se_hu(lo, ngay_dung, ngay_mai, den, tb)      # hàng sẽ hết hạn thì không tính là "còn"
    ung_vien = []
    for _, g in gia_nl.iterrows():
        info = ncc.get(g["ma_ncc"])
        if info is None:
            continue
        a1 = _ngay_ve(ngay, info)
        dung_truoc = _dung(ngay_dung, ngay_mai, a1 - timedelta(days=1), tb)   # dùng trước khi hàng về
        goi = _so_hay(g.get("so_luong_dat_toi_thieu"), 1.0)
        ung_vien.append({
            "ma_ncc": g["ma_ncc"], "info": info, "a1": a1,
            "dung_truoc": dung_truoc,
            "kip": kha_dung - hu(a1 - timedelta(days=1)) >= dung_truoc - SAI_SO,
            "gia_sau": float(g["don_gia_vnd"]) * (1 - info["chiet_khau"]),
            "goi": goi if goi > 0 else 1.0,
        })
    chon = _chon_phuong_an(ung_vien)
    if chon is None:
        return None

    info, a1, goi = chon["info"], chon["a1"], chon["goi"]
    a2 = _ngay_ve_lo_sau(ngay, a1, info) + timedelta(days=SO_NGAY_PHU_THEM)   # phải đủ dùng tới trước ngày này
    if chon["ma_ncc"] not in NCC_DU_PHONG:
        a2 = max(a2, a1 + timedelta(days=tru))
    n = (a2 - ngay_mai).days                                  # số ngày phải phủ: từ mai tới trước lô sau
    dung_cua_so = _dung(ngay_dung, ngay_mai, a2 - timedelta(days=1), tb)
    du_phong = HE_SO_AN_TOAN * sd_ngay * math.sqrt(n)

    # Tồn còn lại lúc lô này về (nếu không kịp thì tồn đã hết = 0)
    se_hu = hu(a2 - timedelta(days=1))
    ton_luc_ve = max(0.0, kha_dung - se_hu - chon["dung_truoc"])
    can = _dung(ngay_dung, a1, a2 - timedelta(days=1), tb) + du_phong - ton_luc_ve
    if can <= SAI_SO:
        return None                                           # tồn đủ, khỏi đặt

    so_goi = max(1, math.ceil(can / goi - SAI_SO))            # làm tròn LÊN theo gói

    # --- Cắt bớt nếu không dùng kịp trước hạn dùng (lô nhận ngày a1, dùng được tới a1 + hạn)
    han = _so_hay(nl["han_dung_ngay"], 365)
    cat = False
    if han <= SO_NGAY_XET_HAN_DUNG_TOI_DA:
        dung_toi_han = (_dung(ngay_dung, a1, a1 + timedelta(days=int(han)), tb)
                        - max(0.0, kha_dung - hu(a1 + timedelta(days=int(han))) - chon["dung_truoc"]))
        if dung_toi_han <= SAI_SO:
            return None                                       # tồn đã đủ dùng hết hạn của lô mới
        if so_goi * goi > dung_toi_han + SAI_SO:
            so_goi_cat = max(1, math.floor(dung_toi_han / goi + SAI_SO))
            if so_goi_cat < so_goi:
                so_goi, cat = so_goi_cat, True
    so_luong = so_goi * goi

    don_gia = int(round(chon["gia_sau"]))
    ghi_chu = []
    if se_hu >= 0.05:
        ghi_chu.append(f"{_so(se_hu)} {nl['don_vi_mua']} trong kho sắp hết hạn nên không tính là còn")
    if info["chiet_khau"] > 0:
        ghi_chu.append(f"đã trừ chiết khấu {_so(info['chiet_khau'] * 100)}%")
    if a1 != ngay + timedelta(days=info["thoi_gian"]):
        ghi_chu.append(f"{chon['ma_ncc']} không giao Chủ nhật nên hàng về {TEN_THU[a1.weekday()]}")
    chinh = [p for p in ung_vien if p["ma_ncc"] not in NCC_DU_PHONG]
    if chinh:
        re_nhat = min(chinh, key=lambda p: (p["gia_sau"], p["a1"]))
        if re_nhat["ma_ncc"] != chon["ma_ncc"]:
            ghi_chu.append(f"{re_nhat['ma_ncc']} rẻ hơn nhưng không kịp giao")
    if chon["ma_ncc"] in NCC_DU_PHONG:
        ghi_chu.append("dùng NCC dự phòng vì NCC chính không kịp giao")
    if cat:
        ghi_chu.append(f"cắt còn {so_goi} gói vì hạn dùng {int(han)} ngày, đặt nhiều hơn sẽ không dùng kịp")
    if not chon["kip"]:
        thieu = chon["dung_truoc"] - kha_dung
        ghi_chu.append(f"CẢNH BÁO: dự kiến thiếu {_so(thieu)} {nl['don_vi_mua']} trước khi hàng về ngày {a1}")

    dong = {
        "ma_nl": ma_nl, "ten_nl": nl["ten_nl"], "ma_ncc": chon["ma_ncc"],
        "so_luong": float(so_luong), "don_vi": nl["don_vi_mua"],
        "don_gia": don_gia, "thanh_tien": int(round(so_luong * don_gia)),
        "ngay_giao": str(a1), "ly_do": "",
    }
    meta = {"ton": ton, "dang_ve": dang_ve, "n": n, "dung_cua_so": dung_cua_so,
            "tb": tb, "kha_dung": kha_dung,
            "du_phong": du_phong, "goi": goi, "so_goi": so_goi, "han": han, "ghi_chu": ghi_chu}
    return dong, meta


def _viet_ly_do(dong, meta):
    dv = dong["don_vi"]
    if meta.get("chi_bu"):
        return (f"Tồn {_so(meta['ton'])} {dv} vẫn đủ, đặt sẵn {_so(dong['so_luong'])} {dv} (dùng khoảng "
                f"{_so(dong['so_luong'] / meta['tb'])} ngày); " + "; ".join(meta["ghi_chu"]))
    cau = f"Tồn {_so(meta['ton'])} {dv}"
    if meta["dang_ve"] > 0:
        cau += f" (đang về {_so(meta['dang_ve'])} {dv})"
    cau += (f", {meta['n']} ngày tới dùng {_so(meta['dung_cua_so'])} {dv} + dự phòng {_so(meta['du_phong'])} {dv}"
            f" → đặt {_so(dong['so_luong'])} {dv}")
    if meta["goi"] > 1:
        cau += f" ({meta['so_goi']} gói × {_so(meta['goi'])} {dv})"
    if meta["ghi_chu"]:
        cau += "; " + "; ".join(meta["ghi_chu"])
    return cau


# ------------------------------------------------------------------ Đơn tối thiểu của NCC
def _du_don_toi_thieu(cac_dong, ncc, nguon=None):
    """Mỗi NCC có mức đơn tối thiểu. Chưa đủ thì bù thêm gói vào món quán DÙNG NHANH NHẤT của NCC đó
    (phần bù hết sớm nhất), kể cả món chưa có trong đơn. Không bù món để không kịp dùng trước hạn.
    nguon: {ma_nl: (nl, dùng mỗi ngày, tồn + đang về, bảng giá của món)}"""
    nguon = nguon or {}
    theo_ncc = {}
    for dong, meta in cac_dong:
        theo_ncc.setdefault(dong["ma_ncc"], []).append((dong, meta))
    for ma_ncc, nhom in theo_ncc.items():
        toi_thieu = ncc[ma_ncc]["toi_thieu"]
        tong = sum(d["thanh_tien"] for d, _ in nhom)
        if tong >= toi_thieu:
            continue
        ung_vien = [(d, m, True) for d, m in nhom]
        dat_roi = {d["ma_nl"] for d, _ in cac_dong}
        for ma_nl, (nl, tb, kha_dung, gia_nl) in nguon.items():
            g = gia_nl[gia_nl["ma_ncc"] == ma_ncc]
            if ma_nl in dat_roi or g.empty or tb <= 0:
                continue
            g = g.iloc[0]
            gia = int(round(float(g["don_gia_vnd"]) * (1 - ncc[ma_ncc]["chiet_khau"])))
            goi = _so_hay(g.get("so_luong_dat_toi_thieu"), 1.0) or 1.0
            ung_vien.append(({"ma_nl": ma_nl, "ten_nl": nl["ten_nl"], "ma_ncc": ma_ncc, "so_luong": 0.0, "don_vi": nl["don_vi_mua"],
                              "don_gia": gia, "thanh_tien": 0, "ngay_giao": nhom[0][0]["ngay_giao"], "ly_do": ""},
                             {"ton": kha_dung, "dang_ve": 0.0, "goi": goi, "so_goi": 0, "han": _so_hay(nl["han_dung_ngay"], 365),
                              "tb": tb, "kha_dung": kha_dung, "ghi_chu": [], "chi_bu": True}, False))
        tot = None
        for dong, meta, co_san in ung_vien:
            gia_1_goi = meta["goi"] * dong["don_gia"]
            if gia_1_goi <= 0 or meta["tb"] <= 0:
                continue
            them = max(1, math.ceil((toi_thieu - tong) / gia_1_goi - SAI_SO))
            so_ngay_bu = them * meta["goi"] / meta["tb"]
            du_toi = (meta["kha_dung"] + dong["so_luong"]) / meta["tb"] + so_ngay_bu
            khoa = (du_toi > meta["han"], so_ngay_bu)          # ưu tiên món dùng kịp hạn, rồi tới món hết nhanh nhất
            if tot is None or khoa < tot[0]:
                tot = (khoa, dong, meta, them, co_san)
        if tot is None:
            continue
        _, dong, meta, them, co_san = tot
        dong["so_luong"] += them * meta["goi"]
        dong["thanh_tien"] = int(round(dong["so_luong"] * dong["don_gia"]))
        meta["so_goi"] += them
        meta["ghi_chu"].append(f"bù thêm {them} gói cho đủ đơn tối thiểu {_tien(toi_thieu)} của {ma_ncc}")
        if not co_san:
            cac_dong.append((dong, meta))


def sap_hu(du_bao: pd.DataFrame, ton_kho: pd.DataFrame) -> dict:
    """{ma_nl: lượng sẽ hết hạn trong vài ngày tới trước khi kịp dùng}. Trang kho gọi hàm này."""
    nhu_cau = _nhu_cau_theo_nl(du_bao, luu_tru.doc_bang("DinhLuong"), luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"))
    return {m: _se_hu(lo, nhu_cau[m], min(nhu_cau[m]), max(nhu_cau[m]), 0.0) for m, lo in _doc_lo(ton_kho).items() if m in nhu_cau}


def du_dung_may_ngay(du_bao: pd.DataFrame, ton_kho: pd.DataFrame) -> dict:
    """{ma_nl: số ngày đủ dùng}, tính bằng CHÍNH dự báo mà agent dùng để đặt hàng. Trang kho gọi hàm này."""
    nhu_cau = _nhu_cau_theo_nl(du_bao, luu_tru.doc_bang("DinhLuong"), luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"))
    lo = _doc_lo(ton_kho)
    ket_qua = {}
    for ma_nl, (con, _) in _doc_ton(ton_kho).items():
        ngay_dung = nhu_cau.get(ma_nl, {})
        moi_ngay = [v[0] for _, v in sorted(ngay_dung.items())]
        if sum(moi_ngay) <= 0:
            continue
        so, mai = 0.0, min(ngay_dung)
        for n in sorted(ngay_dung):
            dung = ngay_dung[n][0]
            that = con - _se_hu(lo.get(ma_nl, ()), ngay_dung, mai, n, 0.0)      # bỏ phần đã hết hạn tới hôm đó
            if that < dung - SAI_SO:
                so += max(0.0, that) / dung
                con = None
                break
            con -= dung
            so += 1
        if con is not None:
            hu = _se_hu(lo.get(ma_nl, ()), ngay_dung, mai, max(ngay_dung), 0.0)
            so += max(0.0, con - hu) / (sum(moi_ngay) / len(moi_ngay))
        ket_qua[ma_nl] = so
    return ket_qua


def o_ngay(du_bao: pd.DataFrame, ton_kho: pd.DataFrame, don: list, ngay: date, so_ngay: int = 5) -> dict:
    """Duyệt đơn này thì từng món đủ dùng tới hôm nào? {ma_nl: [(ngày, "du" | "sau" | "thieu"), ...]} kể từ ngày mai.

    du    = kho + hàng trong đơn đủ dùng ngày đó
    sau   = chưa đủ, nhưng đơn các tối sau vẫn kịp về trước ngày đó
    thieu = chưa đủ và không đơn nào sau tối nay về kịp
    """
    ncc = _doc_ncc()
    nhu_cau = _nhu_cau_theo_nl(du_bao, luu_tru.doc_bang("DinhLuong"), luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"))
    ton, lo = _doc_ton(ton_kho), _doc_lo(ton_kho)
    gia = luu_tru.doc_bang("BangGia")
    mai = ngay + timedelta(days=1)
    ket_qua = {}
    for ma_nl, ngay_dung in nhu_cau.items():
        con, dang_ve = ton.get(ma_nl, (0.0, 0.0))
        con += dang_ve                                    # NCC đang dùng đều giao sáng hôm sau
        ve = {}
        for d in don:
            if d["ma_nl"] == ma_nl:
                n = pd.Timestamp(d["ngay_giao"]).date()
                ve[n] = ve.get(n, 0.0) + float(d["so_luong"])
        ban = [m for m in gia.loc[gia["ma_nl"] == ma_nl, "ma_ncc"] if m in ncc]
        kip = min((_ngay_ve(mai, ncc[m]) for m in ban), default=mai + timedelta(days=1))   # đặt tối mai thì về ngày này
        tb = sum(v[0] for v in ngay_dung.values()) / len(ngay_dung)
        o, het = [], False
        for k in range(so_ngay):
            n = mai + timedelta(days=k)
            con += ve.get(n, 0.0)
            can = ngay_dung[n][0] if n in ngay_dung else tb
            het = het or con - _se_hu(lo.get(ma_nl, ()), ngay_dung, mai, n, tb) < can - SAI_SO
            con -= can
            o.append((n, "du" if not het else "sau" if n >= kip else "thieu"))
        ket_qua[ma_nl] = o
    return ket_qua


# ------------------------------------------------------------------ Hàm chính
def lap_don(du_bao: pd.DataFrame, ton_kho: pd.DataFrame, ngay: date) -> list:
    nguyen_lieu = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    dinh_luong = luu_tru.doc_bang("DinhLuong")
    bang_gia = luu_tru.doc_bang("BangGia")
    ncc = _doc_ncc()
    nhu_cau = _nhu_cau_theo_nl(du_bao, dinh_luong, nguyen_lieu)
    ton, lo = _doc_ton(ton_kho), _doc_lo(ton_kho)

    # Vòng 1: món nào ĐÃ TỚI LÚC phải đặt, và của nhà cung cấp nào
    can_gap, nguon, vao = {}, {}, {}
    for ma_nl, ngay_dung in nhu_cau.items():
        ton_nl, dang_ve = ton.get(ma_nl, (0.0, 0.0))
        gia_nl = bang_gia[bang_gia["ma_nl"] == ma_nl]
        nl = nguyen_lieu.loc[ma_nl]
        nguon[ma_nl] = (nl, sum(v[0] for v in ngay_dung.values()) / len(ngay_dung), ton_nl + dang_ve, gia_nl)
        vao[ma_nl] = (ma_nl, nl, ngay_dung, ton_nl, dang_ve, gia_nl, ncc, ngay, lo.get(ma_nl, ()))
        can_gap[ma_nl] = _lap_mot_dong(*vao[ma_nl])
    phai_goi = {kq[0]["ma_ncc"] for kq in can_gap.values() if kq}

    # Vòng 2: đã gọi nhà cung cấp nào thì đặt đủ dùng theo nhóm hàng, châm luôn các món khác của họ
    cac_dong = []
    for ma_nl, gap in can_gap.items():
        tru = _so_ngay_tru(_so_hay(nguyen_lieu.at[ma_nl, "han_dung_ngay"], 365))
        ket_qua = _lap_mot_dong(*vao[ma_nl], tru=tru) if tru else gap
        if not ket_qua or ket_qua[0]["ma_ncc"] not in phai_goi:
            continue
        if not gap:
            ket_qua[1]["ghi_chu"].insert(0, "chưa gấp, gom chung chuyến giao này")
        cac_dong.append(ket_qua)

    _du_don_toi_thieu(cac_dong, ncc, nguon)
    don = []
    for dong, meta in cac_dong:
        dong["ly_do"] = _viet_ly_do(dong, meta)
        don.append(dong)
    return sorted(don, key=lambda d: (d["ma_ncc"], d["ma_nl"]))
    
