"""TIỆM BÁNH 3D ở trang mở đầu: đổi việc của một đêm thành dữ liệu cho tiem_3d/tiem.js vẽ.

dem_nay = việc đang dở của tiệm, cảnh dừng đúng ở bước đang chờ. dem_that = đêm gần nhất đã đi hết vòng.
Không bịa số: dự báo, đơn, nhà cung cấp, số bán thật lấy từ nhật ký 89 đêm; kệ kho lấy từ so_lieu_13_tuan.csv.
Chạy được khi không có mạng (three.js nằm sẵn trong thư mục tiem_3d). Máy không vẽ được 3D thì ve_tiem trả False để trang dùng năm thẻ chữ.
"""
import mimetypes
import re
from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

import chung
import luu_tru
from chung import THU_NGAN, ngay_ngan, so_gon, so_vn, tien

mimetypes.add_type("text/javascript", ".js")          # vài máy Windows khai .js là text/plain, trình duyệt sẽ không chịu chạy
_KHUNG = st.components.v1.declare_component("tiem_banh_3d", path=str(Path(__file__).with_name("tiem_3d")))
DON_SAI = {"mon": "Bột mì 900 kg", "noi": "900 kg bột nha!", "ly_do": "900 kg phải cả tháng mới dùng hết, trong khi quán nhập mỗi tuần. Tiền cũng vượt ngân sách tuần."}


@st.cache_data(show_spinner=False)
def _ton_kho() -> dict:
    """{ngày: {ma_nl: tồn đầu ngày, tức là sau khi nhận hàng sáng}} và mức cao nhất từng có của mỗi món."""
    s = pd.read_csv(chung.TEP_SO_LIEU)
    s = s[s["chinh_sach"] == chung.KEY_SHELF]
    s = s.assign(dau=s["ton_hien_tai"] + s["da_dung"] + s["huy"])
    return {"ngay": {n: g.set_index("ma_nl")["dau"].to_dict() for n, g in s.groupby("ngay")}, "max": s.groupby("ma_nl")["dau"].max().to_dict()}


def _don_cua(cua) -> dict:
    mon = [d for h in cua for d in h["dong"]]
    return {"don": [d for d in mon if d["so_luong"]], "tin": {h["ma_ncc"]: "" for h in cua}, "nhan": [], "thieu": [], "ban_that": 0}


def dem_nay(hom_nay) -> dict:
    """Việc của ca đang làm. Ca đêm: đơn tối nay (đã chạy 21h). Ca ngày (ca="ngay"): hàng về, đọc phiếu, chốt phần giao sai. Không có gì thì {}."""
    import so_sach
    from mo_phong import ton_kho
    from trang_chu_quan import _da_chay_toi_nay
    cac, mai = so_sach.hanh_trinh(hom_nay), hom_nay + timedelta(days=1)
    if _da_chay_toi_nay(hom_nay):
        cua = [h for h in cac if h["ngay_lap"] == hom_nay]
        chan = sum(d.get("muc") == "chan" for h in cua for d in h["dong"])
        dung = "mua" if not cua else "soat" if chan and any(h["cho_duyet"] for h in cua) else "chu" if any(h["cho_duyet"] for h in cua) else "lien"
        ton = {x.ma_nl: (float(x.ton_hien_tai),) * 2 for x in ton_kho.doc_ton_kho(hom_nay).itertuples()}
        return {**_don_cua(cua), "ngay": str(hom_nay), "du_bao": round(float(chung.du_bao_7_ngay(mai, 1)["du_bao"].sum())), "kho": ton, "dung": dung, "bi_chan": chan,
                "chua_gui": any(h["buoc"][1][0] == "loi" for h in cua)}
    cua = [h for h in cac if h["ngay_giao"] == hom_nay and h["da_ve"]]
    if not cua and not ton_kho.dang_ban_ngay(hom_nay):
        return {}
    k = ton_kho.tao_lai(hom_nay)
    k = k[k["ngay"] == hom_nay].set_index("ma_nl")
    cho, sai = [h for h in cua if not h["co_hd"]], [h for h in cua if h["co_hd"] and h["lech"]]
    chua, xong = [h for h in sai if not h["da_bao"]], [h for h in cua if h["da_bao"]]
    mon = [d for h in cua for d in h["dong"]]
    return {**_don_cua(cua), "ngay": str(hom_nay - timedelta(days=1)), "ca": "ngay", "dung": "kho" if cho else "chot" if chua else "xong",
            "du_bao": round(float(chung.du_bao_7_ngay(hom_nay, 1)["du_bao"].sum())),
            "cho_phieu": [h["ma_ncc"] for h in cho], "chua_chot": [h["ma_ncc"] for h in chua], "da_chot": [{"ma": h["ma_ncc"], "cach": h["chot"]} for h in xong],
            "nhan": [] if cho else [{"ten": d["ten_nl"], "sl": d["nhan"]} for d in mon if d["nhan"]], "lech": _lech(mon) + [f"{d['ten_nl'].split(' (')[0]} thiếu {chung.luong(d['so_luong'], d['don_vi'], d['ten_nl'])}" for h in cua if h["co_hd"] for d in h["dong"] if not d["co_hd"]],
            "kho": {m: (float(x["ton_dau"]), float(x["ton_dau"]) + (0 if cho else float(x["nhap"]))) for m, x in k.iterrows()}}


def _lech(mon) -> list:
    return [f"{d['ten_nl'].split(' (')[0]} {'thiếu' if d['lech'] < 0 else 'dư'} {chung.luong(abs(d['lech']), d['don_vi'], d['ten_nl'])}" for d in mon if d["lech"]]


@st.cache_data(show_spinner=False, max_entries=4)
def _ban_theo_ngay(b: pd.DataFrame) -> pd.Series:
    return pd.to_numeric(b["so_luong"], errors="coerce").groupby(pd.to_datetime(b["ngay"]).dt.normalize()).sum()


def _lich_su(mai) -> list:
    """Số bán 7 ngày ngay trước ngày mai: thứ Dự báo đang nhìn. Chỉ lấy tới tối nay, không hé số tương lai."""
    theo, mai = _ban_theo_ngay(chung.doc("BanHang")[["ngay", "so_luong"]]), pd.Timestamp(mai)
    return [int(theo.get(mai - timedelta(days=k), 0)) for k in range(7, 0, -1)]


def _luat(don) -> list:
    """Bốn luật của Kiểm soát với đơn này: on | y (nhắc) | do (chặn). Thứ tự: số lượng, ngân sách, hạn dùng, giá."""
    dau = (("lần mức", "đủ dùng tới"), ("ngân sách",), ("hết hạn", "trước hạn", "dự kiến hư"), ("giá thỏa thuận",))
    ra = []
    for tu in dau:
        muc = {d.get("muc", "on") for d in don if any(t in str(d.get("ly_do_soat") or "") for t in tu)}
        ra.append("do" if "chan" in muc else "y" if "canh_bao" in muc else "on")
    return ra


def _vi_du(don) -> str:
    """Món tốn tiền nhất và phép tính ra nó: 'Bột mì: còn 143 kg, 7 ngày tới cần khoảng 384 kg, đặt 275 kg'."""
    if not don:
        return ""
    d = max(don, key=lambda x: float(x["thanh_tien"]))
    m = re.match(r"Tồn ([\d.]+) (.+?), (\d+) ngày tới dùng ([\d.]+)", str(d.get("ly_do") or ""))
    if not m:
        return ""
    ton, dv, ngay, can = m.groups()
    gon = lambda v: chung.luong(round(float(v)) if float(v) >= 20 else v, dv, d["ten_nl"], True)
    return f"{d['ten_nl'].split(' (')[0].replace(' số 11', '')}: còn {gon(ton)}, {ngay} ngày tới cần {gon(can)}, đặt {chung.luong(d['so_luong'], d['don_vi'], d['ten_nl'])}."


def dem_that(hom_nay) -> dict:
    """Chuyến hàng mới nhất của chính tiệm này, đủ dữ kiện để diễn lại: đã gửi, đã có hóa đơn, đã qua ngày bán. Chưa có thì {}."""
    import so_sach
    from mo_phong import ton_kho
    cac = so_sach.hanh_trinh(hom_nay)
    du = [d for d in dict.fromkeys(h["ngay_lap"] for h in cac)
          if all(h["buoc"][1][0] == "xong" and h["co_hd"] for h in cac if h["ngay_lap"] == d) and d + timedelta(days=1) <= hom_nay]
    if not du:
        return {}
    dem = du[0]
    mai, cua = dem + timedelta(days=1), [h for h in cac if h["ngay_lap"] == dem]
    mon = [d for h in cua for d in h["dong"]]
    k = ton_kho.tao_lai(mai)
    k = k[k["ngay"] == mai].set_index("ma_nl")
    ten = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    ban = luu_tru.doc_bang("BanHang")
    lech = _lech(mon)
    return {"ngay": str(dem), "du_bao": round(float(chung.du_bao_7_ngay(mai, 1)["du_bao"].sum())), "ban_that": int(ban.loc[pd.to_datetime(ban["ngay"]).dt.date == mai, "so_luong"].sum()),
            "don": [d for d in mon if d["so_luong"]], "nhan": [{"ten": d["ten_nl"], "sl": d["nhan"]} for d in mon if d["nhan"]], "tin": {h["ma_ncc"]: "" for h in cua}, "lech": lech,
            "thieu": [{"ten": ten.at[m, "ten_nl"], "sl": float(v), "dv": ten.at[m, "don_vi_mua"]} for m, v in k["thieu"].items() if v > 0.005],
            "kho": {m: (float(x["ton_dau"]), float(x["ton_dau"]) + float(x["nhap"])) for m, x in k.iterrows()}}


def du_lieu(r: dict, ten_ncc: dict) -> dict:
    n = pd.Timestamp(r["ngay"])
    mai = n + timedelta(days=1)
    nl, kho = luu_tru.doc_bang("NguyenLieu"), _ton_kho()
    sau, nhan = kho["ngay"].get(f"{mai:%Y-%m-%d}", {}), {x["ten"]: x["sl"] for x in r["nhan"]}
    o = []
    for x in nl.itertuples():
        ten = x.ten_nl.split(" (")[0]
        s = float(sau.get(x.ma_nl, 0))
        t = max(s - nhan.get(x.ten_nl, 0), 0)
        if "kho" in r:                          # đêm thật của tiệm: lấy từ sổ kho, không lấy từ đợt chạy thử
            t, s = r["kho"][x.ma_nl]
        cao = max(kho["max"].get(x.ma_nl) or 1, s)
        o.append({"ten": ten, "gon": ten.replace(" không đường", "").replace(" thanh", "").replace(" tươi", "").replace(" số 11", "").replace(" nở khô", "").replace(" ngũ cốc trộn", "").replace(" cát trắng", ""),
                  "truoc": round(t / cao, 3), "sau": round(s / cao, 3)})
    o.sort(key=lambda m: ["Bột", "Đườ", "Sữa", "Trứ", "Bơ ", "Chả", "Trá", "Sô-", "Hạt", "Men", "Muố"].index(m["ten"][:3]))
    gon = lambda t: t.split(" (")[0]
    return {
        "ngay": f"{THU_NGAN[n.weekday()]} {ngay_ngan(n)}", "mai": f"{THU_NGAN[mai.weekday()]} {ngay_ngan(mai)}", "du_bao": so_vn(r["du_bao"]), "ban_that": so_vn(r["ban_that"]) if r["ban_that"] else None,
        "so_du_bao": r["du_bao"], "so_ban": r["ban_that"] or 0,
        "don": [{"ten": gon(d["ten_nl"]), "sl": chung.luong(d["so_luong"], d["don_vi"], d["ten_nl"])} for d in r["don"]], "tong": tien(sum(d["thanh_tien"] for d in r["don"])),
        "luu_y": [gon(d["ten_nl"]) for d in r["don"] if d["muc"] != "on"], "ncc": [ten_ncc.get(m, m) for m in r["tin"]], "nhan": len(r["nhan"]),
        "thieu": [f"{gon(d['ten'])} {chung.luong(d['sl'], d['dv'], d['ten'], True)}" for d in r["thieu"]], "kho": o, "lech": r.get("lech", []), "don_sai": DON_SAI,
        "ca": r.get("ca"), "cho_phieu": [ten_ncc.get(m, m) for m in r.get("cho_phieu", [])], "chua_chot": [ten_ncc.get(m, m) for m in r.get("chua_chot", [])],
        "da_chot": [{"ten": ten_ncc.get(x["ma"], x["ma"]), "cach": x["cach"]} for x in r.get("da_chot", [])],
        "dung": r.get("dung"), "bi_chan": r.get("bi_chan", 0), "chua_gui": r.get("chua_gui", False), "lich_su": _lich_su(mai), "luat": _luat(r["don"]), "vi_du": _vi_du(r["don"]),
    }


def ve_tiem(r: dict, ten_ncc: dict):
    """Vẽ tiệm 3D cho đêm r. Trả tên mục khách vừa bấm vào, "" khi chưa bấm, None = máy này không vẽ được."""
    if st.session_state.get("hong_3d"):
        return None
    kq = _KHUNG(du_lieu=du_lieu(r, ten_ncc), key="tiem_3d", default=None)
    if isinstance(kq, dict) and kq.get("hong"):
        st.session_state["hong_3d"] = kq["hong"]
        st.rerun()
    if isinstance(kq, dict) and kq.get("toi") and kq.get("lan") != st.session_state.get("lan_bam_3d"):
        st.session_state["lan_bam_3d"] = kq["lan"]          # mỗi cú bấm chỉ chuyển trang một lần, quay lại không bị đẩy đi tiếp
        return kq["toi"]
    return ""
