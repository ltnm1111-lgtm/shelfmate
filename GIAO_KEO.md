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
Dòng hàng nào nhận khác phiếu thì có thêm `nhan` (số nhận thật, đơn vị mua). `cong_kho` ghi số nhận thật, `cong_phieu` ghi số phiếu tính tiền. Công nợ tính theo số nhận thật.
`tinh_du(ket_qua) -> list` – món phiếu tính tiền nhiều hơn hàng nhận. `so_voi_don` trả thêm `doi` (tiền cần trừ lại) và `gia_nhe` (giá tăng từ 0,5% tới 5%).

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

- `soan_tin(ma_ncc: str, cac_dong: list[dict], hang_bu: list[dict] = ()) -> str` – mẫu câu cố định, không gọi AI. `hang_bu`: phần đã hẹn giao bù cùng buổi, tin nhắc lại để họ soạn chung một chuyến.
- `soan_bao_loi(lech: dict, ngay_giao) -> str` – báo phiếu giao không khớp đơn; `lech` lấy từ `thu_kho.so_voi_don`. Ghi `TinNhanNCC` với `loai` = `bao_loi`.
- `phan_loai(tin_nhan: str) -> {"loai": str, "chi_tiet": dict}`
  `loai` ∈ `xac_nhan, giao_thieu, het_hang, tang_gia, doi_ngay_giao, hoi_lai, tu_choi, khac`

## 6. Bot Telegram – `bot/xu_ly.py`

- `xu_ly_nut(ma: str) -> str` – mã `duyet:<ma_don>`, `sua:<ma_don>`, `bo:<ma_don>`, `baoncc:<ma_ncc>` (báo lỗi giao hàng rồi tính lại đơn tối nay), `suanhan:<ma>` (mở danh sách món để sửa số nhận), `nhanmon:<ma>:<i>` (chọn món thứ i rồi nhắn số)
- `xu_ly_anh(anh: bytes) -> str`
- `xu_ly_chu(chu: str) -> str` – gồm `sua NL01 50`, `chạy ngay`, câu hỏi tự do

## Hai ca trong ngày – `mo_phong/dong_ho.py`, `mo_phong/ton_kho.py`
- `sang_ngay_moi() -> str` – mở buổi sáng: bỏ đơn chưa duyệt, ghi nhật ký `Mở cửa buổi sáng`, chưa chốt số bán, chưa soạn đơn.
- `toi_21h() -> list` – chốt số bán hôm đó (`Chốt kho cuối ngày`), tóm tắt ngày, rồi `chay_vong` soạn đơn mới.
- `ton_kho.dang_ban_ngay(ngay) -> bool` – đang ca ngày hay không, đọc từ nhật ký (chỉ dùng cho demo).

## Demo ngày bất kì – `mo_phong/ngay_bat_ki.py`
- `quy_ngay(d) -> (ngày, giải thích)` – ngày ngoài 4/7–30/9/2022 thì mượn một ngày trong khoảng, giải thích để hiện lên màn hình.
- `dung_toi(d) -> str` – cất sổ, dựng lại tới tối hôm trước `d`, trả lỗi hoặc rỗng. Giả lập trả nợ mỗi Chủ nhật, thuê lương điện cuối tháng.
- `noi_dung(d, kieu)`, `ve_bo_phieu(d, kieu) -> bytes` – phiếu giao theo đơn thật trong sổ, `kieu` là `dung`, `thieu`, `du`. `file_ban(d)` – file Excel số bán, `None` nếu tiệm nghỉ.
- Trên web, `dung_toi` và `dong_ho.tua_toi` phải gọi qua `viec_nen.bat_dau(ham)`: chạy ở luồng riêng trên bản sao, xong mới đổi sổ, lỗi thì về sổ cũ. Không gọi `st.*` bên trong việc dài: Streamlit cắt ngang ngay chỗ đó.

## Chốt phần giao sai – `agents/thu_kho.py`, `bot/xu_ly.py`
- Nút `chot:<ma_don>.<ma_ncc>:<bu|khoi|giu|tra>` – thiếu: `bu` giao bù, `khoi` khỏi bù; dư: `giu` giữ, `tra` trả lại. Chọn đủ các phần mới nhắn nhà cung cấp một tin.
- `khuyen_chot` – Python chọn hướng nên làm (nút có ⭐). Thiếu: món mà tối nay buộc phải đặt lại (chạy thử `mua_hang.lap_don`) thì bù, chưa tới lúc đặt thì khỏi bù. Dư: làm hàng hết hạn, quán không dùng, hoặc đã đủ trên 14 ngày và từ 200.000đ thì trả, còn lại giữ.
- `so_sach.gom_chuyen(hanh_trinh) -> list` – gộp theo (nhà cung cấp, ngày giao): mỗi món có `moi`, `bu`, `tong`, `nhan`.
- `don_vi.luong(x, don_vi, ten, kho)` – chỗ duy nhất đổi số lượng thành chữ cho người đọc (9 quả, 10 gói 470 g). Sổ vẫn giữ số lẻ.
- `hen_giao_bu` thêm dòng đơn có mã đuôi `-bu`, coi là hàng đang về; Kiểm soát không tính các dòng này vào tiền mua tuần. `tra_lai_du` trừ phần dư khỏi kho.

## Bảng hệ thống ghi (trong `luu_tru.BANG_MOI`)

| Bảng | Ai ghi | Cột chính |
|---|---|---|
| `NhapKho` | Thủ kho | luc, anh, ma_ncc, ma_nl, so_luong, don_gia, do_tin_cay, trang_thai, cong_kho, cong_phieu, doi (`xong` khi nhà cung cấp đã trừ lại) |
| `ChinhDuBao` | trang Chủ quán (`so_sach.ghi_chinh`) | luc, ngay, ma_mon, them, ly_do. Dòng sau cùng thắng; `du_bao.cong_chinh_tay` cộng vào sau khi mô hình đoán |
| `ThanhToanNCC` | mục Công nợ (`so_sach.ghi_tra_tien`) | luc, ngay, ma_ncc, so_tien, ghi_chu, quy (`tien_mat` hoặc `ngan_hang`) |
| `SoQuy` | mục Dòng tiền (`dong_tien.ghi_khoan`) | luc, ngay, loai, quy, so_tien, ghi_chu. Chỉ khoản ghi tay (thuê, lương, góp vốn...). Tiền bán và tiền trả nhà cung cấp `dong_tien` tự tính, không ghi vào đây |
| `DonDeXuat` | vòng 21h, bot | ma_don, ngay_lap, ma_nl, ma_ncc, so_luong, thanh_tien, muc, trang_thai |
| `TinNhanNCC` | Liên lạc NCC, bot | luc, ma_don, ma_ncc, chieu (di/den), noi_dung, loai |
| `NhatKy` | mọi ổ cắm | luc, ai, viec, chi_tiet (bạn Số liệu đếm số lần gọi AI ở đây) |

`trang_thai` của đơn: `cho_duyet` → `da_duyet` → `da_gui` (hoặc `da_bo`).
