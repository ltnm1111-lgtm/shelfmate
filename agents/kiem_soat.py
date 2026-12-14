"""AGENT KIỂM SOÁT – bạn Kiểm soát phụ trách. Thuần Python, không gọi AI.

Giao kèo:
    soat(don: list[dict]) -> list[dict]
        Nhận danh sách dòng từ mua_hang.lap_don, trả lại ĐÚNG các dòng đó
        + "muc": "on" | "canh_bao" | "chan"
        + "ly_do_soat": câu tiếng Việt dễ hiểu ("" nếu ổn)
    4 luật: gấp 3 lần bình thường (cảnh báo) · vượt ngân sách tuần (chặn)
            · dùng không kịp trước khi hết hạn (chặn) · giá tăng > 5% (cảnh báo)
    Dính nhiều luật → lấy mức nặng nhất.

Bản hiện tại là BẢN GIẢ: cho qua hết. bạn Kiểm soát thay.
"""
import cau_hinh  # noqa: F401  (NGAN_SACH_TUAN_VND nằm ở đây)


def soat(don: list) -> list:
    return [{**dong, "muc": "on", "ly_do_soat": ""} for dong in don]
