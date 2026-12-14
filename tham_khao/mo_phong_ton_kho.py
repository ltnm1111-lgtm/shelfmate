"""Mo phong ton kho tung ngay trong 13 tuan thi (4/7/2022 -> 30/9/2022) - ShelfMate.

Moi ngay (theo thu tu that ngoai doi):
  sang : bo hang het han -> nhan hang ve
  ngay : ban hang that (Kaggle) -> tru nguyen lieu theo dinh luong; thieu thi ghi 'thieu'
  21h  : dat hang cho nha cung cap (2 chinh sach de so sanh)
Chinh sach 'Kinh nghiem': uoc dung = so ban cung thu tuan truoc x 1,1
Chinh sach 'Agent'      : uoc dung = du bao LightGBM (backtest_results.csv) + ton an toan 1 do lech chuan
Dau vao: out/ShelfMate_DuLieu_QuanAo.xlsx (hoac file cu NhapDu_...), backtest_results.csv
Dau ra : them 2 sheet TonKhoTheoNgay, KetQuaMoPhong vao file xlsx.
Luu y: du bao Agent duoc tao moi thu Hai (backtest), nen voi ngay can du bao roi sang tuan sau,
mo hinh da thay toi da 1-2 ngay du lieu moi hon ngay dat hang. Sai lech nho, ghi trong BangGiaDinh.
"""
import sys, math
import numpy as np
import pandas as pd
from openpyxl import load_workbook

XLSX = sys.argv[1] if len(sys.argv) > 1 else "out/ShelfMate_DuLieu_QuanAo.xlsx"
BT = sys.argv[2] if len(sys.argv) > 2 else "backtest_results.csv"
START, END = pd.Timestamp("2022-07-04"), pd.Timestamp("2022-09-30")
Z = 1.0

x = pd.read_excel(XLSX, sheet_name=None)
mon, nl, dl, ncc, gia, ton0, ban = (x[k] for k in ["DanhMucMon", "NguyenLieu", "DinhLuong", "NhaCungCap", "BangGia", "TonKhoBanDau", "BanHang"])
ban["ngay"] = pd.to_datetime(ban["ngay"])
days = pd.date_range(START, END)
nls = nl["ma_nl"].tolist()
qd = nl.set_index("ma_nl")["quy_doi_1_don_vi_mua"]
han = nl.set_index("ma_nl")["han_dung_ngay"]
# dinh luong theo don vi mua
D = dl.pivot_table(index="ma_mon", columns="ma_nl", values="luong_tren_1_mon", aggfunc="sum").reindex(columns=nls).fillna(0)
D = D / qd

# so ban that & du bao theo mon
actual = ban.pivot_table(index="ngay", columns="ma_mon", values="so_luong").reindex(columns=D.index).fillna(0)
closed = ban.groupby("ngay")["dong_cua"].max()
bt = pd.read_csv(BT, parse_dates=["date"])
goc2ma = dict(zip(mon["ten_goc_kaggle"], mon["ma_mon"]))
bt["ma_mon"] = bt["item"].map(goc2ma)
ai = bt.pivot_table(index="date", columns="ma_mon", values="ai").reindex(index=days, columns=D.index).fillna(0)
sd = bt.groupby("ma_mon")["ai_sd"].mean().reindex(D.index).fillna(0)

use_actual = actual @ D                          # ngay x nguyen lieu
f_ai = ai @ D
var_ai = pd.Series(((sd.values[:, None] * D.values) ** 2).sum(axis=0), index=nls)  # phuong sai 1 ngay
lag7 = actual.shift(7, freq="D").reindex(days).fillna(0)
f_kn = (lag7 @ D) * 1.10
for c in (f_ai, f_kn):
    c.loc[[d for d in days if closed.get(d, 0) == 1]] = 0   # tiem biet truoc ngay nghi

# nha cung cap chinh = re nhat trong cac NCC khong phai du phong
g = gia.merge(ncc[["ma_ncc", "thoi_gian_giao_ngay", "lich_giao"]], on="ma_ncc")
g = g[g["ma_ncc"] != "NCC03"].sort_values("don_gia_vnd").drop_duplicates("ma_nl").set_index("ma_nl")

def arrival(d, nl_id):
    a = d + pd.Timedelta(days=max(int(g.loc[nl_id, "thoi_gian_giao_ngay"]), 1))
    if "Thứ 2–Thứ 7" in g.loc[nl_id, "lich_giao"] and a.dayofweek == 6:
        a += pd.Timedelta(days=1)                 # NCC nghi Chu nhat
    return a

def run(policy):
    lots = {n: [[float(ton0.set_index("ma_nl").loc[n, "ton_hien_tai"]), START - pd.Timedelta(days=1) + pd.Timedelta(days=int(han[n]) // 2)]] for n in nls}
    pipe = {n: [] for n in nls}                    # [ngay_ve, so_luong]
    rows = []
    for d in days:
        for n in nls:
            ton_truoc = sum(q for q, _ in lots[n])
            huy = sum(q for q, e in lots[n] if e < d)
            lots[n] = [[q, e] for q, e in lots[n] if e >= d]
            nhap = sum(q for a, q in pipe[n] if a == d)
            if nhap:
                lots[n].append([nhap, d + pd.Timedelta(days=int(han[n]))])
            pipe[n] = [[a, q] for a, q in pipe[n] if a != d]
            can = float(use_actual.loc[d, n]) if d in use_actual.index else 0.0
            con = can
            for lot in lots[n]:
                lay = min(lot[0], con); lot[0] -= lay; con -= lay
            lots[n] = [l for l in lots[n] if l[0] > 1e-9]
            thieu = max(con, 0.0)
            ton_cuoi = sum(q for q, _ in lots[n])
            # 21h dat hang
            a1 = arrival(d, n); a2 = arrival(d + pd.Timedelta(days=1), n)
            win = pd.date_range(d + pd.Timedelta(days=1), a2 - pd.Timedelta(days=1))
            f = f_ai if policy == "Agent" else f_kn
            S = float(f.reindex(win).fillna(0)[n].sum())
            if policy == "Agent":
                S += Z * math.sqrt(var_ai[n] * len(win))
            vi_the = ton_cuoi + sum(q for a, q in pipe[n] if a < a2)
            dat = max(0.0, S - vi_the)
            if dat > 0:
                goi = float(g.loc[n, "so_luong_dat_toi_thieu"])
                dat = math.ceil(dat / goi) * goi
                pipe[n].append([a1, dat])
            rows.append((d.date(), policy, n, round(ton_truoc, 2), round(nhap, 2), round(can, 2), round(thieu, 2),
                         round(huy, 2), round(ton_cuoi, 2), round(dat, 2), g.loc[n, "ma_ncc"]))
    return rows

cols = ["ngay", "chinh_sach", "ma_nl", "ton_cuoi_ngay_hom_truoc", "nhap_sang_nay", "can_dung_trong_ngay",
        "thieu", "huy_het_han", "ton_cuoi_ngay", "dat_hang_toi_nay", "ma_ncc"]
sim = pd.DataFrame(run("Kinh nghiệm") + run("Agent"), columns=cols)
sim = sim.merge(nl[["ma_nl", "ten_nl", "don_vi_mua"]], on="ma_nl")
price = g["don_gia_vnd"]
sim["gia"] = sim["ma_nl"].map(price)
sim = sim[["ngay", "chinh_sach", "ma_nl", "ten_nl", "don_vi_mua", "ton_cuoi_ngay_hom_truoc", "nhap_sang_nay",
           "can_dung_trong_ngay", "thieu", "huy_het_han", "ton_cuoi_ngay", "dat_hang_toi_nay", "ma_ncc", "gia"]]

def tom(d):
    return pd.Series({
        "so_ngay_nguyen_lieu_bi_thieu": int((d["thieu"] > 0).sum()),
        "so_ngay_co_it_nhat_1_nguyen_lieu_thieu": int(d.groupby("ngay")["thieu"].max().gt(0).sum()),
        "tien_hang_huy_vnd": int((d["huy_het_han"] * d["gia"]).sum()),
        "tien_mua_hang_vnd": int((d["dat_hang_toi_nay"] * d["gia"]).sum()),
        "gia_tri_ton_kho_tb_vnd": int((d["ton_cuoi_ngay"] * d["gia"]).groupby(d["ngay"]).sum().mean()),
    })
kq = sim.groupby("chinh_sach").apply(tom, include_groups=False).reset_index()
print(kq.to_string())
theo_nl = sim.groupby(["ma_nl", "ten_nl", "chinh_sach"]).agg(ngay_thieu=("thieu", lambda s: int((s > 0).sum())),
                                                             luong_huy=("huy_het_han", "sum")).reset_index()
print(theo_nl.to_string())
sim = sim.drop(columns="gia")

with pd.ExcelWriter(XLSX, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
    sim.to_excel(w, sheet_name="TonKhoTheoNgay", index=False)
    kq.to_excel(w, sheet_name="KetQuaMoPhong", index=False)
    theo_nl.to_excel(w, sheet_name="KetQuaMoPhong", index=False, startrow=len(kq) + 3)
wb = load_workbook(XLSX)
for name in ["TonKhoTheoNgay", "KetQuaMoPhong"]:
    ws = wb[name]; ws.freeze_panes = "A2"
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(12, max(len(str(c.value or "")) for c in col[:50]) + 2), 40)
hd = wb["HuongDan"]
hd.append(["TonKhoTheoNgay", "Tồn kho từng ngày 4/7–30/9/2022 cho 2 cách đặt hàng (kinh nghiệm và agent): tồn cuối ngày hôm trước, nhập, dùng, thiếu, hủy, đặt tối nay", "Bạn 3, Bạn 7, Bạn 9"])
hd.append(["KetQuaMoPhong", "Tổng kết mô phỏng 13 tuần: số ngày thiếu nguyên liệu, tiền hàng hủy, tiền mua hàng, giá trị tồn kho trung bình", "Bạn 9, Bạn 10, Mẫn"])
wb.save(XLSX)
print("Da ghi", len(sim), "dong")
