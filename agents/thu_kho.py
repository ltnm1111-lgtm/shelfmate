"""AGENT THỦ KHO – bạn Thủ kho phụ trách.

Giao kèo (KHÔNG đổi tên hàm / tên trường; muốn đổi phải báo Mẫn):
    doc_anh(anh: bytes) -> dict
        {
          "ma_ncc": "NCC02" | None,
          "ngay": "2026-12-05",
          "dong": [{"ma_nl": "NL02"|None, "ten_tren_anh": "Bơ lạt", "so_luong": 1.0,
                    "don_vi": "kg", "don_gia": 210000, "thanh_tien": 210000}],
          "tong_tien": 1544000,
          "do_tin_cay": 0.0..1.0,       # < 0.7 → bot nhờ chủ quán chụp lại
          "ghi_chu": "Tổng tiền lệch 2.000đ so với cộng dòng"
        }
    nhap_kho(ket_qua: dict, ten_anh: str) -> None   # ghi vào bảng NhapKho

Bản hiện tại là BẢN GIẢ: trả 1 hóa đơn mẫu cố định. bạn Thủ kho thay phần bên trong.
"""
import cau_hinh
import luu_tru
from goi_ai import doc_anh as ai_doc_anh

CAU_LENH = """Bạn đọc ảnh hóa đơn/phiếu giao hàng nguyên liệu làm bánh.
Chỉ CHÉP lại đúng chữ và số trên ảnh, không tự tính, không đoán.
Trả JSON: {"ten_ncc": str, "ngay": "YYYY-MM-DD", "dong": [{"ten_tren_anh": str,
"so_luong": number, "don_vi": str, "don_gia": number, "thanh_tien": number}],
"tong_tien": number, "doc_ro": true/false}"""

_MAU_GIA = {
    "ten_ncc": "Bơ Sữa Minh Anh", "ngay": "2026-12-05",
    "dong": [{"ten_tren_anh": "Bơ lạt", "so_luong": 1, "don_vi": "kg",
              "don_gia": 210000, "thanh_tien": 210000}],
    "tong_tien": 210000, "doc_ro": True,
}


def doc_anh(anh: bytes) -> dict:
    tho = ai_doc_anh(anh, CAU_LENH, mau_gia=_MAU_GIA, ai_goi="thu_kho")
    # TODO bạn Thủ kho: dò ma_ncc từ bảng NhaCungCap, ma_nl từ bảng NguyenLieu (bằng Python),
    #             tự cộng tiền để kiểm, tính do_tin_cay thật.
    return {
        "ma_ncc": "NCC02",
        "ngay": tho.get("ngay"),
        "dong": [{**d, "ma_nl": "NL02"} for d in tho.get("dong", [])],
        "tong_tien": tho.get("tong_tien"),
        "do_tin_cay": 0.9,
        "ghi_chu": "BẢN GIẢ – bạn Thủ kho thay",
    }


def nhap_kho(ket_qua: dict, ten_anh: str = "") -> None:
    luc = cau_hinh.bay_gio().strftime("%Y-%m-%d %H:%M:%S")
    luu_tru.them_dong("NhapKho", [{
        "luc": luc, "anh": ten_anh, "ma_ncc": ket_qua.get("ma_ncc"),
        "ngay_hoa_don": ket_qua.get("ngay"), "ma_nl": d.get("ma_nl"),
        "ten_tren_anh": d.get("ten_tren_anh"), "so_luong": d.get("so_luong"),
        "don_vi": d.get("don_vi"), "don_gia": d.get("don_gia"),
        "thanh_tien": d.get("thanh_tien"), "do_tin_cay": ket_qua.get("do_tin_cay"),
        "trang_thai": "cho_xac_nhan"} for d in ket_qua.get("dong", [])])
