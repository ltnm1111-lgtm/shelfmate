"""TIỆM BÁNH 3D ở màn "Chạy thử": đổi nhật ký một đêm thành dữ liệu cho tiem_3d/tiem.js vẽ.

Không bịa số: dự báo, đơn, nhà cung cấp, số bán thật lấy từ nhật ký 89 đêm; kệ kho lấy từ so_lieu_13_tuan.csv.
Chạy được khi không có mạng (three.js nằm sẵn trong thư mục tiem_3d). Máy không vẽ được 3D thì ve_tiem trả False để trang dùng năm thẻ chữ.
"""
import mimetypes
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
        cao = kho["max"].get(x.ma_nl) or 1
        o.append({"ten": ten, "gon": ten.replace(" không đường", "").replace(" thanh", "").replace(" tươi", "").replace(" số 11", "").replace(" nở khô", "").replace(" ngũ cốc trộn", "").replace(" cát trắng", ""),
                  "truoc": round(t / cao, 3), "sau": round(s / cao, 3)})
    o.sort(key=lambda m: ["Bột", "Đườ", "Sữa", "Trứ", "Bơ ", "Chả", "Trá", "Sô-", "Hạt", "Men", "Muố"].index(m["ten"][:3]))
    gon = lambda t: t.split(" (")[0]
    return {
        "ngay": f"{THU_NGAN[n.weekday()]} {ngay_ngan(n)}", "mai": f"{THU_NGAN[mai.weekday()]} {ngay_ngan(mai)}", "du_bao": so_vn(r["du_bao"]), "ban_that": so_vn(r["ban_that"]) if r["ban_that"] else None,
        "so_du_bao": r["du_bao"], "so_ban": r["ban_that"] or 0,
        "don": [{"ten": gon(d["ten_nl"]), "sl": f"{so_gon(d['so_luong'])} {d['don_vi']}"} for d in r["don"]], "tong": tien(sum(d["thanh_tien"] for d in r["don"])),
        "luu_y": [gon(d["ten_nl"]) for d in r["don"] if d["muc"] != "on"], "ncc": [ten_ncc.get(m, m) for m in r["tin"]], "nhan": len(r["nhan"]),
        "thieu": [f"{gon(d['ten'])} {so_gon(d['sl'])} {d['dv']}" for d in r["thieu"]], "kho": o, "don_sai": DON_SAI,
    }


def ve_tiem(r: dict, ten_ncc: dict) -> bool:
    """Vẽ tiệm 3D cho đêm r. False = máy này không vẽ được."""
    if st.session_state.get("hong_3d"):
        return False
    kq = _KHUNG(du_lieu=du_lieu(r, ten_ncc), key="tiem_3d", default=None)
    if isinstance(kq, dict) and kq.get("hong"):
        st.session_state["hong_3d"] = kq["hong"]
        st.rerun()
    return True
