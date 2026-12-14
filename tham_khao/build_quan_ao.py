"""Dung bo du lieu 'quan ao' Tiem banh May cho du an NhapDu.
Nguon lich su ban: French Bakery Daily Sales (Kaggle, matthieugimbert) - du lieu that, Viet hoa ten mon.
Cac bang con lai la GIA DINH, ghi ro trong sheet BangGiaDinh.
"""
import random, os, zipfile
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

random.seed(7); np.random.seed(7)
OUT = "out"; os.makedirs(f"{OUT}/HoaDon_Test", exist_ok=True)

# ---------- 1. Danh muc mon (Viet hoa) ----------
mon = pd.DataFrame([
    ("M01", "Bánh mì truyền thống", "TRADITIONAL BAGUETTE", 15000, "Bánh mì"),
    ("M02", "Croissant bơ", "CROISSANT", 25000, "Bánh ngọt"),
    ("M03", "Bánh sừng bò sô-cô-la", "PAIN AU CHOCOLAT", 28000, "Bánh ngọt"),
    ("M04", "Bánh mì tròn 400g", "BOULE 400G", 25000, "Bánh mì"),
    ("M05", "Bánh mì baguette nhỏ", "BANETTE", 14000, "Bánh mì"),
    ("M06", "Bánh mì dài", "BAGUETTE", 15000, "Bánh mì"),
    ("M07", "Bánh mì ngũ cốc", "CEREAL BAGUETTE", 22000, "Bánh mì"),
    ("M08", "Bánh mì đặc biệt", "SPECIAL BREAD", 30000, "Bánh mì"),
    ("M09", "Combo bánh mì kẹp chả lụa", "FORMULE SANDWICH", 45000, "Combo"),
    ("M10", "Bánh tart trái cây", "TARTELETTE", 20000, "Bánh ngọt"),
], columns=["ma_mon", "ten_mon", "ten_goc_kaggle", "gia_ban_vnd", "nhom"])

# ---------- 2. Lich su ban ----------
raw = pd.read_csv("bakery.csv")
raw["date"] = pd.to_datetime(raw["date"])
raw = raw[raw["Quantity"] > 0]
map_goc = dict(zip(mon.ten_goc_kaggle, mon.ma_mon))
raw = raw[raw["article"].isin(map_goc)]
daily = raw.groupby(["date", "article"])["Quantity"].sum().unstack(fill_value=0)
open_days = set(daily.index)
all_days = pd.date_range(daily.index.min(), daily.index.max())
daily = daily.reindex(all_days, fill_value=0)
ban = daily.stack().rename("so_luong").reset_index()
ban.columns = ["ngay", "ten_goc", "so_luong"]
ban["ma_mon"] = ban["ten_goc"].map(map_goc)
ban = ban.merge(mon[["ma_mon", "ten_mon"]], on="ma_mon")
thu = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
ban["thu"] = ban["ngay"].dt.dayofweek.map(lambda i: thu[i])
ban["dong_cua"] = (~ban["ngay"].isin(open_days)).astype(int)
ban["so_luong"] = ban["so_luong"].astype(int)
ban = ban.sort_values(["ngay", "ma_mon"])[["ngay", "thu", "ma_mon", "ten_mon", "so_luong", "dong_cua"]]
ban["ngay"] = ban["ngay"].dt.date

# ---------- 3. Nguyen lieu ----------
nl = pd.DataFrame([
    ("NL01", "Bột mì số 11", "kg", "g", 1000, 180, "Bảo quản khô"),
    ("NL02", "Bơ lạt", "kg", "g", 1000, 30, "Ngăn mát"),
    ("NL03", "Men nở khô (gói 500g)", "gói", "g", 500, 365, "Bảo quản khô"),
    ("NL04", "Đường cát trắng", "kg", "g", 1000, 365, "Bảo quản khô"),
    ("NL05", "Muối", "kg", "g", 1000, 720, "Bảo quản khô"),
    ("NL06", "Trứng gà", "quả", "quả", 1, 21, "Nhiệt độ phòng mát"),
    ("NL07", "Sữa tươi không đường (hộp 1L)", "hộp", "ml", 1000, 7, "Ngăn mát"),
    ("NL08", "Sô-cô-la thanh", "kg", "g", 1000, 180, "Nơi khô mát"),
    ("NL09", "Hạt ngũ cốc trộn", "kg", "g", 1000, 120, "Bảo quản khô"),
    ("NL10", "Chả lụa", "kg", "g", 1000, 5, "Ngăn mát"),
    ("NL11", "Trái cây tươi (dâu, kiwi)", "kg", "g", 1000, 3, "Ngăn mát"),
], columns=["ma_nl", "ten_nl", "don_vi_mua", "don_vi_dinh_luong", "quy_doi_1_don_vi_mua", "han_dung_ngay", "bao_quan"])

# ---------- 4. Dinh luong (tren 1 mon) ----------
dl_raw = {
    "M01": {"NL01": 80, "NL03": 1.5, "NL05": 1.6, "NL04": 1},
    "M02": {"NL01": 50, "NL02": 25, "NL03": 1, "NL04": 6, "NL05": 1, "NL06": 0.1, "NL07": 15},
    "M03": {"NL01": 50, "NL02": 25, "NL03": 1, "NL04": 6, "NL05": 1, "NL07": 15, "NL08": 10},
    "M04": {"NL01": 250, "NL03": 4, "NL05": 5, "NL04": 2},
    "M05": {"NL01": 90, "NL03": 1.8, "NL05": 1.8, "NL04": 1},
    "M06": {"NL01": 120, "NL03": 2.4, "NL05": 2.4, "NL04": 1.5},
    "M07": {"NL01": 90, "NL09": 20, "NL03": 1.8, "NL05": 1.8},
    "M08": {"NL01": 150, "NL02": 10, "NL09": 15, "NL03": 3, "NL05": 3, "NL04": 5},
    "M09": {"NL01": 80, "NL03": 1.5, "NL05": 1.6, "NL10": 40},
    "M10": {"NL01": 40, "NL02": 20, "NL04": 15, "NL06": 0.5, "NL07": 40, "NL11": 30},
}
rows = []
for m, d in dl_raw.items():
    for k, v in d.items():
        r = nl.set_index("ma_nl").loc[k]
        rows.append((m, mon.set_index("ma_mon").loc[m, "ten_mon"], k, r["ten_nl"], v, r["don_vi_dinh_luong"]))
dinhluong = pd.DataFrame(rows, columns=["ma_mon", "ten_mon", "ma_nl", "ten_nl", "luong_tren_1_mon", "don_vi"])

# ---------- 5. Nha cung cap + bang gia ----------
ncc = pd.DataFrame([
    ("NCC01", "Phú Hưng (tên giả)", "Bột, đường, muối, men, ngũ cốc", 1, 500000, "Thứ 2–Thứ 7", "Khách quen: chiết khấu 5% trên hóa đơn", "@ncc_phuhung_demo"),
    ("NCC02", "Bơ Sữa Minh Anh (tên giả)", "Bơ, sữa, trứng, sô-cô-la", 1, 300000, "Hằng ngày", "", "@ncc_minhanh_demo"),
    ("NCC03", "Tổng hợp Đại Phát (tên giả)", "Gần đủ mọi nguyên liệu, giá cao hơn", 2, 0, "Hằng ngày", "Dùng làm phương án dự phòng", "@ncc_daiphat_demo"),
    ("NCC04", "Mối chợ Cô Ba (tên giả)", "Chả lụa, trái cây tươi", 0, 0, "Sáng sớm hằng ngày", "Mua tiền mặt", "@ncc_coba_demo"),
], columns=["ma_ncc", "ten_ncc", "mat_hang", "thoi_gian_giao_ngay", "don_toi_thieu_vnd", "lich_giao", "uu_dai_rieng", "telegram_demo"])

gia = [
    ("NCC01", "NL01", 21000, 25), ("NCC01", "NL03", 75000, 1), ("NCC01", "NL04", 22000, 5),
    ("NCC01", "NL05", 8000, 1), ("NCC01", "NL09", 85000, 1),
    ("NCC02", "NL02", 210000, 1), ("NCC02", "NL06", 3200, 30), ("NCC02", "NL07", 32000, 12), ("NCC02", "NL08", 190000, 1),
    ("NCC03", "NL01", 24000, 1), ("NCC03", "NL02", 225000, 1), ("NCC03", "NL03", 82000, 1), ("NCC03", "NL04", 24000, 1),
    ("NCC03", "NL07", 34500, 1), ("NCC03", "NL08", 205000, 1), ("NCC03", "NL09", 92000, 1), ("NCC03", "NL06", 3500, 10),
    ("NCC04", "NL10", 220000, 1), ("NCC04", "NL11", 120000, 1),
]
banggia = pd.DataFrame(gia, columns=["ma_ncc", "ma_nl", "don_gia_vnd", "so_luong_dat_toi_thieu"])
banggia = banggia.merge(nl[["ma_nl", "ten_nl", "don_vi_mua"]], on="ma_nl").merge(ncc[["ma_ncc", "ten_ncc"]], on="ma_ncc")
banggia["nguon"] = "Giá tham khảo do nhóm giả định – Bạn 8 tra lại trên web và dán link"
banggia = banggia[["ma_ncc", "ten_ncc", "ma_nl", "ten_nl", "don_vi_mua", "don_gia_vnd", "so_luong_dat_toi_thieu", "nguon"]]

# ---------- 6. Ton kho ban dau: cuoi ngay 3/7/2022, truoc ngay dau tien cua 13 tuan thi ----------
MOC_TON = pd.Timestamp("2022-07-03")
bh = ban.assign(ngay_ts=pd.to_datetime(ban["ngay"]))
recent = bh[(bh["dong_cua"] == 0) & (bh["ngay_ts"] > MOC_TON - pd.Timedelta(days=28)) & (bh["ngay_ts"] <= MOC_TON)]
avg = recent.groupby("ma_mon")["so_luong"].mean()
use = dinhluong.assign(tb=dinhluong["ma_mon"].map(avg)).assign(dung=lambda d: d["luong_tren_1_mon"] * d["tb"]).groupby("ma_nl")["dung"].sum()
ton = nl[["ma_nl", "ten_nl", "don_vi_mua", "quy_doi_1_don_vi_mua"]].copy()
ton["dung_tb_ngay_theo_don_vi_mua"] = ton["ma_nl"].map(use) / ton["quy_doi_1_don_vi_mua"]
ton["ton_hien_tai"] = (ton["dung_tb_ngay_theo_don_vi_mua"] * np.random.uniform(1.2, 3.0, len(ton))).round(1)
ton["dang_ve"] = 0
ton["ngay_kiem"] = "2022-07-03 (cuối ngày)"
ton["dung_tb_ngay_theo_don_vi_mua"] = ton["dung_tb_ngay_theo_don_vi_mua"].round(2)
ton = ton.drop(columns="quy_doi_1_don_vi_mua")

# ---------- 7. Kich ban nha cung cap ----------
kb = pd.DataFrame([
    (1, "NCC01", "Ok chị, sáng mai 7h em giao nha", "xac_nhan", "Chuyển đơn sang 'đang về', ghi ngày giao dự kiến"),
    (2, "NCC02", "Bơ lạt hết rồi chị ơi, tuần sau mới có hàng", "het_hang", "Mua hàng tìm NCC khác (Đại Phát) → Kiểm soát → hỏi chủ quán duyệt lại"),
    (3, "NCC02", "Sữa tươi lên 34k/hộp rồi nha chị, nhà máy tăng giá", "tang_gia", "Báo chủ quán mức tăng %, so với NCC dự phòng, chờ quyết"),
    (4, "NCC01", "Mai xe em hư, mốt mới giao được chị ơi", "giao_tre", "Tính kho có cầm cự thêm 1 ngày không; không đủ thì đổi NCC"),
    (5, "NCC01", "Bột chỉ còn 20kg thôi, chị lấy 20 được không", "het_hang", "Nhận 20kg, phần thiếu đặt NCC khác, báo chủ quán"),
    (6, "NCC01", "Đơn dưới 500k em không giao được nha chị", "duoi_toi_thieu", "Gom thêm hàng cần trong 3 ngày tới hoặc chuyển sang NCC không có mức tối thiểu"),
    (7, "NCC01", "Chị đặt 33kg hả, em bán nguyên bao 25kg thôi, lấy 2 bao nha", "doi_quy_cach", "Làm tròn lên 50kg, kiểm hạn dùng và kho chứa, hỏi chủ quán"),
    (8, "NCC02", "Ok chị, mà tháng này chị chuyển khoản trước giúp em nha", "xac_nhan", "Xác nhận đơn + ghi chú điều kiện thanh toán, báo chủ quán"),
    (9, "NCC02", "Tuần này bơ mua 5kg tặng 1kg nha chị", "uu_dai", "Mua hàng cân nhắc; không tăng quá số dùng được trước hạn dùng"),
    (10, "NCC03", "(không trả lời sau 2 tiếng)", "khong_tra_loi", "Nhắc lại 1 lần; vẫn im thì báo chủ quán và gợi ý NCC khác"),
], columns=["stt", "ma_ncc", "tin_nhan_ncc", "phan_loai_dung", "hanh_dong_mong_doi"])

# ---------- 8. Hoa don test (anh) + dap an ----------
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONTI = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Oblique.ttf"
gia_idx = banggia.set_index(["ma_ncc", "ma_nl"])
styles = ["sach", "nghieng", "mo", "toi", "nghieng_mo", "viet_nghieng", "sach", "toi_nghieng"]
loai = ["HÓA ĐƠN BÁN HÀNG", "PHIẾU GIAO HÀNG"]
test_rows = []
for i, style in enumerate(styles, 1):
    ma_ncc = ["NCC01", "NCC02", "NCC03", "NCC04"][i % 4]
    items = banggia[banggia.ma_ncc == ma_ncc].sample(frac=1, random_state=i).head(random.randint(2, 4))
    W, H = 900, 1150
    img = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONTI if style == "viet_nghieng" else FONT, 24)
    fb = ImageFont.truetype(FONTB, 30)
    title = loai[i % 2]
    d.text((W // 2, 60), title, font=fb, fill=(20, 20, 20), anchor="mm")
    d.text((60, 110), f"Nhà cung cấp: {ncc.set_index('ma_ncc').loc[ma_ncc, 'ten_ncc'].replace(' (tên giả)', '')}", font=f, fill=(30, 30, 30))
    d.text((60, 150), "Khách hàng: Tiệm bánh Mây", font=f, fill=(30, 30, 30))
    ngay = f"{random.randint(1, 28):02d}/12/2026"
    d.text((60, 190), f"Ngày: {ngay}     Số: HD{1000 + i}", font=f, fill=(30, 30, 30))
    y = 260
    d.line((50, y - 10, W - 50, y - 10), fill=(60, 60, 60), width=2)
    for x, h in [(60, "Tên hàng"), (460, "SL"), (560, "ĐVT"), (650, "Đơn giá"), (780, "T.Tiền")]:
        d.text((x, y), h, font=f, fill=(0, 0, 0))
    y += 45
    d.line((50, y - 8, W - 50, y - 8), fill=(120, 120, 120), width=1)
    tong = 0
    for k, (_, r) in enumerate(items.iterrows(), 1):
        if r["ma_nl"] == "NL01": sl = random.choice([25, 50])
        elif r["don_vi_mua"] == "quả": sl = random.choice([30, 60, 90])
        elif r["don_vi_mua"] == "hộp": sl = random.choice([12, 24])
        elif r["don_vi_mua"] == "gói": sl = random.choice([1, 2])
        else: sl = random.choice([1, 2, 3, 5])
        tt = sl * int(r["don_gia_vnd"]); tong += tt
        ten = r["ten_nl"].split(" (")[0]
        d.text((60, y), ten, font=f, fill=(15, 15, 15))
        d.text((460, y), str(sl), font=f, fill=(15, 15, 15))
        d.text((560, y), r["don_vi_mua"], font=f, fill=(15, 15, 15))
        d.text((650, y), f"{int(r['don_gia_vnd']):,}".replace(",", "."), font=f, fill=(15, 15, 15))
        d.text((780, y), f"{tt // 1000:,}k".replace(",", "."), font=f, fill=(15, 15, 15))
        test_rows.append((f"hd{i:02d}.jpg", title, ngay, k, r["ma_nl"], ten, sl, r["don_vi_mua"], int(r["don_gia_vnd"]), tt, style))
        y += 50
    d.line((50, y, W - 50, y), fill=(60, 60, 60), width=2)
    d.text((560, y + 20), f"TỔNG: {tong:,} đ".replace(",", "."), font=fb, fill=(0, 0, 0))
    d.text((60, y + 90), "Người giao                    Người nhận", font=f, fill=(60, 60, 60))
    # bien dang cho giong anh chup dien thoai
    if "nghieng" in style:
        img = img.rotate(random.uniform(-7, 7), expand=True, fillcolor=(90, 90, 90))
    if "mo" in style:
        img = img.filter(ImageFilter.GaussianBlur(1.6))
    if "toi" in style:
        img = ImageEnhance.Brightness(img).enhance(0.62)
        img = ImageEnhance.Contrast(img).enhance(0.75)
    arr = np.array(img).astype(np.int16)
    arr = np.clip(arr + np.random.normal(0, 6, arr.shape), 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(f"{OUT}/HoaDon_Test/hd{i:02d}.jpg", quality=82)
botest = pd.DataFrame(test_rows, columns=["anh", "loai_chung_tu", "ngay", "dong", "ma_nl", "ten_hang_tren_anh", "so_luong", "don_vi", "don_gia_vnd", "thanh_tien_vnd", "kieu_anh"])

# ---------- 9. Bang gia dinh ----------
giadinh = pd.DataFrame([
    ("Lịch sử bán", "Dữ liệu THẬT của một tiệm bánh ở Pháp (Kaggle French Bakery Daily Sales, 1/2021–9/2022), chỉ đổi tên món sang tiếng Việt", "Mùa vụ và ngày lễ theo Pháp, không theo Việt Nam; khi có quán thật thì thay bằng dữ liệu quán"),
    ("Số lượng bán", "Giữ nguyên số gốc", "Quán Việt nhỏ có thể bán ít hơn; mô hình vẫn dùng được, chỉ đổi quy mô"),
    ("Giá bán món", "Giá tham khảo tiệm bánh nhỏ ở TP.HCM, nhóm tự đặt", "Ảnh hưởng con số 'tiền tiết kiệm'; Bạn 8 kiểm lại"),
    ("Món COUPE trong dữ liệu gốc", "Đã loại: giá 0,15 € cho thấy đây là phí cắt lát bánh, không phải món; thay bằng BOULE 400G", "Không ảnh hưởng"),
    ("Định lượng", "Công thức phổ biến, làm tròn", "Sai định lượng thì số nguyên liệu cần nhập sai theo tỷ lệ; Bạn 8 kiểm lại"),
    ("Tên nhà cung cấp", "Tên giả", "Không ảnh hưởng tính toán"),
    ("Giá nguyên liệu", "Giá tham khảo nhóm giả định", "Ảnh hưởng chọn nhà cung cấp và tổng tiền; Bạn 8 thay bằng giá thật có link"),
    ("Thời gian giao, đơn tối thiểu", "Giả định theo quy mô nhà cung cấp nhỏ", "Ảnh hưởng tồn an toàn; Bạn 8 đối chiếu với chính sách giao hàng công khai trên web nhà cung cấp"),
    ("Tồn kho ban đầu", "Cuối ngày 3/7/2022 (trước 13 tuần thi), bằng 1,2–3 ngày dùng trung bình 4 tuần trước đó, ngẫu nhiên", "Ảnh hưởng vài ngày đầu mô phỏng; tồn kho các ngày sau xem sheet TonKhoTheoNgay"),
    ("Kịch bản nhà cung cấp", "Tình huống thường gặp khi đặt hàng với nhà cung cấp nhỏ, nhóm tự dựng", "Giả lập, nói rõ khi thuyết trình"),
    ("Tỷ lệ phản hồi của nhà cung cấp giả lập", "Giả định: 70% xác nhận, 10% hết hàng, 5% tăng giá, 5% giao trễ, 10% tình huống khác; Bạn 9 chỉnh trong mo_phong.py", "Đổi tỷ lệ thì kết quả mô phỏng đổi; nên chạy thêm vài mức tỷ lệ để xem agent có còn tốt hơn không"),
    ("Ảnh hóa đơn test", "Hóa đơn tự in bằng Python, làm nghiêng/mờ/tối cho giống ảnh chụp", "Chưa thay được hóa đơn viết tay thật; Bạn 8 bổ sung ảnh chụp thật"),
], columns=["gia_dinh", "can_cu", "neu_sai_thi_sao"])

huongdan = pd.DataFrame([
    ("BanHang", "Lịch sử bán theo ngày × món (dong_cua=1 là ngày tiệm nghỉ)", "Bạn 2, Bạn 7"),
    ("DanhMucMon", "10 món, giá bán, tên gốc trong dữ liệu Kaggle", "Tất cả"),
    ("NguyenLieu", "11 nguyên liệu, đơn vị mua, quy đổi, hạn dùng", "Bạn 3, Bạn 5"),
    ("DinhLuong", "1 món dùng bao nhiêu nguyên liệu", "Bạn 3"),
    ("NhaCungCap", "4 nhà cung cấp (tên giả), thời gian giao, đơn tối thiểu, ưu đãi riêng", "Bạn 3, Bạn 6"),
    ("BangGia", "Giá từng nguyên liệu theo nhà cung cấp", "Bạn 3, Bạn 8"),
    ("TonKhoBanDau", "Tồn kho lúc bắt đầu demo", "Bạn 3, Bạn 4"),
    ("KichBanNCC", "10 tin nhắn nhà cung cấp + đáp án phân loại + hành động đúng", "Bạn 6, Bạn 9"),
    ("BoTestHoaDon", "Đáp án đúng cho 8 ảnh trong HoaDon_Test", "Bạn 5, Bạn 8"),
    ("BangGiaDinh", "Mọi giả định + căn cứ + nếu sai thì sao", "Bạn 8, Bạn 10, Mẫn"),
], columns=["sheet", "chua_gi", "ai_dung"])

path = f"{OUT}/ShelfMate_DuLieu_QuanAo.xlsx"
with pd.ExcelWriter(path, engine="openpyxl") as w:
    for name, df in [("HuongDan", huongdan), ("BanHang", ban), ("DanhMucMon", mon), ("NguyenLieu", nl),
                     ("DinhLuong", dinhluong), ("NhaCungCap", ncc), ("BangGia", banggia), ("TonKhoBanDau", ton),
                     ("KichBanNCC", kb), ("BoTestHoaDon", botest), ("BangGiaDinh", giadinh)]:
        df.to_excel(w, sheet_name=name, index=False)
        ws = w.sheets[name]
        ws.freeze_panes = "A2"
        for col in ws.columns:
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
            ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)

with zipfile.ZipFile(f"{OUT}/HoaDon_Test.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for fn in sorted(os.listdir(f"{OUT}/HoaDon_Test")):
        z.write(f"{OUT}/HoaDon_Test/{fn}", f"HoaDon_Test/{fn}")
with zipfile.ZipFile(f"{OUT}/bakery_kaggle.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.write("bakery.csv", "bakery.csv")

print(len(ban), "dong ban hang;", len(botest), "dong dap an hoa don")
print(ton.to_string())
