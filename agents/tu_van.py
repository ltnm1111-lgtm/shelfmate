"""TƯ VẤN – biến con số dự báo thành việc cần làm và tiền lời. Thuần Python, không gọi AI.

    tu_van(hom_nay) -> dict      dùng cho web, khung chat và báo cáo tuần PDF
Cách tính:
    doanh thu    = số bánh dự báo × giá bán
    lãi gộp      = doanh thu − nguyên liệu theo công thức (giá của nhà cung cấp chính)
    lợi nhuận    = lãi gộp − chi phí cố định (thuê, lương, điện; đổi từ tháng ra tuần)
    thấp, cao    = doanh thu × mức lệch từng gặp (mo_phong/kiem_lai.json), không phải con số tự đặt
Mỗi lời khuyên có: viec (làm gì), vi_sao (căn cứ bằng số), loai (để chọn icon).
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
NGUONG_DONG = 1.15           # ngày đông = hơn 1,15 lần trung bình
NGUONG_VANG = 0.8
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
    db = du_bao.du_bao(mai) if bang_du_bao is None else bang_du_bao
    db = db.assign(ngay=pd.to_datetime(db["ngay"]).dt.date)
    db = db[db["ngay"] < mai + timedelta(days=7)]
    mon = luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")
    ban = luu_tru.doc_bang("BanHang")
    ban["ngay"] = pd.to_datetime(ban["ngay"]).dt.date
    qua = ban[(ban["ngay"] <= hom_nay) & (ban["ngay"] > hom_nay - timedelta(days=7))]

    m = pd.DataFrame({"ten": mon["ten_mon"], "gia": mon["gia_ban_vnd"].astype(float), "von": gia_von(), "sl": db.groupby("ma_mon")["du_bao"].sum(),
                      "sl_truoc": qua.groupby("ma_mon")["so_luong"].sum()}).fillna(0)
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
    ket["khuyen"] = _loi_khuyen(ket)
    return ket


def _loi_khuyen(t: dict) -> list:
    ra, m, tn = [], t["mon"], t["theo_ngay"]
    tb = tn.mean()
    # 1. Mẻ bánh
    if t["tong_truoc"] and abs(t["doi"]) >= NGUONG_DOI_ME:
        tang = t["doi"] > 0
        lech = (m["sl"] - m["sl_truoc"]).sort_values(ascending=not tang)
        ten, them = m.at[lech.index[0], "ten"], lech.iloc[0]
        ra.append({"loai": "me", "viec": f"{'Tăng' if tang else 'Giảm'} mẻ khoảng {abs(t['doi']) * 100:.0f}%, nhiều nhất là {ten.lower()}",
                   "vi_sao": f"Tuần tới dự kiến bán {so(t['tong'])} cái, 7 ngày qua bán {so(t['tong_truoc'])}. Riêng {ten.lower()} {'thêm' if tang else 'bớt'} khoảng {so(abs(them) / 7)} cái mỗi ngày."})
    else:
        ra.append({"loai": "me", "viec": "Giữ mẻ như tuần này", "vi_sao": f"Tuần tới dự kiến bán {so(t['tong'])} cái, gần bằng 7 ngày qua ({so(t['tong_truoc'])})."})
    # 2. Người đứng bán
    dong, vang = tn[tn >= NGUONG_DONG * tb], tn[tn <= NGUONG_VANG * tb]
    if len(dong):
        ngay = " và ".join(_ngay(d) for d in sorted(dong.sort_values(ascending=False).index[:2]))
        cau = f"{'Các ngày này' if len(dong) > 1 else 'Ngày này'} dự kiến {' và '.join(so(dong[d]) for d in sorted(dong.sort_values(ascending=False).index[:2]))} cái, trung bình tuần là {so(tb)}."
        if len(vang):
            v = vang.idxmin()
            cau += f" Cho nghỉ luân phiên vào {_ngay(v)}, ngày vắng nhất ({so(vang.min())} cái)."
        ra.append({"loai": "nguoi", "viec": f"Xếp thêm người cho {ngay}", "vi_sao": cau})
    # 3. Món nuôi quán
    a = m.iloc[0]
    ra.append({"loai": "mon", "viec": f"Đừng để hết {a['ten'].lower()}",
               "vi_sao": f"Một món này mang về {a['lai_gop'] / t['lai_gop'] * 100:.0f}% lãi gộp của tuần, khoảng {tien(a['lai_gop'])}."})
    # 4. Món lời mỏng
    tb_giu = t["lai_gop"] / t["doanh_thu"]
    x = m.loc[m["giu_lai"].idxmin()]
    if x["giu_lai"] < tb_giu - NGUONG_LAI_MONG:
        g = goi_y_gia(x["gia"], x["von"], muc_tieu=min(0.6, tb_giu))
        ra.append({"loai": "gia", "viec": f"Thử bán {x['ten'].lower()} giá {so(g['gia_moi'])}đ thay vì {so(x['gia'])}đ",
                   "vi_sao": f"Món này chỉ giữ lại {x['giu_lai'] * 100:.0f}% giá bán, cả quán trung bình {tb_giu * 100:.0f}%. Tăng giá rồi mất tới {g['duoc_mat_khach'] * 100:.0f}% khách "
                             f"của món này thì tiền lời vẫn không giảm."})
    # 5. Lời hay lỗ
    if t["hoa_von"]:
        if t["loi_nhuan"] < 0:
            ra.append({"loai": "tien", "viec": f"Cần bán thêm khoảng {so(max(t['hoa_von'] - t['tong'] / 7, 0))} cái mỗi ngày để khỏi lỗ",
                       "vi_sao": f"Mỗi ngày phải bán {so(t['hoa_von'])} cái mới đủ trả chi phí cố định, tuần tới dự kiến {so(t['tong'] / 7)} cái."})
        elif t["loi_thap"] < 0:
            ra.append({"loai": "tien", "viec": f"Để dành ít nhất {tien(-t['loi_thap'])} phòng tuần xấu",
                       "vi_sao": f"Nếu bán ở mức thấp thì tuần tới lỗ chừng đó. Mức hòa vốn là {so(t['hoa_von'])} cái mỗi ngày."})
    return ra


def tin_nhan(t: dict) -> list:
    """Bản gọn cho khung chat: [câu đầu, các dòng sau]."""
    dau = f"💡 Tuần {t['tu']:%d/%m} tới {t['den']:%d/%m} nên làm gì"
    dong = [f"{i}. {k['viec']}" for i, k in enumerate(t["khuyen"], 1)]
    loi = t["loi_nhuan"]
    dong += ["", f"💵 Dự kiến {'lời' if loi >= 0 else 'lỗ'} {tien(abs(loi))}, sau khi trừ nguyên liệu và chi phí cố định{'' if t['chi_phi_da_nhap'] else ' (giả định)'}.",
             f"Doanh thu có thể từ {tien(t['doanh_thu_thap'])} tới {tien(t['doanh_thu_cao'])}."]
    return [dau, *dong]
