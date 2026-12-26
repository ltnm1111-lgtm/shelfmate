# ShelfMate – Phòng mua hàng ảo cho tiệm bánh nhỏ

Nhóm 10 người, môn Công nghệ số & AI (TINE210). Demo 30/12/2026.

Mỗi tối 21h, hệ thống dự báo bán hàng → tính đơn nguyên liệu → tự soát lỗi → nhắn Telegram
cho chủ quán duyệt. Chủ quán bấm Duyệt thì mới gửi nhà cung cấp. Không bao giờ tự gửi.

## Cài đặt (≈ 15 phút, làm 1 lần)

1. Cài **Python 3.11 trở lên** (Windows: tick "Add Python to PATH" khi cài).
2. Tải code về: https://github.com/ltnm1111-lgtm/shelfmate/archive/refs/heads/main.zip rồi giải nén.
3. Mở Terminal (Windows: PowerShell) **trong thư mục `shelfmate`**, chạy:
   ```
   pip install -r requirements.txt
   ```
4. Copy file `.env.example` thành `.env` (cùng thư mục). Mở `.env`, dán khóa Gemini của bạn vào
   `GEMINI_API_KEY=`. Lấy khóa miễn phí ở https://aistudio.google.com/apikey.
   **Mỗi người 1 khóa riêng. Không dán khóa vào Zalo, Docs hay GitHub.**
   Chưa có khóa cũng chạy được: AI sẽ trả lời giả.
5. Chạy thử:
   ```
   python chay_local.py --thu
   ```
   Thấy dòng `>>> CÀI ĐẶT OK` là xong.

## Mỗi người làm ở đâu

Phân công, lịch và câu lệnh nhờ AI nằm trong **phiếu việc** trên Google Drive (thư mục `2_Phieu_viec`). Bắt đầu từ file `0_BAT_DAU_O_DAY` trên Drive.

| Vai | File của bạn |
|---|---|
| Trưởng nhóm (Mẫn) | `cau_hinh.py`, `luu_tru.py`, `goi_ai.py`, `thong_bao.py`, `vong_21h.py`, `chay_local.py` |
| Dự báo | `agents/du_bao.py`, `train_du_bao.py`, `mo_hinh/du_bao.pkl`, `tests/test_du_bao.py` |
| Mua hàng | `agents/mua_hang.py`, `tests/test_mua_hang.py` |
| Kiểm soát | `agents/kiem_soat.py`, `tests/test_kiem_soat.py`, `don_bat_thuong.json` |
| Thủ kho | `agents/thu_kho.py`, `tests/test_thu_kho.py` |
| Liên lạc NCC | `agents/lien_lac_ncc.py`, `gia_lap_ncc.py`, `tests/test_lien_lac_ncc.py` |
| Bot Telegram | `bot/xu_ly.py` |
| Số liệu | `mo_phong/`, hàm `ton_kho_hien_tai` trong `vong_21h.py` |
| Kiểm tra & demo, Slides & câu chuyện | không sửa code |

Mỗi file agent đã có sẵn **bản giả** chạy được. Bạn giữ nguyên tên hàm và tên trường
(xem `GIAO_KEO.md`), chỉ thay phần bên trong.

## 6 luật chung

1. **Luật vàng:** code agent không tự mở Excel, không tự gọi Gemini, không tự gửi Telegram.
   Dùng `luu_tru.doc_bang()`, `goi_ai.hoi()`, `thong_bao.gui()`. Giờ giấc: `cau_hinh.bay_gio()` / `cau_hinh.hom_nay()`.
2. Số do Python tính. AI chỉ đọc ảnh, hiểu tin nhắn, diễn đạt.
3. Không đường dẫn cứng kiểu `C:/Users/...`. Không ghi file tạm ra máy.
4. Không sửa file của người khác. Cần đổi giao kèo → báo Mẫn.
5. Trước khi nộp: `python -m pytest tests -q` phải xanh.
6. Nộp bài: bỏ file đã sửa vào thư mục của mình trong `4_Nop_ket_qua` trên Drive, Mẫn gom lên GitHub.

## Các lệnh hay dùng

| Lệnh | Để làm gì |
|---|---|
| `python chay_local.py --thu` | Thử nhanh 1 vòng, không cần Telegram |
| `python chay_local.py` | Bật bot thật (cần `TELEGRAM_TOKEN`) |
| `python vong_21h.py --ngay 2022-07-10` | Lập đơn cho 1 ngày bất kỳ |
| `python -m pytest tests -q` | Chạy test |

## Dữ liệu

`du_lieu/ShelfMate_DuLieu_QuanAo.xlsx`, xem sheet `HuongDan` trong file. Trong đó có hai loại số:

- **Số thật: số bán mỗi món mỗi ngày.** Nguồn: *French Bakery Daily Sales*, tác giả **Matthieu Gimbert**, đăng trên Kaggle:
  https://www.kaggle.com/datasets/matthieugimbert/french-bakery-daily-sales. Kaggle ghi "Data files © Original Authors",
  nên quyền với dữ liệu thuộc về tác giả gốc. Nhóm cộng số bán theo ngày, chọn 10 món và đổi tên món sang tiếng Việt;
  không đổi số lượng. Repo không chứa file gốc tải từ Kaggle.
- **Số giả định của nhóm:** giá bán, giá nguyên liệu, công thức, nhà cung cấp, tồn kho đầu kỳ, chi phí cố định, ảnh hóa đơn.

Các file lấy từ cùng nguồn này: `du_lieu/ban_hang_ngay/` (giờ bán và cách chia hóa đơn là giả định), `tham_khao/backtest_results.csv`,
số liệu trong `mo_phong/`.
**Không ai sửa file này** (không tra giá, không đổi số). Thấy số vô lý thì báo Mẫn. Google Sheet trên Drive chỉ là bản sao để xem. Hệ thống ghi thêm 4 bảng:
`NhapKho`, `DonDeXuat`, `TinNhanNCC`, `NhatKy`. Ngày demo mặc định: tối 3/7/2022
(đầu 13 tuần test). Đổi bằng `NGAY_GIA_LAP` trong `.env`.

**Lưu ý:** chạy thử sẽ ghi vào file Excel. Đừng nộp file Excel đã bị ghi lên GitHub,
trừ khi đó là việc của bạn. Muốn làm sạch: `git checkout du_lieu/`.

`tham_khao/` chứa code backtest và mô phỏng gốc (để đọc, không import).

## Chuyển lên server (tùy chọn, sau khi demo chạy ổn)

Đổi trong `.env`: `LUU_TRU=sheet`, `CHE_DO=server`. Code agent giữ nguyên.
Xem `.github/workflows/vong_21h.yml.tat` (đổi tên bỏ đuôi `.tat` để bật).
