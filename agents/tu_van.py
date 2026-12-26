"""TƯ VẤN – biến con số dự báo thành việc cần làm và tiền lời. Thuần Python, không gọi AI.

    tu_van(hom_nay) -> dict      dùng cho web, khung chat và báo cáo tuần PDF
Cách tính:
    doanh thu    = số bánh dự báo × giá bán
    lãi gộp      = doanh thu − nguyên liệu theo công thức (giá của nhà cung cấp chính)
    lợi nhuận    = lãi gộp − chi phí cố định (thuê, lương, điện; đổi từ tháng ra tuần)
    thấp, cao    = doanh thu × mức lệch từng gặp (mo_phong/kiem_lai.json), không phải con số tự đặt
Mỗi lời khuyên có: viec (làm gì), vi_sao (căn cứ bằng số), loai (để chọn icon).
Chỉ khuyên khi số liệu tuần đó khác thường. Chuyện tuần nào cũng đúng thì không nhắc lại mỗi tuần.
"""
import json
from datetime import date, timedelta

import pandas as pd

import cau_hinh
import luu_tru
import so_sach
from agents import du_bao, mua_hang

THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
DOI_THANG_RA_TUAN = 12 * 7 / 365
NGUONG_DOI_ME = 0.08         # tuần tới lệch tuần này dưới 8% thì coi như giữ nguyên
SO_TUAN_MOC = 4              # so từng thứ với chính thứ đó trong 4 tuần gần nhất
NGUONG_KHAC = 0.15           # lệch từ 15% so với mốc đó mới là ngày khác thường
NGUONG_MON = 0.2             # một món đổi từ 20%, và lệch với cả quán cũng từ 20 điểm, mới nói riêng
SO_CAI_DANG_NOI = 3          # đổi dưới 3 cái mỗi ngày thì thôi
NGUONG_TANG_GIA, TIEN_DANG_NOI = 1.05, 50_000      # phiếu đắt hơn bảng giá từ 5% và tuần tới tốn thêm từ 50.000đ
NGUONG_LAI_MONG = 0.15       # món giữ lại ít hơn trung bình 15 điểm phần trăm thì nên xem giá
BUOC_GIA = 1000              # giá đề xuất làm tròn nghìn


def so(x) -> str:
    return f"{x:,.0f}".replace(",", ".")


def tien(x) -> str:
    return f"{x / 1e6:.1f}".replace(".", ",").removesuffix(",0") + " triệu" if abs(x) >= 1e6 else so(x) + "đ"


def _ngay(d) -> str:
    return f"{THU[d.weekday()]} {d:%d/%m}"


def gia_von() -> pd.Series:
    """Tiền nguyên liệu của MỘT cái bánh theo công thức. {ma_mon: đồng}"""
    dl, nl, bg = luu_tru.doc_bang("DinhLuong"), luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"), luu_tru.doc_bang("BangGia")
    gia = bg[~bg["ma_ncc"].isin(mua_hang.NCC_DU_PHONG)].groupby("ma_nl")["don_gia_vnd"].min()
    return (dl["luong_tren_1_mon"] / dl["ma_nl"].map(nl["quy_doi_1_don_vi_mua"]) * dl["ma_nl"].map(gia)).groupby(dl["ma_mon"]).sum()


def ton_them(ma_nl: str, chenh: float) -> list:
    """Giá một đơn vị mua tăng `chenh` đồng thì MỘT cái bánh tốn thêm bao nhiêu. [(tên bánh, đồng)], bánh chịu nhiều nhất đứng đầu."""
    dl, nl, mon = luu_tru.doc_bang("DinhLuong"), luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"), luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")["ten_mon"]
    dl = dl[dl["ma_nl"] == ma_nl]
    ra = [(mon[r.ma_mon], float(r.luong_tren_1_mon) / float(nl.at[ma_nl, "quy_doi_1_don_vi_mua"]) * chenh) for r in dl.itertuples()]
    return sorted(ra, key=lambda x: -x[1])


def _khoang() -> dict:
    try:
        return json.loads((cau_hinh.THU_MUC_GOC / "mo_phong" / "kiem_lai.json").read_text(encoding="utf-8"))["khoang_tuan"]
    except (OSError, KeyError, ValueError):
        return {"thap": 0.75, "cao": 1.4, "trung_lap": None, "lech_tb": None}


def goi_y_gia(gia: float, von: float, muc_tieu: float) -> dict:
    """Giá mới để món này giữ lại được `muc_tieu` phần giá bán, và mất tối đa bao nhiêu khách thì vẫn không thiệt."""
    moi = -(-von / (1 - muc_tieu) // BUOC_GIA) * BUOC_GIA
    moi = min(moi, -(-gia * 1.25 // BUOC_GIA) * BUOC_GIA)                # không khuyên tăng quá 25% một lần
    return {"gia_moi": int(moi), "duoc_mat_khach": 1 - (gia - von) / (moi - von)}


def tu_van(hom_nay: date, bang_du_bao: pd.DataFrame = None) -> dict:
    mai = hom_nay + timedelta(days=1)
    db = du_bao.cong_chinh_tay(du_bao.du_bao(mai)) if bang_du_bao is None else bang_du_bao
    db = db.assign(ngay=pd.to_datetime(db["ngay"]).dt.date)
    db = db[db["ngay"] < mai + timedelta(days=7)]
    mon = luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")
    ban = luu_tru.doc_bang("BanHang")
    ban["ngay"] = pd.to_datetime(ban["ngay"]).dt.date
    ban["so_luong"] = pd.to_numeric(ban["so_luong"], errors="coerce").fillna(0)
    qua = ban[(ban["ngay"] <= hom_nay) & (ban["ngay"] > hom_nay - timedelta(days=7))]
    mo = max(1, int((qua.groupby("ngay")["so_luong"].sum() > 0).sum()))      # tuần có ngày nghỉ thì quy về đủ 7 ngày, không thì tưởng là bán tăng
    thang = ban[(ban["ngay"] <= hom_nay) & (ban["ngay"] > hom_nay - timedelta(days=30))]

    m = pd.DataFrame({"ten": mon["ten_mon"], "gia": mon["gia_ban_vnd"].astype(float), "von": gia_von(), "sl": db.groupby("ma_mon")["du_bao"].sum(),
                      "sl_truoc": qua.groupby("ma_mon")["so_luong"].sum() * 7 / mo, "sl_30": thang.groupby("ma_mon")["so_luong"].sum()}).fillna(0)
    m["doanh_thu"], m["nguyen_lieu"] = m["sl"] * m["gia"], m["sl"] * m["von"]
    m["lai_gop"] = m["doanh_thu"] - m["nguyen_lieu"]
    m["giu_lai"] = 1 - m["von"] / m["gia"]
    m = m.sort_values("lai_gop", ascending=False)
    dt, nlieu, lai = m["doanh_thu"].sum(), m["nguyen_lieu"].sum(), m["lai_gop"].sum()
    tong, tong_truoc = m["sl"].sum(), m["sl_truoc"].sum()
    theo_ngay = db.groupby("ngay")["du_bao"].sum()

    cd = so_sach.cai_dat()
    co_dinh = (cd["thue"] + cd["luong"] + cd["dien_khac"]) * DOI_THANG_RA_TUAN
    k = _khoang()
    ty_lai = lai / dt if dt else 0
    ket = {
        "tu": mai, "den": mai + timedelta(days=6), "theo_ngay": theo_ngay, "mon": m, "tong": tong, "tong_truoc": tong_truoc,
        "doi": tong / tong_truoc - 1 if tong_truoc else 0.0,
        "doanh_thu": dt, "nguyen_lieu": nlieu, "lai_gop": lai, "co_dinh": co_dinh, "loi_nhuan": lai - co_dinh,
        "doanh_thu_thap": dt * k["thap"], "doanh_thu_cao": dt * k["cao"],
        "loi_thap": dt * k["thap"] * ty_lai - co_dinh, "loi_cao": dt * k["cao"] * ty_lai - co_dinh,
        "hoa_von": co_dinh / (lai / tong) / 7 if tong and lai > 0 else None,         # số bánh mỗi ngày để không lỗ
        "khoang": k, "chi_phi_da_nhap": cd["da_sua"], "me": db.pivot_table(index="ma_mon", columns="ngay", values="du_bao", aggfunc="sum").reindex(m.index),
    }
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    can = {ma: sum(v[0] for v in ngay.values()) for ma, ngay in mua_hang._nhu_cau_theo_nl(db, luu_tru.doc_bang("DinhLuong"), nl).items()}
    ket |= {"nghi": 7 - mo, "thuong": _thuong(ban, hom_nay), "gia_tang": gia_vua_tang(hom_nay, can)}
    ket["khuyen"] = _loi_khuyen(ket)
    return ket


def _thuong(ban: pd.DataFrame, hom_nay: date) -> dict:
    """{thứ: số bánh trung bình của thứ đó trong 4 tuần gần nhất}, bỏ ngày quán nghỉ. Mốc để biết ngày nào khác thường."""
    x = ban[(ban["ngay"] <= hom_nay) & (ban["ngay"] > hom_nay - timedelta(days=SO_TUAN_MOC * 7))].groupby("ngay")["so_luong"].sum()
    x = x[x > 0]
    return x.groupby([d.weekday() for d in x.index]).mean().to_dict()


def gia_vua_tang(hom_nay: date, can: dict) -> list:
    """Nguyên liệu mà phiếu nhận trong 7 ngày qua tính đắt hơn bảng giá. can: {ma_nl: lượng dùng tuần tới}. Đắt thêm nhiều tiền nhất đứng đầu."""
    nhap = luu_tru.doc_bang("NhapKho")
    if nhap.empty or "cong_phieu" not in nhap:
        return []
    n = nhap.assign(ngay=pd.to_datetime(nhap["ngay_kho"], errors="coerce").dt.date, sl=pd.to_numeric(nhap["cong_phieu"], errors="coerce"),
                    tien=pd.to_numeric(nhap["thanh_tien"], errors="coerce")).dropna(subset=["ngay"])
    n = n[(n["ngay"] <= hom_nay) & (n["ngay"] > hom_nay - timedelta(days=7)) & (n["sl"] > 0) & (n["tien"] > 0)]
    bg = luu_tru.doc_bang("BangGia").set_index(["ma_ncc", "ma_nl"])["don_gia_vnd"].astype(float).to_dict()
    nl, ten_ncc = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"), luu_tru.doc_bang("NhaCungCap").set_index("ma_ncc")["ten_ncc"]
    ra = []
    for (ncc, ma), g in n.groupby(["ma_ncc", "ma_nl"]):
        r = g.iloc[-1]
        cu, moi = bg.get((ncc, ma)), float(r["tien"]) / float(r["sl"])
        if cu and moi >= cu * NGUONG_TANG_GIA and (moi - cu) * can.get(ma, 0) >= TIEN_DANG_NOI:
            ra.append({"ma_nl": ma, "ten": nl.at[ma, "ten_nl"].split(" (")[0], "dv": nl.at[ma, "don_vi_mua"], "ncc": ten_ncc[ncc].split(" (")[0], "ngay": r["ngay"], "cu": cu, "moi": moi,
                       "them_tuan": (moi - cu) * can[ma], "banh": ton_them(ma, moi - cu)[:1]})
    return sorted(ra, key=lambda x: -x["them_tuan"])


def _loi_khuyen(t: dict) -> list:
    """Chỉ nói điều số liệu tuần này ủng hộ. Chuyện tuần nào cũng vậy (cuối tuần đông, món bán chạy nhất) thì chủ quán biết rồi, không nhắc."""
    ra, m, tn, moc = [], t["mon"], t["theo_ngay"], t["thuong"]
    # 1. Mẻ bánh: luôn có, vì đây là câu trả lời cho "tuần tới làm nhiều hay ít"
    neu = None
    if t["tong_truoc"] and abs(t["doi"]) >= NGUONG_DOI_ME:
        tang = t["doi"] > 0
        lech = (m["sl"] - m["sl_truoc"]).sort_values(ascending=not tang)
        neu = lech.index[0]
        ten, them = m.at[neu, "ten"], lech.iloc[0]
        ra.append({"loai": "me", "viec": f"{'Tăng' if tang else 'Giảm'} mẻ khoảng {abs(t['doi']) * 100:.0f}%, nhiều nhất là {ten.lower()}",
                   "vi_sao": f"Tuần tới dự kiến bán {so(t['tong'])} cái, {_ky_truoc(t)} bán {so(t['tong_truoc'])}. Riêng {ten.lower()} {'thêm' if tang else 'bớt'} khoảng {so(abs(them) / 7)} cái mỗi ngày."})
    else:
        ra.append({"loai": "me", "viec": "Giữ mẻ như tuần này", "vi_sao": f"Tuần tới dự kiến bán {so(t['tong'])} cái, {_ky_truoc(t)} bán {so(t['tong_truoc'])}, gần như nhau."})
    # 2. Người đứng bán: chỉ khi ngày đó khác hẳn chính thứ đó mấy tuần qua
    khac = {d: tn[d] / moc[d.weekday()] - 1 for d in tn.index if moc.get(d.weekday()) and tn[d] > 0}
    can_cu = lambda ds: "; ".join(f"{_ngay(d)} dự kiến {so(tn[d])} cái, {THU[d.weekday()]} các tuần trước bán {so(moc[d.weekday()])}" for d in ds) + "."
    dong = sorted(sorted((d for d, x in khac.items() if x >= NGUONG_KHAC and tn[d] >= tn.mean()), key=lambda d: -khac[d])[:2])
    vang = sorted(sorted((d for d, x in khac.items() if x <= -NGUONG_KHAC), key=lambda d: khac[d])[:2])
    if dong:
        ra.append({"loai": "nguoi", "viec": f"Xếp thêm người cho {' và '.join(map(_ngay, dong))}", "vi_sao": can_cu(dong)})
    elif vang:
        ra.append({"loai": "nguoi", "viec": f"Có thể bớt người {' và '.join(map(_ngay, vang))}", "vi_sao": can_cu(vang)})
    # 3. Món đi ngược hoặc đổi mạnh hơn cả quán, để không làm đều tay
    doi_mon = ((m["sl"] - m["sl_truoc"]) / m["sl_truoc"].where(m["sl_truoc"] > 0)).dropna()
    rieng = [x for x in doi_mon.index if x != neu and abs(doi_mon[x]) >= NGUONG_MON and abs(doi_mon[x] - t["doi"]) >= NGUONG_MON and abs(m.at[x, "sl"] - m.at[x, "sl_truoc"]) / 7 >= SO_CAI_DANG_NOI]
    if rieng:
        x = max(rieng, key=lambda x: abs(m.at[x, "sl"] - m.at[x, "sl_truoc"]) * m.at[x, "gia"])
        tang = doi_mon[x] > 0
        ra.append({"loai": "mon", "viec": f"{'Làm thêm' if tang else 'Bớt'} {m.at[x, 'ten'].lower()}, khoảng {so(abs(m.at[x, 'sl'] - m.at[x, 'sl_truoc']) / 7)} cái mỗi ngày",
                   "vi_sao": f"Món này dự kiến {'tăng' if tang else 'giảm'} {abs(doi_mon[x]) * 100:.0f}% ({so(m.at[x, 'sl_truoc'])} thành {so(m.at[x, 'sl'])} cái), còn cả quán {'tăng' if t['doi'] >= 0 else 'giảm'} {abs(t['doi']) * 100:.0f}%."})
    # 4. Giá: nguyên liệu vừa tăng thì nói ngay. Món lời mỏng thì mỗi tháng nhắc một lần, vì giá bán không đổi thì tuần nào cũng ra câu đó
    tb_giu = t["lai_gop"] / t["doanh_thu"] if t["doanh_thu"] else 0
    x = m.loc[m["giu_lai"].idxmin()]
    if t["gia_tang"]:
        g = t["gia_tang"][0]
        ra.append({"loai": "gia", "viec": f"Hỏi lại giá {g['ten'].lower()} với {g['ncc']}",
                   "vi_sao": f"Phiếu {g['ngay']:%d/%m} tính {so(g['moi'])}đ mỗi {g['dv']}, bảng giá là {so(g['cu'])}đ, tăng {(g['moi'] / g['cu'] - 1) * 100:.0f}%. Tuần tới tốn thêm khoảng {tien(round(g['them_tuan'], -3))}"
                             + (f", mỗi cái {g['banh'][0][0].lower()} thêm {so(g['banh'][0][1])}đ." if g["banh"] and g["banh"][0][1] >= 1 else ".")})
    elif t["tu"].day <= 7 and x["giu_lai"] < tb_giu - NGUONG_LAI_MONG and x["sl_30"] > 0:
        g = goi_y_gia(x["gia"], x["von"], muc_tieu=min(0.6, tb_giu))
        ra.append({"loai": "gia", "viec": f"Đầu tháng xem lại giá: thử bán {x['ten'].lower()} {so(g['gia_moi'])}đ thay vì {so(x['gia'])}đ",
                   "vi_sao": f"30 ngày qua bán {so(x['sl_30'])} cái, mỗi cái chỉ giữ lại {x['giu_lai'] * 100:.0f}% giá bán, cả quán trung bình {tb_giu * 100:.0f}%. "
                             f"Tăng giá rồi mất tới {g['duoc_mat_khach'] * 100:.0f}% khách của món này thì tiền lời vẫn không giảm."})
    # 5. Lời hay lỗ
    if t["hoa_von"]:
        if t["loi_nhuan"] < 0:
            ra.append({"loai": "tien", "viec": f"Cần bán thêm khoảng {so(max(t['hoa_von'] - t['tong'] / 7, 0))} cái mỗi ngày để khỏi lỗ",
                       "vi_sao": f"Mỗi ngày phải bán {so(t['hoa_von'])} cái mới đủ trả chi phí cố định, tuần tới dự kiến {so(t['tong'] / 7)} cái."})
        elif t["loi_thap"] < 0:
            ra.append({"loai": "tien", "viec": f"Để dành ít nhất {tien(-t['loi_thap'])} phòng tuần xấu",
                       "vi_sao": f"Nếu bán ở mức thấp thì tuần tới lỗ chừng đó. Mức hòa vốn là {so(t['hoa_von'])} cái mỗi ngày."})
    return ra


def _ky_truoc(t) -> str:
    return "7 ngày qua" + (f" (nghỉ {t['nghi']} ngày, đã tính bù)" if t["nghi"] else "")


def tin_nhan(t: dict) -> list:
    """Bản gọn cho khung chat: [câu đầu, các dòng sau]."""
    dau = f"💡 Tuần {t['tu']:%d/%m} tới {t['den']:%d/%m} nên làm gì"
    dong = [x for i, k in enumerate(t["khuyen"], 1) for x in ("", f"{i}. {k['viec']}", k["vi_sao"])]
    loi = t["loi_nhuan"]
    dong += ["", f"💵 Dự kiến {'lời' if loi >= 0 else 'lỗ'} {tien(abs(loi))}, sau khi trừ nguyên liệu và chi phí cố định{'' if t['chi_phi_da_nhap'] else ' (giả định)'}.",
             f"Doanh thu có thể từ {tien(t['doanh_thu_thap'])} tới {tien(t['doanh_thu_cao'])}."]
    return [dau, *dong]
