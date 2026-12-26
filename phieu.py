"""IN PHIẾU – vẽ PDF và Excel từ số của so_sach.py. Không tính toán nghiệp vụ, không gọi AI.

    dat_hang(ma_don, ma_ncc)   phiếu đặt hàng gửi nhà cung cấp
    nhap_kho(ngay, ma_ncc)     phiếu nhập kho: số trên đơn, số giao thật
    xuat_kho(ngay)             phiếu xuất kho: nguyên liệu dùng làm bánh trong ngày
    bao_cao_tuan(tv)           báo cáo một trang cho chủ quán (tv = kết quả agents/tu_van.py)
    excel(tu, den)             sổ nhập, xuất, tồn, công nợ
    tai_chinh(b)               báo cáo tài chính một trang (b = dong_tien.bao_cao), tai_chinh_excel(b) thêm sổ quỹ
Bố cục theo phiếu nhập kho, xuất kho giấy mà cửa hàng hay dùng. Đây là chứng từ nội bộ, không phải hóa đơn thuế.
"""
from datetime import date, timedelta
from io import BytesIO

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape as esc

import cau_hinh
import don_vi
import luu_tru
import so_sach

ANH = cau_hinh.THU_MUC_GOC / "anh"
LOGO = ANH / "logo.png"
for _ten, _tep in (("Chu", "Regular"), ("Chu-Dam", "Bold"), ("Chu-Nghieng", "Italic")):
    pdfmetrics.registerFont(TTFont(_ten, str(ANH / "chu" / f"LiberationSerif-{_tep}.ttf")))
pdfmetrics.registerFontFamily("Chu", normal="Chu", bold="Chu-Dam", italic="Chu-Nghieng", boldItalic="Chu-Dam")
SOCOLA, CARAMEL, NHAT = colors.HexColor("#4A2C21"), colors.HexColor("#B96F27"), colors.HexColor("#FBF1E4")
RONG = A4[0] - 30 * mm


def _kieu(ten, **k):
    return ParagraphStyle(ten, **{"fontName": "Chu", "fontSize": 11.5, "leading": 16, "textColor": colors.black, **k})


THUONG, GIUA, NHO = _kieu("t"), _kieu("g", alignment=TA_CENTER), _kieu("n", fontSize=9.5, leading=12.5, textColor=colors.HexColor("#5b4a40"))
O_CHU, O_GIUA = _kieu("oc", fontSize=11, leading=13.5), _kieu("og", fontSize=11, leading=13.5, alignment=TA_CENTER)
P = lambda chu, kieu=THUONG: Paragraph(chu, kieu)


# ------------------------------------------------------------------ số và chữ
def so(x, le=2) -> str:
    s = f"{float(x):,.{le}f}".rstrip("0").rstrip(".") if le else f"{float(x):,.0f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


_SO = "không một hai ba bốn năm sáu bảy tám chín".split()


def _ba_so(n: int, du: bool) -> str:
    tram, chuc, dv = n // 100, n // 10 % 10, n % 10
    ra = []
    if tram or du:
        ra += [_SO[tram], "trăm"]
    if chuc > 1:
        ra += [_SO[chuc], "mươi"]
    elif chuc == 1:
        ra.append("mười")
    elif dv and ra:
        ra.append("lẻ")
    if dv:
        ra.append("mốt" if dv == 1 and chuc > 1 else "lăm" if dv == 5 and chuc else _SO[dv])
    return " ".join(ra)


def bang_chu(n) -> str:
    """1.045.000 → 'Một triệu không trăm bốn mươi lăm nghìn đồng'."""
    n = int(round(n))
    if n == 0:
        return "Không đồng"
    if n < 0 or n >= 10 ** 12:
        raise ValueError(n)
    ra = []
    for bac, ten in ((10 ** 9, "tỷ"), (10 ** 6, "triệu"), (10 ** 3, "nghìn"), (1, "")):
        nhom = n // bac % 1000
        if nhom:
            ra.append((_ba_so(nhom, bool(ra)) + " " + ten).strip())
    s = " ".join(ra) + " đồng"
    return s[0].upper() + s[1:]


_ngay_dai = lambda d: f"Ngày {d:%d} tháng {d:%m} năm {d:%Y}"
_cham = lambda n: "." * n


# ------------------------------------------------------------------ khung phiếu dùng chung
def _dau(ten_phieu, ngay, so_phieu):
    cd = so_sach.cai_dat()
    quan = [P(f"<b>{esc(cau_hinh.TEN_QUAN.upper())}</b>", _kieu("q", fontSize=13, leading=17, textColor=SOCOLA)),
            P(f"Địa chỉ: {esc(cd['dia_chi'] or _cham(40))}", NHO), P(f"Điện thoại: {esc(cd['dien_thoai'] or _cham(30))}", NHO)]
    tren = Table([[Image(str(LOGO), 24 * mm, 24 * mm), quan, [P(f"Số: <b>{esc(so_phieu)}</b>", _kieu("s", alignment=2))]]],
                 colWidths=[28 * mm, RONG - 83 * mm, 55 * mm])
    tren.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return [tren, Spacer(1, 5 * mm), P(f"<b>{ten_phieu}</b>", _kieu("tp", fontSize=20, leading=25, alignment=TA_CENTER, textColor=SOCOLA)),
            P(f"<i>{_ngay_dai(ngay)}</i>", GIUA), Spacer(1, 4 * mm)]


def _bang(dau, dong, rong, cong=None, phai=(), gop=(), le=3.5):
    """Bảng kẻ ô kiểu phiếu giấy. gop = [(cột đầu, cột cuối, chữ)] để có hàng tiêu đề hai tầng."""
    o_dau = [P(f"<b>{c}</b>", O_GIUA) for c in dau]
    hang = []
    if gop:
        tren = list(o_dau)
        for a, b, chu in gop:
            tren[a:b + 1] = [P(f"<b>{chu}</b>", O_GIUA)] + [""] * (b - a)
        trong = {c for a, b, _ in gop for c in range(a, b + 1)}
        hang = [tren, [o if i in trong else "" for i, o in enumerate(o_dau)]]
    else:
        hang = [o_dau]
    n_dau = len(hang)
    hang += [[P(str(o).replace(" 1L", "\u00a01L"), O_CHU) if i == 1 else str(o) for i, o in enumerate(d)] for d in dong]
    kieu = [("GRID", (0, 0), (-1, -1), 0.6, colors.black), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("FONT", (0, n_dau), (-1, -1), "Chu", 11),
            ("BACKGROUND", (0, 0), (-1, n_dau - 1), NHAT), ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), le), ("BOTTOMPADDING", (0, 0), (-1, -1), le + 1)]
    kieu += [("ALIGN", (c, n_dau), (c, -1), "RIGHT") for c in phai]
    if gop:
        trong = {c for a, b, _ in gop for c in range(a, b + 1)}
        kieu += [("SPAN", (a, 0), (b, 0)) for a, b, _ in gop] + [("SPAN", (i, 0), (i, 1)) for i in range(len(dau)) if i not in trong]
    if cong:
        hang.append([""] + [P("<b>Cộng</b>", O_GIUA)] + [""] * (len(dau) - 3) + [cong])
        kieu.append(("FONT", (0, len(hang) - 1), (-1, -1), "Chu-Dam", 11))
    t = Table(hang, colWidths=[r * mm for r in rong], repeatRows=n_dau)
    t.setStyle(TableStyle(kieu))
    return t


def _ky(cac, ngay=None):
    cd = so_sach.cai_dat()
    ten = lambda c: esc(cd["nguoi_lap"]) if c == "Người lập phiếu" else ""
    t = Table([[P(f"<b>{c}</b>", GIUA) for c in cac], [P("<i>(Ký, họ tên)</i>", _kieu("k", fontSize=10, alignment=TA_CENTER)) for _ in cac],
               [Spacer(1, 20 * mm) for _ in cac], [P(ten(c), GIUA) for c in cac]], colWidths=[RONG / len(cac)] * len(cac))
    t.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return [Spacer(1, 5 * mm), P(f"<i>{_ngay_dai(ngay)}</i>", _kieu("nk", alignment=2)) if ngay else Spacer(1, 1), Spacer(1, 2 * mm), t]


def _xuat(ten, khoi, dau_cheo="") -> bytes:
    b = BytesIO()

    def trang(c, doc):
        c.saveState()
        if dau_cheo:
            c.setFont("Chu-Dam", 58)
            c.setFillColor(colors.HexColor("#B8324F"), alpha=0.13)
            c.translate(A4[0] / 2, A4[1] / 2)
            c.rotate(35)
            c.drawCentredString(0, 0, dau_cheo)
        c.restoreState()
        c.setFont("Chu-Nghieng", 8.5)
        c.setFillColor(colors.HexColor("#7a685c"))
        c.drawString(15 * mm, 9 * mm, "ShelfMate lập từ sổ của quán. Chứng từ nội bộ, không thay hóa đơn.")
        c.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Trang {doc.page}")
    SimpleDocTemplate(b, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=13 * mm, bottomMargin=16 * mm, title=ten,
                      author=cau_hinh.TEN_QUAN).build(khoi, onFirstPage=trang, onLaterPages=trang)
    return b.getvalue()


# ------------------------------------------------------------------ các phiếu
def dat_hang(don: pd.DataFrame) -> bytes:
    """don: các dòng CÙNG một mã đơn, CÙNG một nhà cung cấp (bảng DonDeXuat)."""
    if don.empty or don["ma_ncc"].nunique() != 1 or don["ma_don"].nunique() != 1:
        raise ValueError("Mỗi phiếu đặt hàng là một đơn của một nhà cung cấp")
    d0 = don.iloc[0]
    n = so_sach.ncc().loc[d0["ma_ncc"]]
    lap, giao = (pd.Timestamp(d0[c]).date() for c in ("ngay_lap", "ngay_giao"))
    duyet = (don["trang_thai"].isin(["da_duyet", "da_gui"])).all()
    tong = int(don["thanh_tien"].sum())
    dong = [[i, esc(r.ten_nl), r.ma_nl, r.don_vi, so(r.so_luong), so(r.don_gia, 0), so(r.thanh_tien, 0)] for i, r in enumerate(don.itertuples(), 1)]
    khoi = _dau("PHIẾU ĐẶT HÀNG", lap, f"PD-{d0['ma_don'][1:]}-{d0['ma_ncc'][-2:]}") + [
        P(f"- Kính gửi: <b>{esc(n['ten'])}</b>"), P(f"- Đề nghị giao tới: {esc(cau_hinh.TEN_QUAN)}, sáng ngày <b>{giao:%d/%m/%Y}</b>"),
        P(f"- Hình thức trả tiền: {'tiền mặt khi nhận hàng' if n['tien_mat'] else 'theo công nợ'}"), Spacer(1, 3 * mm),
        _bang(["STT", "Tên, quy cách hàng hóa", "Mã số", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền"], dong, [14, 60, 17, 16, 21, 24, 28], so(tong, 0), (4, 5, 6)),
        Spacer(1, 3 * mm), P(f"- Tổng số tiền (viết bằng chữ): <i>{bang_chu(tong)}.</i>"),
        P("- Nếu hết hàng, giao thiếu hoặc đổi giá, nhờ báo lại quán trước khi giao."),
        KeepTogether(_ky(["Người đặt hàng", "Nhà cung cấp xác nhận"]))]
    return _xuat(f"Phiếu đặt hàng {d0['ma_don']}", khoi, "" if duyet else "CHƯA DUYỆT")


def nhap_kho(ngay: date, ma_ncc: str) -> bytes:
    d = so_sach.nhap_hang(ngay)
    d = d[(d["ngay"] == ngay) & (d["ma_ncc"] == ma_ncc)]
    if d.empty:
        raise ValueError("Ngày này không có hàng của nhà cung cấp đó")
    don = [m for m in d["ma_don"].unique() if m]
    tong = int(d["thanh_tien"].sum())
    dong = [[i, esc(r.ten_nl), r.ma_nl, r.don_vi, so(r.sl_dat) if r.sl_dat else "–", so(r.sl_giao), so(r.don_gia, 0), so(r.thanh_tien, 0)]
            for i, r in enumerate(d.itertuples(), 1)]
    thieu = [f"{r.ten_nl} thiếu {so(r.sl_dat - r.sl_giao)} {r.don_vi}" for r in d.itertuples() if r.sl_giao < r.sl_dat - 1e-6]
    ghi = "; ".join(thieu) if thieu else ("giao đủ theo đơn" if d["co_hoa_don"].any() else "số thực nhập đang lấy theo đơn, chưa đối chiếu hóa đơn")
    khoi = _dau("PHIẾU NHẬP KHO", ngay, f"PN-{ngay:%Y%m%d}-{ma_ncc[-2:]}") + [
        P(f"- Họ và tên người giao: {_cham(70)}"), P(f"- Đơn vị giao: <b>{esc(so_sach.ncc().at[ma_ncc, 'ten'])}</b>"),
        P(f"- Theo đơn đặt hàng số: {', '.join(don) or _cham(20)}"), P("- Nhập tại kho: Kho nguyên liệu của tiệm"), Spacer(1, 3 * mm),
        _bang(["STT", "Tên, quy cách hàng hóa", "Mã số", "ĐVT", "Theo đơn", "Thực nhập", "Đơn giá", "Thành tiền"], dong,
              [14, 55, 15, 13, 18, 18, 21, 26], so(tong, 0), (4, 5, 6, 7), [(4, 5, "Số lượng")]),
        Spacer(1, 3 * mm), P(f"- Tổng số tiền (viết bằng chữ): <i>{bang_chu(tong)}.</i>"), P(f"- Ghi chú: {esc(ghi)}."),
        KeepTogether(_ky(["Người lập phiếu", "Người giao hàng", "Thủ kho", "Chủ quán"]))]
    return _xuat(f"Phiếu nhập kho {ngay:%d-%m-%Y}", khoi)


def xuat_kho(ngay: date) -> bytes:
    d = so_sach.the_kho(ngay)
    d = d[d["ngay"] == ngay]
    dung, huy = d[d["da_dung"] > 0.005], d[d["huy"] > 0.005]
    if dung.empty and huy.empty:
        raise ValueError("Ngày này không xuất kho món nào")
    dong, tong = [], 0
    for bo, cot, them in ((dung, "da_dung", ""), (huy, "huy", " (hết hạn, bỏ)")):
        for r in bo.itertuples():
            q = float(getattr(r, cot))
            t = round(q * r.don_gia)
            tong += t
            can = float(r.nhu_cau) if cot == "da_dung" else q
            dong.append([len(dong) + 1, esc(r.ten_nl) + them, r.ma_nl, r.don_vi, so(can), so(q), so(r.don_gia, 0), so(t, 0)])
    khoi = _dau("PHIẾU XUẤT KHO", ngay, f"PX-{ngay:%Y%m%d}") + [
        P(f"- Họ và tên người nhận: {_cham(70)}"), P("- Bộ phận: Bếp bánh"), P("- Lý do xuất kho: Xuất nguyên liệu làm bánh trong ngày"),
        P("- Xuất tại kho: Kho nguyên liệu của tiệm"), Spacer(1, 3 * mm),
        _bang(["STT", "Tên, quy cách hàng hóa", "Mã số", "ĐVT", "Yêu cầu", "Thực xuất", "Đơn giá", "Thành tiền"], dong,
              [14, 55, 15, 13, 18, 18, 21, 26], so(tong, 0), (4, 5, 6, 7), [(4, 5, "Số lượng")]),
        Spacer(1, 3 * mm), P(f"- Tổng số tiền (viết bằng chữ): <i>{bang_chu(tong)}.</i>"),
        P("- Ghi chú: lượng dùng tính từ số bánh đã bán nhân công thức."),
        KeepTogether(_ky(["Người lập phiếu", "Người nhận hàng", "Thủ kho", "Chủ quán"]))]
    return _xuat(f"Phiếu xuất kho {ngay:%d-%m-%Y}", khoi)


def bao_cao_tuan(hom_nay: date, tv: dict) -> bytes:
    """Một trang: 7 ngày qua ra sao, tuần tới nên làm gì, lời bao nhiêu, mỗi ngày nướng mấy cái."""
    from agents.tu_van import tien
    dau = max(hom_nay - timedelta(days=6), so_sach.ton_kho.MOC + timedelta(days=1))
    gia = luu_tru.doc_bang("DanhMucMon").set_index("ma_mon")["gia_ban_vnd"]
    b = luu_tru.doc_bang("BanHang")
    n = pd.to_datetime(b["ngay"]).dt.date
    b = b[(n > hom_nay - timedelta(days=7)) & (n <= hom_nay)]
    ban_dt = float((b["so_luong"] * b["ma_mon"].map(gia)).sum())
    mua, bo, hut = 0, 0, 0
    if hom_nay >= dau:
        nh, tk = so_sach.nhap_hang(hom_nay), so_sach.the_kho(hom_nay)
        tk = tk[tk["ngay"] >= dau]
        mua, bo, hut = int(nh[nh["ngay"] >= dau]["thanh_tien"].sum()), float((tk["huy"] * tk["don_gia"]).sum()), int((tk["thieu"] > 1e-6).sum())
    no = float(so_sach.cong_no(hom_nay)["no"].sum())

    def o(cac):
        t = Table([[P(c, _kieu("on", fontSize=9.5, alignment=TA_CENTER, textColor=colors.HexColor("#5b4a40"))) for c, _ in cac],
                   [P(f"<b>{v}</b>", _kieu("ov", fontSize=14, leading=17, alignment=TA_CENTER, textColor=SOCOLA)) for _, v in cac]], colWidths=[RONG / len(cac)] * len(cac))
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, CARAMEL), ("INNERGRID", (0, 0), (-1, -1), 0, colors.white), ("BACKGROUND", (0, 0), (-1, -1), NHAT),
                               ("TOPPADDING", (0, 0), (-1, 0), 5), ("BOTTOMPADDING", (0, 1), (-1, 1), 7)]))
        return t
    muc = lambda c: P(f"<b>{c}</b>", _kieu("m", fontSize=13.5, leading=18, spaceBefore=6, spaceAfter=3, textColor=CARAMEL))
    ngay = list(tv["me"].columns)
    me = [[i, esc(tv["mon"].at[m, "ten"])] + [so(v, 0) for v in tv["me"].loc[m]] + [so(tv["me"].loc[m].sum(), 0)] for i, m in enumerate(tv["me"].index, 1)]
    tong = tv["me"].sum()
    bang_me = _bang(["STT", "Món"] + [f"{'T' + str(d.weekday() + 2) if d.weekday() < 6 else 'CN'} {d:%d/%m}" for d in ngay] + ["Cả tuần"], me + [["", "<b>Cộng</b>"] + [so(v, 0) for v in tong] + [so(tong.sum(), 0)]],
                    [14, 51] + [14.2] * 7 + [16], None, tuple(range(2, 10)), le=1.2)
    khoi = _dau("BÁO CÁO TUẦN", hom_nay, f"BC-{hom_nay:%Y%m%d}") + [
        muc("7 ngày qua"), o([("Bán được", f"{so(b['so_luong'].sum(), 0)} cái"), ("Doanh thu", tien(ban_dt)), ("Mua nguyên liệu", tien(mua)), ("Còn nợ nhà cung cấp", tien(no))]),
        Spacer(1, 1.5 * mm), P(f"Hụt nguyên liệu {hut} lượt, hàng hết hạn phải bỏ {tien(bo)}.", NHO),
        muc(f"Tuần tới, {tv['tu']:%d/%m} đến {tv['den']:%d/%m}: nên làm gì")]
    khoi += [P(f"<b>{i}. {esc(k['viec'])}.</b> {esc(k['vi_sao'])}", _kieu("kh", fontSize=11, leading=14.5, spaceAfter=3)) for i, k in enumerate(tv["khuyen"], 1)]
    khoi += [muc("Tiền dự kiến tuần tới"),
             o([("Doanh thu", tien(tv["doanh_thu"])), ("Nguyên liệu", tien(tv["nguyen_lieu"])), ("Chi phí cố định", tien(tv["co_dinh"])), ("Lợi nhuận", tien(tv["loi_nhuan"]))]),
             Spacer(1, 1.5 * mm),
             P(f"Lợi nhuận có thể từ {tien(tv['loi_thap'])} tới {tien(tv['loi_cao'])}. Chưa trừ thuế và bao bì. "
               + ("" if tv["chi_phi_da_nhap"] else "Chi phí cố định đang là mức giả định, chủ quán chưa nhập."), NHO),
             muc("Mỗi ngày nướng mấy cái"), bang_me]
    return _xuat(f"Báo cáo tuần {hom_nay:%d-%m-%Y}", khoi)


def _to_sheet(w, sheet: str, df: pd.DataFrame, tieu_de: str, dong_phu: str, cong=()):
    """Ghi một bảng ra một sheet: tiêu đề, cột đủ rộng, số có dấu chấm nghìn, dòng cộng."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    df.to_excel(w, sheet_name=sheet, index=False, startrow=3)
    ws = w.sheets[sheet]
    ws["A1"], ws["A2"] = f"{cau_hinh.TEN_QUAN.upper()} – {tieu_de}", dong_phu
    ws["A1"].font, ws["A2"].font = Font(bold=True, size=14, color="4A2C21"), Font(italic=True)
    vien = Border(*[Side(style="thin", color="D9C7B2")] * 4)
    cuoi = 4 + len(df)
    for j, cot in enumerate(df.columns, 1):
        chu = get_column_letter(j)
        o = ws.cell(4, j)
        o.font, o.fill, o.border, o.alignment = Font(bold=True), PatternFill("solid", fgColor="F6DCC4"), vien, Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[chu].width = max(12, min(34, max([len(str(cot))] + [len(str(v)) for v in df[cot].head(200)]) + 2))
        la_so, la_tien = pd.api.types.is_numeric_dtype(df[cot]), cot in ("Số tiền", "Thu vào", "Chi ra", "Còn lại", "Đơn giá", "Thành tiền", "Giá trị tồn", "Đã mua", "Đã trả", "Còn nợ")
        for i in range(5, cuoi + 1):
            ws.cell(i, j).border = vien
            if la_so:
                ws.cell(i, j).number_format = "#,##0" if la_tien else "#,##0.##"
            elif cot == "Ngày":
                ws.cell(i, j).number_format = "dd/mm/yyyy"
        if cot in cong and len(df):
            t = ws.cell(cuoi + 1, j, f"=SUM({chu}5:{chu}{cuoi})")
            t.font, t.number_format, t.border = Font(bold=True), "#,##0", vien
    if cong and len(df):
        ws.cell(cuoi + 1, 1, "Cộng").font = Font(bold=True)
    ws.freeze_panes = "A5"
    ws.row_dimensions[4].height = 30


def excel_kho(kho: pd.DataFrame, hom_nay: date) -> bytes:
    """Kho đang có: mỗi món một dòng. kho lấy từ trang_chu_quan.kho_hom_nay nên khớp số trên web."""
    chu = {"het": "Sắp hết", "hu": "Sắp hư", "on": "Ổn"}
    k = kho.sort_values("ma_nl")
    d = pd.DataFrame({"Mã": k["ma_nl"], "Tên hàng": k["ten_nl"], "ĐVT": k["don_vi_mua"], "Đang còn": k["ton"].astype(float).round(2),
                      "Đếm trong kho": [don_vi.luong(r.ton, r.don_vi_mua, r.ten_nl, True) for r in k.itertuples()],
                      "Đủ dùng (ngày)": k["du_ngay"].astype(float).round(1), "Sẽ hết hạn trước khi dùng": k["sap_hu"].astype(float).round(2),
                      "Đang chờ giao": pd.to_numeric(k["dang_ve"], errors="coerce").fillna(0).round(2), "Tình trạng": k["tinh_trang"].map(chu)})
    b = BytesIO()
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        _to_sheet(w, "Kho hiện tại", d, "KHO HIỆN TẠI", f"Tồn cuối ngày {hom_nay:%d/%m/%Y}")
    return b.getvalue()


def excel(tu: date, den: date) -> bytes:
    """Sổ nhập, xuất, tồn trong khoảng ngày + công nợ tới ngày cuối. Mỗi sheet có tiêu đề, cột đủ rộng, số có dấu chấm nghìn."""
    n, tk = so_sach.nhap_hang(den), so_sach.the_kho(den)
    ten = so_sach.ncc()["ten"]
    n = n[n["ngay"] >= tu]
    k = tk[tk["ngay"] >= tu]
    nhap = pd.DataFrame({"Ngày": n["ngay"], "Nhà cung cấp": n["ma_ncc"].map(ten), "Số đơn": n["ma_don"], "Mã": n["ma_nl"], "Tên hàng": n["ten_nl"], "ĐVT": n["don_vi"],
                         "Theo đơn": n["sl_dat"], "Thực nhập": n["sl_giao"], "Đơn giá": n["don_gia"], "Thành tiền": n["thanh_tien"]})
    x = k[(k["da_dung"] > 0) | (k["huy"] > 0)]
    xuat = pd.DataFrame({"Ngày": x["ngay"], "Mã": x["ma_nl"], "Tên hàng": x["ten_nl"], "ĐVT": x["don_vi"], "Dùng làm bánh": x["da_dung"], "Hết hạn phải bỏ": x["huy"],
                         "Đơn giá": x["don_gia"], "Thành tiền": ((x["da_dung"] + x["huy"]) * x["don_gia"]).round()})
    ton = []
    for m, g in k.groupby("ma_nl", sort=False):
        dau = g.iloc[0]
        cuoi = float(g["ton_hien_tai"].iloc[-1])
        ton_dau = cuoi - g["nhap"].sum() + g["da_dung"].sum() + g["huy"].sum() - g["dieu_chinh"].sum()
        ton.append([m, dau["ten_nl"], dau["don_vi"], ton_dau, g["nhap"].sum(), g["da_dung"].sum(), g["huy"].sum(), g["dieu_chinh"].sum(), cuoi, dau["don_gia"], round(cuoi * dau["don_gia"])])
    ton = pd.DataFrame(ton, columns=["Mã", "Tên hàng", "ĐVT", "Tồn đầu", "Nhập", "Dùng", "Bỏ", "Kiểm kho lệch", "Tồn cuối", "Đơn giá", "Giá trị tồn"])
    c = so_sach.cong_no(den)
    no = pd.DataFrame({"Nhà cung cấp": c["ten"], "Đã mua": c["mua"], "Đã trả": c["tra"], "Còn nợ": c["no"]})
    b = BytesIO()
    ky = f"Từ {tu:%d/%m/%Y} đến {den:%d/%m/%Y}"
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        for sheet, df, tieu_de, cong in (("Nhập kho", nhap, "SỔ NHẬP KHO", ["Thành tiền"]), ("Xuất kho", xuat, "SỔ XUẤT KHO", ["Thành tiền"]),
                                         ("Tồn kho", ton, "BẢNG NHẬP XUẤT TỒN", ["Giá trị tồn"]), ("Công nợ", no, "CÔNG NỢ NHÀ CUNG CẤP", ["Đã mua", "Đã trả", "Còn nợ"])):
            _to_sheet(w, sheet, df, tieu_de, ky if sheet != "Công nợ" else f"Tới hết ngày {den:%d/%m/%Y}", cong)
    return b.getvalue()


# ------------------------------------------------------------------ báo cáo tài chính
def _muc_tai_chinh(b: dict) -> list:
    """[(tên bảng, [(kiểu, nội dung, số tiền)])]. kiểu: 1 = dòng thường, 2 = dòng tổng. PDF và Excel cùng đọc từ đây."""
    x, t, s = b["lai_lo"], b["tien"], b["tai_san"]
    lai_lo = [(1, "Doanh thu bán bánh", x["doanh_thu"]), (1, "Nguyên liệu đã dùng", -x["nguyen_lieu"]), (1, "Hàng hết hạn phải bỏ", -x["huy"]), (1, "Kiểm kho lệch", -x["lech"]),
              (2, "Lãi gộp", x["lai_gop"]), (1, "Lương nhân viên", -x["luong"]), (1, "Thuê mặt bằng", -x["thue"]), (1, "Điện, nước, khác", -x["dien_khac"]),
              (1, "Chi khác", -x["chi_khac"]), (1, "Thu khác", x["thu_khac"]), (2, "Lời trước thuế" if x["loi"] >= 0 else "Lỗ", x["loi"])]
    tien = [(2, "Quỹ đầu kỳ", t["dau"]), (1, "Thu tiền bán bánh", t["ban"]), (1, "Trả nhà cung cấp", -t["ncc"]), (1, "Trả lương", -t["luong"]), (1, "Trả tiền thuê", -t["thue"]),
            (1, "Trả điện, nước, khác", -t["dien_khac"]), (1, "Chi khác", -t["chi_khac"]), (1, "Thu khác", t["thu_khac"]), (1, "Chủ quán bỏ thêm vốn", t["gop_von"]),
            (1, "Chủ quán rút về", -t["rut_von"]), (2, "Quỹ cuối kỳ", t["cuoi"])]
    co = [(1, "Tiền mặt", s["tien_mat"]), (1, "Tiền trong ngân hàng", s["ngan_hang"]), (1, "Nguyên liệu trong kho", s["hang"]), (1, "Chi phí đã trả trước", s["tra_truoc"]), (2, "Quán đang có", s["tai_san"]),
          (1, "Nợ nhà cung cấp", s["no_ncc"]), (1, "Thuê, lương, điện chưa trả", s["chua_tra"]), (1, "Vốn ban đầu, gồm hàng có sẵn", s["von_dau"]),
          (1, "Vốn bỏ thêm trừ phần rút", s["gop_von"] - s["rut_von"]), (1, "Lời cộng dồn từ ngày đầu" if s["loi"] >= 0 else "Lỗ cộng dồn từ ngày đầu", s["loi"]), (2, "Nợ và vốn", s["nguon_von"])]
    bo = {"Kiểm kho lệch", "Chi khác", "Thu khác", "Chủ quán bỏ thêm vốn", "Chủ quán rút về", "Chi phí đã trả trước", "Vốn bỏ thêm trừ phần rút", "Hàng hết hạn phải bỏ"}
    return [(ten, [d for d in ds if d[0] == 2 or d[1] not in bo or abs(d[2]) >= 1]) for ten, ds in
            (("1. Lời hay lỗ", lai_lo), ("2. Tiền vào, tiền ra", tien), (f"3. Tài sản và nợ, cuối ngày {b['den']:%d/%m/%Y}", co))]


def _ghi_chu_tai_chinh(b: dict) -> list:
    ra = ["Báo cáo quản trị nội bộ, không dùng để nộp thuế. Chưa tính thuế, khấu hao máy móc và các khoản quán chưa ghi vào sổ, ví dụ bao bì.",
          "Lời lỗ tính theo nguyên liệu đã dùng; tiền vào ra tính theo ngày thật sự thu, trả. Vì vậy hai số khác nhau là bình thường."]
    if b["gia_dinh"]:
        ra.append("Số giả định, chủ quán chưa nhập: " + "; ".join(b["gia_dinh"]) + ".")
    return ra


def tai_chinh(b: dict) -> bytes:
    """Một trang: lời lỗ, dòng tiền, tài sản và nợ. b = dong_tien.bao_cao(tu, den)."""
    khoi = _dau("BÁO CÁO TÀI CHÍNH", b["den"], f"TC-{b['tu']:%Y%m%d}-{b['den']:%Y%m%d}")
    khoi[-2] = (P(f"<i>Từ {b['tu']:%d/%m/%Y} đến {b['den']:%d/%m/%Y} · Đơn vị: đồng</i>", GIUA))
    for ten, ds in _muc_tai_chinh(b):
        t = Table([[P(f"<b>{esc(c)}</b>" if k == 2 else esc(c), _kieu("tc", fontSize=10.5, leading=12)), so(round(v), 0)] for k, c, v in ds], colWidths=[RONG - 45 * mm, 45 * mm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9b7a4")), ("FONT", (0, 0), (-1, -1), "Chu", 10.5), ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("TOPPADDING", (0, 0), (-1, -1), 0.8), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
                              + [x for i, (k, _, _) in enumerate(ds) if k == 2 for x in (("FONT", (1, i), (1, i), "Chu-Dam", 10.5), ("BACKGROUND", (0, i), (-1, i), NHAT))]))
        khoi += [P(f"<b>{esc(ten)}</b>", _kieu("tct", fontSize=12.5, leading=15, spaceBefore=5, spaceAfter=2, textColor=CARAMEL)), t]
    khoi += [Spacer(1, 3 * mm)] + [P(f"- {esc(c)}", NHO) for c in _ghi_chu_tai_chinh(b)]
    return _xuat(f"Báo cáo tài chính {b['tu']:%d-%m-%Y} đến {b['den']:%d-%m-%Y}", khoi)


def tai_chinh_excel(b: dict) -> bytes:
    """Ba bảng của báo cáo + sổ chi tiết từng quỹ, để người làm sổ sách dùng tiếp."""
    from dong_tien import QUY
    ky, r = f"Từ {b['tu']:%d/%m/%Y} đến {b['den']:%d/%m/%Y}. Đơn vị: đồng", BytesIO()
    with pd.ExcelWriter(r, engine="openpyxl") as w:
        for sheet, (ten, ds) in zip(("Lời lỗ", "Dòng tiền", "Tài sản và nợ"), _muc_tai_chinh(b)):
            _to_sheet(w, sheet, pd.DataFrame({"Khoản mục": [c for _, c, _ in ds], "Số tiền": [round(v) for _, _, v in ds]}), ten[3:].upper(), ky)
            w.sheets[sheet].column_dimensions["A"].width = 40
        for q, ten in QUY.items():
            s = b["so_quy"][b["so_quy"]["quy"] == q]
            d = pd.DataFrame({"Ngày": [b["tu"], *s["ngay"]], "Diễn giải": ["Đầu kỳ", *s["dien_giai"]], "Thu vào": [0, *s["thu"].round()], "Chi ra": [0, *s["chi"].round()]})
            d["Còn lại"] = (b["quy_dau"][q] + (d["Thu vào"] - d["Chi ra"]).cumsum()).round()
            _to_sheet(w, f"Sổ {ten.lower()}", d, f"SỔ CHI TIẾT {ten.upper()}", ky, ["Thu vào", "Chi ra"])
        _to_sheet(w, "Ghi chú", pd.DataFrame({"Ghi chú": _ghi_chu_tai_chinh(b)}), "ĐỌC TRƯỚC KHI DÙNG", ky)
        w.sheets["Ghi chú"].column_dimensions["A"].width = 120
    return r.getvalue()
