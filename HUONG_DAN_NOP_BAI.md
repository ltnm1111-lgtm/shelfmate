# Nộp bài thế nào

**File chạy được → GitHub. File để xem → Drive.**

| Loại | Nộp ở đâu |
|---|---|
| Code `.py`, model `.pkl`, test | GitHub, repo `shelfmate` |
| Ảnh test, bảng chấm điểm, biểu đồ, slides, video | Drive `03_Nop_ket_qua/Bxx_...` của bạn, tên file bắt đầu bằng ngày (`16-12_...`) |

## Cách A – Upload trên web GitHub (không cần cài Git, khuyên dùng)

1. Vào repo `shelfmate` trên github.com, mở đúng thư mục (ví dụ `agents`).
2. Bấm **Add file → Upload files**, kéo file của bạn vào (cùng tên sẽ thay bản cũ).
3. Dưới cùng: chọn **"Create a new branch for this commit and start a pull request"**,
   đặt tên nhánh `ten-ban/viec` (ví dụ `an/thu-kho`) → **Propose changes** → **Create pull request**.

Xong. Mẫn xem và bấm Merge. Sửa tiếp thì upload lại vào **cùng nhánh đó**.

## Cách B – Dùng Git (ai đã quen)

```
git checkout main && git pull
git checkout -b an/thu-kho
# ... sửa code ...
python -m pytest tests -q
git add agents/thu_kho.py tests/test_thu_kho.py
git commit -m "Thu kho: doc anh bang Gemini, map ma NL"
git push -u origin an/thu-kho
```
Rồi mở Pull Request trên web.

## Cách C – Chữa cháy

Kẹt quá thì bỏ file `.py` vào thư mục Drive của bạn, nhắn nhóm để người rành Git đẩy giúp.

## Không được

- Push thẳng lên `main`.
- Đưa file `.env` hoặc khóa API lên GitHub (file `.gitignore` đã chặn `.env`, đừng xóa nó).
- Sửa file của người khác mà không báo.
