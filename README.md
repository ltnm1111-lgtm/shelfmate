# ShelfMate – Phòng mua hàng ảo cho tiệm bánh nhỏ

Nhóm 10 người, môn Công nghệ số & AI (TINE210). Demo 21/12/2026.

Mỗi tối 21h, hệ thống dự báo bán hàng → tính đơn nguyên liệu → tự soát lỗi → nhắn Telegram
cho chủ quán duyệt. Chủ quán bấm Duyệt thì mới gửi nhà cung cấp. Không bao giờ tự gửi.

## Cài đặt (≈ 15 phút, làm 1 lần)

1. Cài **Python 3.11 trở lên** (Windows: tick "Add Python to PATH" khi cài).
2. Tải code về:
   - Có Git: `git clone <link repo>`
   - Không có Git: trên GitHub bấm **Code → Download ZIP**, giải nén.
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

| Bạn | File của bạn | Test của bạn |
|---|---|---|
| 1 – Mẫn | `cau_hinh.py`, `luu_tru.py`, `goi_ai.py`, `thong_bao.py`, `vong_21h.py`, `chay_local.py` | `tests/test_giao_keo.py` |
| 2 | `agents/thu_kho.py` | `tests/test_thu_kho.py` |
| 3 | `agents/du_bao.py` (+ `train_du_bao.py`, `mo_hinh/du_bao.pkl`) | `tests/test_du_bao.py` |
| 4 | `agents/mua_hang.py` | `tests/test_mua_hang.py` |
| 5 | `agents/kiem_soat.py` | `tests/test_kiem_soat.py` |
| 6 | `agents/lien_lac_ncc.py`, `gia_lap_ncc.py` | `tests/test_lien_lac_ncc.py` |
| 7 | `bot/` | thử trên điện thoại |
| 8 | `dashboard/` | `streamlit run dashboard/app.py` |
| 9 | `mo_phong/` | `python vong_21h.py --tua 2022-07-03 2022-09-29` |
| 10 | `tests/` (test tổng) | `python -m pytest tests -q` |

Mỗi file agent đã có sẵn **bản giả** chạy được. Bạn giữ nguyên tên hàm và tên trường
(xem `GIAO_KEO.md`), chỉ thay phần bên trong.

## 6 luật chung

1. **Luật vàng:** code agent không tự mở Excel, không tự gọi Gemini, không tự gửi Telegram.
   Dùng `luu_tru.doc_bang()`, `goi_ai.hoi()`, `thong_bao.gui()`. Giờ giấc: `cau_hinh.bay_gio()` / `cau_hinh.hom_nay()`.
2. Số do Python tính. AI chỉ đọc ảnh, hiểu tin nhắn, diễn đạt.
3. Không đường dẫn cứng kiểu `C:/Users/...`. Không ghi file tạm ra máy.
4. Không sửa file của người khác. Cần đổi giao kèo → báo Mẫn.
5. Trước khi nộp: `python -m pytest tests -q` phải xanh.
6. Nộp bài theo `HUONG_DAN_NOP_BAI.md`.

## Các lệnh hay dùng

| Lệnh | Để làm gì |
|---|---|
| `python chay_local.py --thu` | Thử nhanh 1 vòng, không cần Telegram |
| `python chay_local.py` | Bật bot thật (cần `TELEGRAM_TOKEN`) |
| `python vong_21h.py --ngay 2022-07-10` | Lập đơn cho 1 ngày bất kỳ |
| `python -m pytest tests -q` | Chạy test |

## Dữ liệu

`du_lieu/ShelfMate_DuLieu_QuanAo.xlsx` – dữ liệu giả định của nhóm, xem sheet `HuongDan` trong file.
**Không ai sửa file này** (không tra giá, không đổi số). Thấy số vô lý thì báo Mẫn. Google Sheet trên Drive chỉ là bản sao để xem. Hệ thống ghi thêm 4 bảng:
`NhapKho`, `DonDeXuat`, `TinNhanNCC`, `NhatKy`. Ngày demo mặc định: tối 3/7/2022
(đầu 13 tuần test). Đổi bằng `NGAY_GIA_LAP` trong `.env`.

**Lưu ý:** chạy thử sẽ ghi vào file Excel. Đừng nộp file Excel đã bị ghi lên GitHub,
trừ khi đó là việc của bạn. Muốn làm sạch: `git checkout du_lieu/`.

`tham_khao/` chứa code backtest và mô phỏng gốc (để đọc, không import).

## Chuyển lên server (Mẫn, 19/12)

Đổi trong `.env`: `LUU_TRU=sheet`, `CHE_DO=server`. Code agent giữ nguyên.
Xem `.github/workflows/vong_21h.yml.tat` (đổi tên bỏ đuôi `.tat` để bật).
