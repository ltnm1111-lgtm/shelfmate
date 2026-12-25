# ShelfMate: dặn dò cho Claude Code

ShelfMate là đội 5 agent đặt nguyên liệu cho một tiệm bánh nhỏ (Tiệm bánh Mây). Mỗi tối 21h: dự báo số bán → tính đơn → tự soát → chủ quán duyệt → nhắn nhà cung cấp → sáng nhận hàng, đọc hóa đơn, cộng kho. Bài nhóm môn Công nghệ số & AI, **demo 30/12/2026**.

## Người dùng
- Trưởng nhóm, sinh viên kinh tế, mới học code, dùng Windows. Trả lời bằng tiếng Việt, ngắn, bình dân, thẳng. Thấy sai thì nói.
- Đưa lệnh thì đưa lệnh chép dán được, dùng `py`, không dùng `python`.

## Hạn
- **Từ 26/12 khóa tính năng**: chỉ sửa lỗi. Người dùng muốn thêm tính năng thì nhắc hạn này trước.
- Từ 29/12 (tập dượt) chỉ sửa lỗi làm hỏng buổi demo.

## Chạy
| Lệnh | Việc |
|---|---|
| `py chay_web.py --demo` | Web + khung chat, chạy trên bản sao Excel, mở lại là về tối 3/7/2022. Xem ở http://localhost:8501. Dùng lệnh này khi thử và khi demo |
| `py -m pytest tests -q` | Toàn bộ test, khoảng 5 phút. Lúc đang sửa thì chạy riêng file test liên quan |
| `py mo_phong/xuat_dashboard.py` | Tính lại số liệu 89 đêm cho trang Kết quả. Bắt buộc sau khi đổi Dự báo, Mua hàng hoặc Kiểm soát |
| `py mo_phong/kiem_lai.py` | Kiểm lại trên giai đoạn khác (4/4 tới 1/7/2022) |

Không chạy `chay_web.py` cùng lúc với `chay_local.py`: hai bên giành một con bot.

## Bản đồ code
- `agents/`: `du_bao` (LightGBM), `mua_hang` (luật đặt hàng), `kiem_soat` (chặn đơn), `lien_lac_ncc`, `thu_kho` (đọc hóa đơn), `tu_van` (lời khuyên tuần tới).
- `luu_tru.py`: nơi duy nhất đọc/ghi Excel. `goi_ai.py`: nơi duy nhất gọi AI. `thong_bao.py`, `zalo.py`: nơi duy nhất gửi tin. `cau_hinh.py`: cài đặt, ngày giờ của quán.
- `bot/xu_ly.py`: hiểu tin nhắn và nút của chủ quán. `so_sach.py`: số bán, kiểm kho, công nợ. `phieu.py`: PDF và Excel.
- `dashboard/`: `app.py` (khung, CSS), `trang_chu_quan`, `trang_ket_qua` (5 màn), `trang_so_sach`, `khung_chat`, `canh_3d.py` + `tiem_3d/` (tiệm 3D bằng Three.js, chạy không cần mạng).
- `mo_phong/`: sổ kho và chạy thử 89 đêm. `GIAO_KEO.md`: tên hàm, tên trường, tên nút mà các phần dùng chung.

## Luật không được phá
1. **Khóa bí mật:** không mở, không in, không đưa lên GitHub `.env` và `zalo_ncc.json`. Repo này công khai. Cần thêm khóa thì chỉ người dùng tự dán vào `.env`, không dán vào chat.
2. **Không commit `du_lieu/*.xlsx` bị ghi khi chạy thử.** Lỡ bẩn thì `git checkout du_lieu/`. Script tự viết phải chạy trên bản sao (gán `cau_hinh.FILE_EXCEL`).
3. **Python tính mọi con số, AI chỉ đọc ảnh, hiểu tin nhắn, viết câu.** Không để AI bịa số tiền, số lượng.
4. **Chủ quán chưa bấm Duyệt thì không gửi gì cho nhà cung cấp.**
5. Nhân viên (`MA_NHAN_VIEN`) không được duyệt đơn, không được thấy công nợ, lợi nhuận hay phần chat của chủ quán.
6. Chỉ push khi người dùng bảo. Test liên quan phải xanh trước khi push. Web công khai tự lấy code từ `main`.
7. Nút "Sang ngày mai" giữ nguyên, đơn chưa duyệt thì bị bỏ. Người dùng đã chốt.
8. Không sửa file trên Google Drive của nhóm.
9. Không tự động hóa tài khoản Zalo cá nhân. Chỉ dùng Zalo Bot chính thức.
10. Hình 3D và logo là tự vẽ. Không chép tranh, nhân vật hay thương hiệu có sẵn.

## Cách làm việc
- Sửa giao diện thì mở web lên nhìn, cả màn rộng, màn thấp và điện thoại 390px. Test xanh chưa đủ.
- Đổi luật đặt hàng thì chạy lại 89 đêm và đọc từng đơn, tự hỏi "chủ quán thật có làm vậy không". Lỗi nặng nhất từng gặp đều do test xanh mà nghiệp vụ sai: bột đặt mỗi đêm, hàng sắp hết hạn vẫn tính là còn.
- Tin nhắn hiện cho chủ quán: mỗi món một dòng, không mã `NL01`, `NCC02`, tiền kiểu `6,7 triệu` hoặc `190.000đ`.
- Khung chat: thanh menu của Streamlit đè 60px trên cùng và nuốt cú bấm, đừng đặt nút ở đó.
- Mọi file chữ dùng UTF-8, xuống dòng LF (riêng `.bat` là CRLF).

## Số đang dùng (89 đêm, 3/7 tới 30/9/2022, ShelfMate so với "tuần trước +10%")
- Lượt nguyên liệu bị thiếu 0 so với 72. Doanh thu mất 0 so với 51,6 triệu. Hàng hủy 2,5 so với 2,6 triệu. Tồn cuối kỳ 6,6 so với 31,5 triệu. Lời thêm khoảng 42,6 triệu (4,4%).
- Giai đoạn kiểm lại: 2 so với 63 lượt thiếu. Dự báo lệch 19,0% so với 30,1% (từng món từng ngày).

**Phải nói đúng, không nói quá:** đây là "chạy thử" trên số bán thật của một tiệm bánh ở Pháp, giá nguyên liệu là giả định. Lợi thế gần như nằm trọn ở tuần 11/07. Phần lớn kết quả đến từ luật đặt hàng, không phải AI: bỏ AI dự báo thì chỉ hụt 1 lượt. Tiền thuê, lương, điện (25, 60, 7 triệu mỗi tháng) là giả định. Không nói "tiết kiệm 23,7 triệu tiền mua". Phiếu PDF là giấy nội bộ, không thay hóa đơn.

## Chưa ai thử trên máy thật (làm trước, theo thứ tự)
1. Tiệm 3D ở màn 3 trên laptop demo, có bấm "Toàn màn hình". Tối 27/12 còn giật thì bỏ, dùng 5 thẻ chữ.
2. Đi hết kịch bản demo: 5 màn → Xem trang của chủ quán → Tới 21h → Duyệt → Sang ngày mai → gửi `du_lieu/hoa_don_test/hd05.jpg` (Minh Anh thiếu 1 kg bơ, 3 kg sô-cô-la) → Thử đơn sai 900 kg → Sổ sách, tải PDF.
3. AI thật đọc `hd05.jpg`. Kết quả được nhớ trong `.bo_nho_ai/`, đọc trước một lần thì lúc demo ra ngay. Nói rõ với thầy là đã đọc trước.
4. Zalo thật với nhà cung cấp.

Chạy 24/24 (Railway) để sau, chờ người dùng tạo tài khoản.
