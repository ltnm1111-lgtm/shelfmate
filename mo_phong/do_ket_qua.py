"""Đo 89 vòng 21h. Chạy từ thư mục dự án: python mo_phong/do_ket_qua.py"""
import shutil
import re
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import warnings
from unittest.mock import patch

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cau_hinh
import luu_tru
import vong_21h
from mo_phong.ton_kho import (MOC, MOT, COT, DA_DUYET, EPS, SoKho, cap_nhat_ton_kho,
                               du_lieu)

CUOI = date(2022, 9, 30)
NGAY = [MOC + i * MOT for i in range((CUOI - MOC).days)]
KN, SM = "Kinh nghiệm", "ShelfMate"
THU_MUC = Path(__file__).resolve().parent / "ket_qua"
BANG = ("BanHang", "DinhLuong", "NguyenLieu", "TonKhoBanDau", "BangGia",
        "NhaCungCap", "DanhMucMon")


@contextmanager
def phien_rieng():
    """Mỗi lần chạy là một sổ trống trong RAM. Không ghi ngược Excel/Sheet của nhóm.
    Chỉ dùng trong tiến trình đo riêng, không chạy chung tiến trình với bot.
    """
    bo = {ten: luu_tru.doc_bang(ten) for ten in BANG}
    # Lấy dữ liệu nguồn đúng một lần qua luu_tru, chỉ cho agent thấy quá khứ.
    ban = bo["BanHang"].copy()
    ban["ngay"] = pd.to_datetime(ban.ngay)
    for ten, cot in luu_tru.BANG_MOI.items():
        bo[ten] = pd.DataFrame(columns=cot)
    bo["TonKho"] = pd.DataFrame(columns=COT)
    bo["TonKhoTheoNgay"] = pd.DataFrame()
    doc_goc = luu_tru.doc_bang

    def doc(ten):
        if ten not in bo:
            if ten == "KetQuaMoPhong":
                raise ValueError("Không dùng kết quả thử nghiệm cũ để ra quyết định")
            bo[ten] = doc_goc(ten)
        return bo[ten].copy()

    def ghi(ten, df):
        if ten in BANG:
            raise ValueError(f"Không sửa dữ liệu đầu vào {ten}")
        bo[ten] = df.copy()

    def toi(d):
        cau_hinh.NGAY_GIA_LAP = str(d)
        bo["BanHang"] = ban.loc[ban.ngay <= pd.Timestamp(cau_hinh.hom_nay())].copy()

    with (patch.object(luu_tru, "doc_bang", doc), patch.object(luu_tru, "ghi_bang", ghi),
          patch.object(cau_hinh, "NGAY_GIA_LAP", str(MOC)),
          patch.object(cau_hinh, "AI_GIA", True), patch.object(cau_hinh, "TELEGRAM_CONSOLE", True)):
        yield toi


def dem_ai(nk):
    """Một sự kiện goi_ai_* là một yêu cầu logic, không đếm lap_don."""
    v = nk["viec"].astype(str).str.lower()
    goi = v.str.startswith("goi_ai_") | v.eq("goi_ai")
    return int(goi.sum())


def do_shelfmate(toi):
    chi_tiet, toc_do = [], []
    toi(MOC)
    ton = vong_21h.ton_kho_hien_tai(MOC)
    for i, d in enumerate(NGAY, 1):
        # Lúc đặt đơn chỉ được thấy doanh số tới tối d. Sau đó mới mở ngày d+1.
        can_doi = ton.set_index("ma_nl")[["ton_hien_tai", "dang_ve"]]
        thuc_te = vong_21h.ton_kho_hien_tai(d).set_index("ma_nl")[["ton_hien_tai", "dang_ve"]]
        if not thuc_te.sort_index().astype(float).equals(can_doi.sort_index().astype(float)):
            raise ValueError("Kiểm tra hàm ton_kho_hien_tai trong vong_21h.py, tồn trả về sai.")
        t = cau_hinh.bay_gio()
        with warnings.catch_warnings():
            # pandas 2.2 cảnh báo khi vòng 21h nối đơn rỗng vào lịch sử.
            warnings.filterwarnings("ignore", message="The behavior of DataFrame concatenation.*",
                                    category=FutureWarning, module="vong_21h")
            vong_21h.chay_vong(d, tu_duyet=True)
        ms = (cau_hinh.bay_gio() - t).total_seconds() * 1000
        toi(d + MOT)
        ngay_moi = cap_nhat_ton_kho(d + MOT)
        ton = ngay_moi
        chi_tiet.append(ngay_moi)
        toc_do.append(ms)
        # Kiểm soát cần lịch sử thật của lần chạy này, không dùng mô phỏng có sẵn.
        tk = pd.concat(chi_tiet, ignore_index=True)
        luu_tru.ghi_bang("TonKhoTheoNgay", tk.assign(chinh_sach="Agent",
                          can_dung_trong_ngay=tk.nhu_cau, ton_cuoi_ngay=tk.ton_hien_tai))
        if i % 20 == 0 or i == len(NGAY):
            print(f"Đã chạy {i}/{len(NGAY)} vòng, chốt đến {d+MOT:%d/%m}.", flush=True)
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[don.trang_thai.isin(DA_DUYET)].copy()
    if (don.muc == "chan").any():
        print("Lưu ý: chay_vong tự duyệt cả dòng bị chặn. Báo Mẫn trước khi chốt.")
    return tk, pd.to_numeric(don.thanh_tien).sum(), toc_do, dem_ai(luu_tru.doc_bang("NhatKy"))


def kinh_nghiem(nl, ton, gia, can):
    """Phiếu 08 quy định lượng ĐẶT, không trừ tồn lần hai hay làm tròn gói.
    Đơn tối d phục vụ d+1. Cùng thứ tuần trước là (d+1) - 7 ngày.
    """
    bang = luu_tru.doc_bang("BangGia")
    ncc = luu_tru.doc_bang("NhaCungCap").set_index("ma_ncc")
    chinh = (bang[bang.ma_ncc != "NCC03"].sort_values("don_gia_vnd")
             .drop_duplicates("ma_nl").set_index("ma_nl"))
    if set(chinh.index) != set(nl.index):
        raise ValueError("Thiếu giá của nhà cung cấp chính")
    # Dùng cùng ưu đãi của nhà cung cấp như bên Mua hàng.
    gia_mua = {}
    for n, r in chinh.iterrows():
        uu_dai = ncc.at[r.ma_ncc, "uu_dai_rieng"]
        ck = re.search(r"(\d+(?:[.,]\d+)?)\s*%", str(uu_dai))
        ty_le = float(ck[1].replace(",", "."))/100 if ck else 0
        gia_mua[n] = round(r.don_gia_vnd * (1 - ty_le))

    kho = SoKho(nl, ton, gia)
    dong, toc_do = [], []
    tien = 0.0
    for d in NGAY:
        t = cau_hinh.bay_gio()
        mai = d + MOT
        tuan_truoc = mai - 7*MOT
        for n in nl.index:
            q = 1.1 * can.at[tuan_truoc, n]
            if q > EPS:
                kho.dat(n, mai, q, gia_mua[n])
                tien += q * gia_mua[n]
        toc_do.append((cau_hinh.bay_gio() - t).total_seconds() * 1000)
        dong.extend(kho.chot(mai, can.loc[mai]))
    # Kinh nghiệm tính bằng phép nhân, không phát sinh yêu cầu AI.
    return pd.DataFrame(dong), tien, toc_do, 0


def thong_ke(kq):
    tk, mua, ms, ai = kq
    if (len(ms) != len(NGAY) or tk.ngay.nunique() != len(NGAY)
            or tk.duplicated(["ngay", "ma_nl"]).any()
            or tk.sai_so.abs().max() > EPS or (tk.ton_hien_tai < 0).any()):
        raise ArithmeticError("Thiếu ngày, trùng nguyên liệu hoặc lệch cân bằng tồn kho")
    # Một ngày thiếu nhiều loại vẫn chỉ tính một lần.
    thieu = tk.loc[tk.thieu > EPS, "ngay"].nunique()
    return [thieu, round(tk.tien_huy.sum()), round(mua), ai, round(sum(ms)/len(ms), 3)]


def chay():
    with phien_rieng() as toi:
        nl, ton, gia, can = du_lieu()
        lan_dau = dem_ai(luu_tru.doc_bang("NhatKy"))
        kn = kinh_nghiem(nl, ton, gia, can)
        if dem_ai(luu_tru.doc_bang("NhatKy")) != lan_dau:
            raise RuntimeError("Cách tính theo kinh nghiệm không được gọi AI")
        sm = do_shelfmate(toi)
        if len(sm[0]) != len(nl)*len(NGAY):
            raise ValueError("Số dòng tồn kho không đủ")
        for k in [kn, sm]:
            kho = k[0].pivot(index="ngay", columns="ma_nl", values="nhu_cau")
            chenh = kho - can.loc[kho.index, kho.columns]
            if chenh.isna().any().any() or chenh.abs().max().max() > EPS:
                raise ArithmeticError("Nhu cầu thực tế hai bên không khớp")
        bang = pd.DataFrame({"Chỉ tiêu": ["Ngày thiếu ít nhất 1 nguyên liệu",
                              "Tiền hủy hàng (đ)", "Tiền mua hàng (đ)",
                              "Số lần gọi AI", "Thời gian TB mỗi vòng 21h (ms)"],
                             KN: thong_ke(kn), SM: thong_ke(sm)})
        return bang, luu_tru.doc_bang("TonKho"), sm[0], kn[0]


def luu_ket_qua(bang, ton, thu_muc):
    """Chỉ dùng bản sao của mẫu Excel vì ghi_bang yêu cầu tệp có sẵn.
    Mọi thao tác với các bảng đều đi qua API chung của nhóm.
    """
    dich = thu_muc / "Ket_qua_08.xlsx"
    if dich.resolve() == cau_hinh.FILE_EXCEL.resolve():
        raise ValueError("Tệp kết quả trùng tệp nguồn")
    # Chỉ sao chép nguyên tệp làm mẫu, không mở hoặc sửa bảng nguồn.
    shutil.copyfile(cau_hinh.FILE_EXCEL, dich)
    with patch.object(cau_hinh, "FILE_EXCEL", dich), patch.object(cau_hinh, "LUU_TRU", "excel"):
        luu_tru.ghi_bang("TonKho", ton[COT])
        luu_tru.ghi_bang("SoSanh08", bang)


def so_vn(v, le=0):
    return f"{v:,.{le}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def in_ket_qua(bang, tk):
    print("\nBột mì số 11 (kg) | Tồn đầu + Nhập - Thực dùng - Hủy = Tồn cuối")
    for r in tk[tk.ma_nl == "NL01"].head(3).itertuples():
        print(f"{r.ngay:%d/%m}    {r.ton_dau:6.2f} + {r.nhap:5.2f} - {r.da_dung:5.2f} - {r.huy:5.2f} = {r.ton_hien_tai:6.2f}")
    print(f"\n{'Chỉ tiêu':<35}{KN:>17}{SM:>17}")
    for i, (ten, a, b) in enumerate(bang.itertuples(index=False)):
        le = 3 if i == 4 else 0
        print(f"{ten:<35}{so_vn(a, le):>17}{so_vn(b, le):>17}")
    print(f"\nĐã kiểm tra {2*len(tk)} dòng của hai chính sách. Kho cân bằng, không âm.")


MUC, PHU, KE = "#163C3C", "#506666", "#D8E4E1"
XANH, CAM, NEN = "#00776C", "#CE7938", "#FAF9F5"
TEN = ["Kinh nghiệm", "ShelfMate"]
MAU = [CAM, XANH]


@lru_cache(None)
def font(co, dam=False):
    for ten in (["arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf"]
                if dam else ["arial.ttf", "DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"]):
        try:
            return ImageFont.truetype(ten, co)
        except OSError:
            pass
    raise OSError("Cần phông Arial hoặc DejaVu Sans để hiển thị tiếng Việt.")


def tien(v):
    return f"{v:,.0f}".replace(",", ".") + " đ"


def doi(a, b, dv):
    if a == b:
        return f"Không đổi ở mức {a} {dv}"
    return ("Giảm" if b < a else "Tăng") + f" {abs(b-a)} {dv}"


def ve(bang, sm, kn, thu_muc, nhan):
    """Hai ảnh dùng cho slide, mọi nhãn và cột được tính từ lần chạy vừa xong."""
    def theo_tuan(tk):
        ngay = tk.groupby("ngay").thieu.max().gt(EPS)
        return ngay.groupby([(d-MOC-MOT).days//7+1 for d in ngay.index]).sum()


    def chu(x, y, s, co=32, mau=MUC, dam=False, neo="lm", rong=1800):
        while co > 16 and draw.textlength(str(s), font=font(co, dam)) > rong:
            co -= 1
        draw.text((x, y), str(s), font=font(co, dam), anchor=neo, fill=mau)

    def trang(i, tieu_de, phu):
        nonlocal img, draw
        img = Image.new("RGB", (1920,1080), NEN)
        draw = ImageDraw.Draw(img)
        chu(90, 64, f"SHELFMATE    /    SỐ LIỆU    {i:02d}", 26, XANH, True)
        chu(1830, 64, nhan+"    •    04/07 – 30/09/2022", 26, PHU, neo="rm")
        chu(88, 152, tieu_de, 62, MUC, True, rong=1730)
        chu(90, 232, phu, 32, PHU, rong=1730)
        for j, x in enumerate([90, 430]):
            draw.rounded_rectangle((x,291,x+32,317),6,fill=MAU[j])
            chu(x+49,304,TEN[j],30,MUC,True)
        draw.line((90,978,1830,978),KE,3)
        chu(90,1022,"Nguồn  ·  ShelfMate, Phiếu 08   /   BanHang × DinhLuong, đơn đặt và tồn kho theo lô",24,PHU)
        chu(1830,1022,"Phan Ngọc Thanh Phương",24,PHU,True,"rm")

    img = draw = None
    tuan = pd.DataFrame({KN: theo_tuan(kn), SM: theo_tuan(sm)})
    a, b = int(tuan[KN].sum()), int(tuan[SM].sum())
    trang(1,doi(a,b,"ngày thiếu nguyên liệu"),
          f"Kinh nghiệm (110% cùng thứ tuần trước) có {a} ngày thiếu. ShelfMate có {b} ngày thiếu trong 89 ngày.")
    chu(1825,304,"Đơn vị  ·  ngày có ít nhất một nguyên liệu thiếu",26,PHU,neo="rm")
    for n in range(8):
        y = 863 - n*65
        draw.line((152,y,1830,y),KE,2)
        chu(120,y,n,25,PHU,neo="rm")
    for i, r in enumerate(tuan.itertuples(index=False)):
        x = 214+i*129
        for j, v in enumerate(r):
            l = x-39 + 43*j
            y = 863-v*65
            if v:
                draw.rounded_rectangle((l,y,l+35,863),5,fill=MAU[j])
                chu(l+17,y-22,v,24,MUC,True,"mm")
            else:
                chu(l+17,840,"0",22,MAU[j],True,"mm")
        chu(x,901,str(i+1),26,PHU,neo="mm")
    chu(987,947,"Tuần theo dõi   •   Tuần 13 chỉ có 5 ngày, từ 26/09 đến 30/09",24,PHU,neo="mm")
    img.save(thu_muc/"01_ngay_thieu.png")

    trang(2,"Chi phí mua và giá trị hàng hết hạn",
          "Tiền mua theo lượng đặt và giá mua. Tiền hủy theo lượng hết hạn và giá của từng lô.")
    for h, (cot, ten) in enumerate([(2,"Tiền mua nguyên liệu"),(1,"Giá trị hàng hủy")]):
        y = 391+h*294
        vals = bang.loc[cot, TEN].astype(float).tolist()
        delta = vals[1]-vals[0]
        chu(90,y,ten,39,MUC,True)
        mota = ("Tăng " if delta>0 else "Giảm " if delta<0 else "Chênh lệch ") + tien(abs(delta))
        if vals[0]:
            mota += ("   ("+f"{delta/vals[0]:+.1%}".replace(".",",")+")")
        chu(1825,y,mota,33,MUC,True,"rm")
        for j,v in enumerate(vals):
            yb = y+86+j*79
            w = int(1310*v/max(max(vals),1))
            if w:
                draw.rounded_rectangle((90,yb-24,90+w,yb+24),7,fill=MAU[j])
            chu(1825,yb,tien(v),37,MUC,True,"rm")
    chu(90,942,"Mỗi nhóm dùng thang đo riêng, bắt đầu từ 0 đồng.",25,PHU)
    img.save(thu_muc/"02_chi_phi.png")

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if cau_hinh.LUU_TRU != "excel":
        raise ValueError("Phiên đo này dùng dữ liệu Excel cục bộ của nhóm. Đặt LUU_TRU=excel.")
    tam = any("BẢN GIẢ" in (a.__doc__ or "") for a in (vong_21h.du_bao, vong_21h.mua_hang))
    nhan = "Bản khung có agent tạm" if tam else "Bản ghép thử"
    print("SHELFMATE  |  PHIẾU 08  |  PHAN NGỌC THANH PHƯƠNG")
    print(nhan, " |  04/07 – 30/09/2022  |  AI_GIA=1  |  Tự duyệt")
    print("Kinh nghiệm đặt 110% nhu cầu cùng thứ tuần trước, nhận sáng hôm sau.")
    bang, ton, sm, kn = chay()
    in_ket_qua(bang, sm)
    THU_MUC.mkdir(parents=True, exist_ok=True)
    luu_ket_qua(bang, ton, THU_MUC)
    ve(bang, sm, kn, THU_MUC, nhan)
    print("Đã xuất mo_phong/ket_qua/Ket_qua_08.xlsx (SoSanh08, TonKho)")
    print("Biểu đồ: 01_ngay_thieu.png và 02_chi_phi.png")


if __name__ == "__main__":
    main()
