"""Phiếu 08 • Phan Ngọc Thanh Phương. Tính theo lô, đơn vị mua, không làm tròn giữa kỳ."""
from collections import defaultdict, deque
from datetime import date, timedelta
import math

import pandas as pd

import cau_hinh
import luu_tru

MOC = date(2022, 7, 3)             # TonKhoBanDau đã chốt cuối ngày này
MOT = timedelta(days=1)
EPS = 1e-9
COT = ["ngay", "ma_nl", "ton_hien_tai", "dang_ve", "thieu", "huy", "lo"]      # lo = hạn từng lô, ví dụ "2022-07-09:1.5;2022-07-12:12"
COT_MUA = ["ma_nl", "ton_hien_tai", "dang_ve", "lo"]
DA_DUYET = ("da_duyet", "da_gui")


DUOI_BU = "-bu"                    # đơn "D20220703-bu" = chuyến giao bù phần thiếu của đơn D20220703, tiền đã nằm trong đơn gốc
MO_CUA, CHOT_KHO = "Mở cửa buổi sáng", "Chốt kho cuối ngày"


def dang_ban_ngay(ngay):
    """CA NGÀY: quán đã sang ngày này nhưng chưa tới 21h, số bán trong ngày CHƯA biết. Đọc từ nhật ký nên tắt mở lại vẫn đúng."""
    if not cau_hinh.DANG_DEMO or ngay != cau_hinh.hom_nay():
        return False
    nk = luu_tru.doc_bang("NhatKy")
    if nk.empty:
        return False
    viec = nk.loc[nk["luc"].astype(str).str[:10] == str(ngay), "viec"]
    return bool((viec == MO_CUA).any() and not (viec == CHOT_KHO).any())


def ngay_chot(hom_nay):
    """Ngày gần nhất đã biết số bán: ca ngày thì là hôm qua, tối chốt sổ xong thì là hôm nay."""
    return hom_nay - MOT if dang_ban_ngay(hom_nay) else hom_nay


def la_giao_bu(ma_don):
    return str(ma_don).endswith(DUOI_BU)


def so(x, ten, duong=False):
    v = float(x)
    if not math.isfinite(v) or v < 0 or (duong and v == 0):
        raise ValueError(f"{ten} không hợp lệ: {x}")
    return v


def ngay_cua(x):
    d = pd.Timestamp(x)
    if pd.isna(d):
        raise ValueError("Ngày bị trống")
    return d.date()


def nhu_cau(ban, dl, nl):
    """Bán × định lượng, sau đó quy về kg, hộp, quả, gói. Tách nhu cầu và xuất thực."""
    b = ban.copy()
    b["ngay"] = pd.to_datetime(b["ngay"], errors="raise").dt.date
    if b.ngay.isna().any() or b.duplicated(["ngay", "ma_mon"]).any():
        raise ValueError("BanHang thiếu ngày hoặc trùng ngày và món")
    if not set(b.ma_mon) <= set(dl.ma_mon) or not set(dl.ma_nl) <= set(nl.index):
        raise ValueError("Thiếu định lượng hoặc mã nguyên liệu")
    if "don_vi" in dl and "don_vi_dinh_luong" in nl:
        if (dl.don_vi != dl.ma_nl.map(nl.don_vi_dinh_luong)).any():
            raise ValueError("Sai đơn vị giữa DinhLuong và NguyenLieu")
    b["so_luong"] = b.so_luong.map(lambda x: so(x, "Số bán"))
    if "dong_cua" in b:
        nghi = pd.to_numeric(b.dong_cua)
        if not nghi.isin([0, 1]).all() or nghi.groupby(b.ngay).nunique().gt(1).any():
            raise ValueError("Cờ đóng cửa không nhất quán")
        b.loc[nghi == 1, "so_luong"] = 0
    dm = dl.copy()
    dm["luong_tren_1_mon"] = dm.luong_tren_1_mon.map(lambda x: so(x, "Định lượng"))
    he_so = dm.pivot_table(index="ma_mon", columns="ma_nl", values="luong_tren_1_mon",
                           aggfunc="sum", fill_value=0).reindex(columns=nl.index, fill_value=0)
    qd = nl.quy_doi_1_don_vi_mua.map(lambda x: so(x, "Quy đổi", True))
    mon = b.pivot(index="ngay", columns="ma_mon", values="so_luong").reindex(columns=he_so.index)
    if mon.isna().any().any():
        raise ValueError("BanHang thiếu dòng ngày × món, cần kiểm tra dữ liệu")
    return (mon @ he_so).div(qd, axis=1)


class SoKho:
    """Mỗi chính sách có sổ riêng. Mỗi lô lưu hạn cuối, lượng còn và giá vốn."""
    def __init__(self, nl, ton, gia):
        self.nl = nl
        self.han, self.lo = {}, {}
        self.cho = defaultdict(list)
        self.ngay = MOC
        if set(ton.index) != set(nl.index) or not ton.index.is_unique or not nl.index.is_unique:
            raise ValueError("Mã nguyên liệu trong tồn đầu kỳ bị thiếu hoặc trùng")
        for n, r in nl.iterrows():
            h = so(r.han_dung_ngay, "Hạn dùng")
            if not h.is_integer():
                raise ValueError("Hạn dùng phải là số ngày nguyên")
            self.han[n] = int(h)
            q = so(ton.at[n, "ton_hien_tai"], "Tồn đầu kỳ")
            if so(ton.at[n, "dang_ve"], "Đang về đầu kỳ") > EPS:
                raise ValueError(f"{n}: cần ngày giao của hàng đang về đầu kỳ")
            self.lo[n] = deque([[MOC + MOT * (int(h) // 2), q, float(gia[n])]])

    def dat(self, n, giao, q, gia):
        if n not in self.lo or giao <= self.ngay:
            raise ValueError(f"Đơn không hợp lệ: {n}, giao {giao}, lập {self.ngay}")
        self.cho[n].append((giao, so(q, "Số đặt", True), so(gia, "Giá")))

    def dang_ve(self, n, truoc=None):
        return sum(q for d, q, _ in self.cho[n] if truoc is None or d < truoc)

    def ton(self, n):
        return sum(lo[1] for lo in self.lo[n])

    def ghi_lo(self, n):
        """Hạn từng lô còn trong kho, để agent Mua hàng không tính nhầm hàng sắp hư là còn dùng được."""
        return ";".join(f"{han}:{q:.6g}" for han, q, _ in self.lo[n] if q > EPS)

    def dem_lai(self, n, so_dem, gia):
        """Chủ quán đếm lại cuối ngày: thiếu thì bớt lô cũ trước, dư thì thêm vào lô mới nhất. Trả phần chênh."""
        chenh = so_dem - self.ton(n)
        ds = self.lo[n]
        if chenh > EPS:
            if ds:
                ds[-1][1] += chenh
            else:
                ds.append([self.ngay + MOT * self.han[n], chenh, gia])
        bot = -chenh
        while ds and bot > EPS:
            lay = min(ds[0][1], bot)
            ds[0][1] -= lay
            bot -= lay
            if ds[0][1] <= EPS:
                ds.popleft()
        return chenh

    def chot(self, ngay, can):
        """Hủy lô quá hạn trước khi dùng, nhận đúng ngày, xuất lô cũ nhất trước."""
        if ngay != self.ngay + MOT:
            raise ValueError("Phải chạy liên tục từng ngày")
        self.ngay = ngay
        kq = []
        for n, ds in self.lo.items():
            dau = self.ton(n)
            huy = tien_huy = nhap = 0.0
            while ds and ds[0][0] < ngay:  # được dùng đến hết ngày ghi trên lô
                _, q, gia = ds.popleft()
                huy += q
                tien_huy += q * gia
            for d, q, gia in self.cho[n]:
                if d == ngay:
                    ds.append([d + MOT * self.han[n], q, gia])
                    nhap += q
            self.cho[n] = [x for x in self.cho[n] if x[0] > ngay]
            con = yeu_cau = so(can[n], "Nhu cầu")
            while ds and con > EPS:
                lay = min(ds[0][1], con)
                con -= lay
                ds[0][1] -= lay
                if ds[0][1] <= EPS:
                    ds.popleft()
            thieu = con if con > EPS else 0.0
            dung = yeu_cau - thieu
            cuoi = self.ton(n)
            sai = dau + nhap - dung - huy - cuoi
            if abs(sai) > EPS or cuoi < 0:
                raise ArithmeticError(f"Lệch tồn {ngay} {n}: {sai}")
            kq.append(dict(ngay=ngay, ma_nl=n, ton_dau=dau, nhap=nhap, nhu_cau=yeu_cau,
                           da_dung=dung, thieu=thieu, huy=huy, ton_hien_tai=cuoi,
                           dang_ve=self.dang_ve(n), tien_huy=tien_huy, sai_so=sai))
        return kq


def du_lieu():
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    ton = luu_tru.doc_bang("TonKhoBanDau").set_index("ma_nl")
    gia = luu_tru.doc_bang("BangGia").groupby("ma_nl").don_gia_vnd.min()
    can = nhu_cau(luu_tru.doc_bang("BanHang"), luu_tru.doc_bang("DinhLuong"), nl)
    return nl, ton, gia, can


def luong_phieu(r):
    """Lượng mà phiếu tính tiền, dùng để ra đơn giá. Sổ cũ chưa có cột này thì bằng lượng cộng kho."""
    q = pd.to_numeric(getattr(r, "cong_phieu", None), errors="coerce")
    return float(q) if pd.notna(q) and q > 0 else float(pd.to_numeric(r.cong_kho, errors="coerce"))


def _ghep_hoa_don(don, ngay):
    """Hàng về theo hóa đơn chủ quán đã bấm Đúng.

    Đơn đã duyệt tự vào kho đúng ngày giao. Nên hóa đơn của hàng ĐÃ ĐẶT (cùng NCC, cùng món, giao trong
    2 ngày gần đây) chỉ thay số đặt bằng số giao thật, không cộng thêm lần nữa. Còn lại là hàng mua thêm.
    Trả: {vị trí đơn: số giao thật}, {ngày: [(ma_nl, số lượng, đơn giá)]}
    """
    thuc, them, gom = {}, defaultdict(list), defaultdict(float)
    nhap = luu_tru.doc_bang("NhapKho")
    if nhap.empty or not {"ngay_kho", "cong_kho"} <= set(nhap.columns):
        return thuc, them
    for r in nhap.itertuples(index=False):
        q = pd.to_numeric(r.cong_kho, errors="coerce")
        d = pd.to_datetime(r.ngay_kho, errors="coerce")
        khong_giao = r.trang_thai == "khong_giao"          # chủ quán báo món này NCC không giao
        if pd.isna(q) or (q <= 0 and not khong_giao) or pd.isna(d) or not MOC <= d.date() <= ngay:
            continue
        d = d.date()
        khop = [i for i, o in enumerate(don) if o.ma_nl == r.ma_nl and o.ma_ncc == r.ma_ncc
                and d - MOT * 2 <= ngay_cua(o.ngay_giao) <= d]
        if khop:
            cuoi = max(ngay_cua(don[i].ngay_giao) for i in khop)
            gom[tuple(i for i in khop if ngay_cua(don[i].ngay_giao) == cuoi)] += float(q)
        elif not khong_giao:
            tien = pd.to_numeric(r.thanh_tien, errors="coerce")
            them[d].append((r.ma_nl, float(q), 0.0 if pd.isna(tien) else float(tien) / luong_phieu(r)))
    for nhom, q in gom.items():                            # hàng giao bù đi chung chuyến với đơn mới: đắp đủ từng đơn, còn dư dồn vào đơn sau cùng
        for i in nhom[:-1]:
            thuc[i] = min(float(don[i].so_luong), q)
            q -= thuc[i]
        thuc[nhom[-1]] = q
    return thuc, them


def tao_lai(ngay, ban_ngay=None):
    """Dựng lại từ mốc để giữ tuổi lô khi mở lại Python, kể cả khi sửa đơn cũ.
    ban_ngay: đang ca ngày thì hàng sáng nay đã vào kho nhưng chưa trừ phần bán, vì chưa biết bán bao nhiêu."""
    ban_ngay = dang_ban_ngay(ngay) if ban_ngay is None else ban_ngay
    nl, ton, gia, can = du_lieu()
    so_kho = SoKho(nl, ton, gia)
    don = luu_tru.doc_bang("DonDeXuat")
    lich = defaultdict(list)
    da_duyet = [r for r in don.itertuples(index=False)
                if r.trang_thai in DA_DUYET and MOC <= ngay_cua(r.ngay_lap) <= ngay]
    thuc, them = _ghep_hoa_don(da_duyet, ngay)
    for i, r in enumerate(da_duyet):
        lich[ngay_cua(r.ngay_lap)].append((i, r))
    dem = {}                                              # lần đếm sau cùng của mỗi món mỗi ngày
    for r in luu_tru.doc_bang("KiemKho").itertuples(index=False):
        dem.setdefault(ngay_cua(r.ngay), {})[r.ma_nl] = so(r.so_dem, "Số đếm")
    ds = []
    d = MOC
    while d <= ngay:
        if d == MOC:
            for n, q, g in them[d]:
                so_kho.lo[n].append([d + MOT * so_kho.han[n], q, g])
            dong = [dict(ngay=d, ma_nl=n, ton_hien_tai=so_kho.ton(n), thieu=0., huy=0.)
                    for n in nl.index]
        else:
            if d not in can.index:
                raise ValueError(f"Chưa có BanHang ngày {d}, không tự điền 0")
            for n, q, g in them[d]:
                so_kho.dat(n, d, q, g)
            dong = so_kho.chot(d, can.loc[d] * 0 if ban_ngay and d == ngay else can.loc[d])
        for r in dong:
            r["dieu_chinh"] = 0.0
            if r["ma_nl"] in dem.get(d, {}):
                r["dieu_chinh"] = so_kho.dem_lai(r["ma_nl"], dem[d][r["ma_nl"]], float(gia[r["ma_nl"]]))
                r["ton_hien_tai"] = so_kho.ton(r["ma_nl"])
        for i, r in lich[d]:
            if hasattr(r, "don_vi") and r.don_vi != nl.at[r.ma_nl, "don_vi_mua"]:
                raise ValueError(f"Sai đơn vị mua {r.ma_nl}")
            q = so(r.so_luong, "Số lượng", True)
            if thuc.get(i, q) > 0:
                so_kho.dat(r.ma_nl, ngay_cua(r.ngay_giao), thuc.get(i, q), float(r.thanh_tien) / q)
        for r in dong:
            r["dang_ve"] = so_kho.dang_ve(r["ma_nl"])
            r["lo"] = so_kho.ghi_lo(r["ma_nl"])
        ds.extend(dong)
        d += MOT
    return pd.DataFrame(ds)


def xem_ton(ngay):
    """Tồn cuối ngày để Dashboard hiện, chỉ tính chứ không ghi gì."""
    ngay = ngay_cua(ngay)
    df = tao_lai(ngay)
    return df[df.ngay == ngay][COT_MUA].reset_index(drop=True)


def cap_nhat_ton_kho(ngay):
    """Ghi đúng các cột COT. Gọi lại không cộng trùng. Chạy lùi vẫn giữ các ngày sau."""
    ngay = ngay_cua(ngay)
    if ngay < MOC:
        raise ValueError(f"Tồn đầu kỳ chỉ có từ {MOC}")
    chi_tiet = tao_lai(ngay)
    moi = chi_tiet[COT].copy()
    cu = _doc_bang_ton()
    if not cu.empty:
        sau = cu[cu.ngay > ngay]
        if not sau.empty:
            moi = pd.concat([moi, sau.reindex(columns=COT)], ignore_index=True)
    luu_tru.ghi_bang("TonKho", moi)
    return chi_tiet[chi_tiet.ngay == ngay].reset_index(drop=True)


def _doc_bang_ton():
    try:
        df = luu_tru.doc_bang("TonKho")
    except KeyError:
        return pd.DataFrame(columns=COT)
    except Exception as exc:
        if type(exc).__name__ == "WorksheetNotFound":
            return pd.DataFrame(columns=COT)
        raise
    if not df.empty:
        df["ngay"] = pd.to_datetime(df.ngay).dt.date
        if df.duplicated(["ngay", "ma_nl"]).any():
            raise ValueError("TonKho có dòng trùng ngày × nguyên liệu")
    return df


def doc_ton_kho(ngay):
    """Điểm nối duy nhất với vong_21h. Không lấy nhầm tồn của ngày tương lai."""
    ngay = ngay_cua(ngay)
    df = _doc_bang_ton()
    if not df.empty:
        dung_ngay = df[df.ngay == ngay]
        if not dung_ngay.empty:
            ma = luu_tru.doc_bang("TonKhoBanDau").ma_nl
            if set(dung_ngay.ma_nl) != set(ma):
                raise ValueError(f"TonKho thiếu hoặc thừa mã ngày {ngay}")
            return dung_ngay.reindex(columns=COT_MUA).reset_index(drop=True)      # sổ cũ chưa có cột lo → để trống
    if ngay == MOC:
        dau = luu_tru.doc_bang("TonKhoBanDau")
        han = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")["han_dung_ngay"]
        return dau.assign(lo=[f"{MOC + MOT * (int(han[r.ma_nl]) // 2)}:{r.ton_hien_tai:.6g}" for r in dau.itertuples()])[COT_MUA]
    return cap_nhat_ton_kho(ngay)[COT_MUA]
