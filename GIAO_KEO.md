# Giao kèo dữ liệu giữa các agent

> Các bạn trong nhóm **không cần đọc file này**. Nó dành cho Mẫn và cho AI: câu lệnh trong phiếu việc đã bảo AI làm đúng theo đây.

Bên trong làm sao tùy bạn. Nhưng **tên hàm, tham số, tên cột/trường trả về phải đúng như dưới**.
`tests/test_giao_keo.py` kiểm tra tự động. Muốn đổi bất kỳ dòng nào → báo Mẫn trước.

## Luồng 1 vòng 21h

```
du_bao.du_bao(ngay+1, 10) ─► mua_hang.lap_don(du_bao, ton_kho, ngay) ──► kiem_soat.soat(don)
                                                                             │
             ghi bảng DonDeXuat ◄─────────────────────────────────────────────┘
                   │
          thong_bao.gui(tin, nút Duyệt/Sửa/Bỏ) ──► chủ quán bấm Duyệt
                                                       │
                       lien_lac_ncc.soan_tin(ma_ncc, cac_dong) ──► gửi NCC
                       NCC trả lời ──► lien_lac_ncc.phan_loai(tin) ──► xử lý / báo chủ quán
Chủ quán gửi ảnh hóa đơn ──► thu_kho.doc_anh(anh) ──► thu_kho.nhap_kho(kq) ──► bảng NhapKho
```

## 1. Thủ kho – `agents/thu_kho.py`

`doc_anh(anh: bytes) -> dict`

| Trường | Kiểu | Ví dụ |
|---|---|---|
| `ma_ncc` | str hoặc None | `"NCC02"` |
| `ngay` | str `YYYY-MM-DD` | `"2026-12-05"` |
| `dong` | list | xem dưới |
| `tong_tien` | int | `1544000` |
| `do_tin_cay` | float 0–1 | `0.92` (< 0.7 → bot nhờ chụp lại) |
| `ghi_chu` | str | `"Tổng lệch 2.000đ"` |

Mỗi phần tử `dong`: `ma_nl` (str/None), `ten_tren_anh`, `so_luong` (float), `don_vi`, `don_gia` (int), `thanh_tien` (int).

`nhap_kho(ket_qua: dict, ten_anh: str) -> dict` – ghi bảng `NhapKho` rồi cộng vào tồn; trả món đã cộng và món chưa cộng được.

## 2. Dự báo – `agents/du_bao.py`

`du_bao(ngay: date, so_ngay: int = 7) -> DataFrame`

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `ngay` | date | từ `ngay` tới `ngay + so_ngay - 1` |
| `ma_mon` | str | `M01`…`M10` |
| `du_bao` | float | số cái dự kiến bán |
| `do_lech` | float | độ lệch chuẩn ước tính (Mua hàng dùng tính dự phòng) |

Chỉ dùng dữ liệu bán **tới ngày `ngay - 1`**. Không gọi AI.

## 3. Mua hàng – `agents/mua_hang.py`

`lap_don(du_bao: DataFrame, ton_kho: DataFrame, ngay: date) -> list[dict]`

- `ton_kho` có cột `ma_nl`, `ton_hien_tai`, `dang_ve` (đơn vị mua), và `lo` (không bắt buộc): hạn từng lô, ví dụ `"2022-07-09:1.5;2022-07-12:12"`. Hàng sẽ hết hạn trước khi kịp dùng thì không tính là còn.
- Nhịp đặt: hàng khô (hạn trên 30 ngày) đủ 7 ngày, đồ lạnh (8 tới 30 ngày) đủ 4 ngày, đồ tươi (tới 7 ngày) mua sát ngày. Đã gọi một nhà cung cấp thì gom luôn các món khác của họ.
- `ngay` = ngày lập đơn (tối nay).

Mỗi dòng trả về:

| Trường | Kiểu | Ví dụ |
|---|---|---|
| `ma_nl`, `ten_nl` | str | `"NL01"`, `"Bột mì số 11"` |
| `ma_ncc` | str | `"NCC01"` |
| `so_luong` | float | `50.0` (đã làm tròn theo gói) |
| `don_vi` | str | `"kg"` |
| `don_gia`, `thanh_tien` | int | `21000`, `1050000` |
| `ngay_giao` | str `YYYY-MM-DD` | `"2022-07-04"` |
| `ly_do` | str | `"Tồn 3 kg, 7 ngày tới dùng 49 kg + dự phòng 2.6 kg → đặt 50 kg (2 gói × 25 kg)"` |

Không cần đặt → không có dòng. Không gọi AI.

## 4. Kiểm soát – `agents/kiem_soat.py`

`soat(don: list[dict]) -> list[dict]` – trả lại đúng các dòng + 2 trường:

| Trường | Giá trị |
|---|---|
| `muc` | `"on"` · `"canh_bao"` · `"chan"` |
| `ly_do_soat` | câu tiếng Việt, `""` nếu ổn |

## 5. Liên lạc NCC – `agents/lien_lac_ncc.py`

- `soan_tin(ma_ncc: str, cac_dong: list[dict]) -> str` – mẫu câu cố định, không gọi AI.
- `phan_loai(tin_nhan: str) -> {"loai": str, "chi_tiet": dict}`
  `loai` ∈ `xac_nhan, giao_thieu, het_hang, tang_gia, doi_ngay_giao, hoi_lai, tu_choi, khac`

## 6. Bot Telegram – `bot/xu_ly.py`

- `xu_ly_nut(ma: str) -> str` – mã `duyet:<ma_don>`, `sua:<ma_don>`, `bo:<ma_don>`
- `xu_ly_anh(anh: bytes) -> str`
- `xu_ly_chu(chu: str) -> str` – gồm `sua NL01 50`, `chạy ngay`, câu hỏi tự do

## Bảng hệ thống ghi (trong `luu_tru.BANG_MOI`)

| Bảng | Ai ghi | Cột chính |
|---|---|---|
| `NhapKho` | Thủ kho | luc, anh, ma_ncc, ma_nl, so_luong, don_gia, do_tin_cay, trang_thai |
| `DonDeXuat` | vòng 21h, bot | ma_don, ngay_lap, ma_nl, ma_ncc, so_luong, thanh_tien, muc, trang_thai |
| `TinNhanNCC` | Liên lạc NCC, bot | luc, ma_don, ma_ncc, chieu (di/den), noi_dung, loai |
| `NhatKy` | mọi ổ cắm | luc, ai, viec, chi_tiet (bạn Số liệu đếm số lần gọi AI ở đây) |

`trang_thai` của đơn: `cho_duyet` → `da_duyet` → `da_gui` (hoặc `da_bo`).
