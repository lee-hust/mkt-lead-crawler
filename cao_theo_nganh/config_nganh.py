"""
Cấu hình cào theo ngành: sửa ở đây rồi Run cao_theo_nganh.py. Ghi đè bằng tham số dòng lệnh:
python cao_theo_nganh/cao_theo_nganh.py --help.
"""

# Ngành cần cào: đường dẫn ngành (phần sau https://infodoanhnghiep.com/nganh/) -> tên ngành.
# Tìm thêm ngành: python cao_theo_nganh/cao_theo_nganh.py --list-industries "từ khóa"
# Số cuối dòng: số công ty cả nước trên site ngày 02/12/2026 (tổng 20.734, chưa trừ công ty trùng giữa các ngành).
INDUSTRIES = {
    # 11 ngành có chữ "y tế"
    "ban-le-thuoc-dung-cu-y-te-my-pham-va-vat-pham-ve-sinh-trong-cac-cua-hang-chuyen-doanh":
        "Bán lẻ thuốc, dụng cụ y tế, mỹ phẩm và vật phẩm vệ sinh trong các cửa hàng chuyên doanh",  # 5.846
    "hoat-dong-y-te-khac-chua-duoc-phan-vao-dau": "Hoạt động y tế khác chưa được phân vào đâu",  # 1.655
    "san-xuat-thiet-bi-dung-cu-y-te-nha-khoa-chinh-hinh-va-phuc-hoi-chuc-nang":
        "Sản xuất thiết bị, dụng cụ y tế, nha khoa, chỉnh hình và phục hồi chức năng",  # 853
    "hoat-dong-y-te": "Hoạt động y tế",  # 735
    "hoat-dong-quan-ly-nha-nuoc-trong-cac-linh-vuc-y-te-giao-duc-van-hoa-va-cac-dich-vu-xa-hoi-khac-tru-bao-dam-xa-hoi-bat-buoc":
        "Hoạt động quản lý nhà nước trong các lĩnh vực y tế, giáo dục, văn hoá và các dịch vụ xã hội khác "
        "(trừ bảo đảm xã hội bắt buộc)",  # 603
    "hoat-dong-cua-cac-benh-vien-tram-y-te": "Hoạt động của các bệnh viện, trạm y tế",  # 522
    "hoat-dong-y-te-du-phong": "Hoạt động y tế dự phòng",  # 451
    "y-te-va-hoat-dong-tro-giup-xa-hoi": "Y tế và hoạt động trợ giúp xã hội",  # 322
    "hoat-dong-cua-cac-tram-y-te-cap-xa-va-tram-y-te-bonganh":
        "Hoạt động của các trạm y tế cấp xã và trạm y tế bộ/ngành",  # 316
    "ban-buon-duoc-pham-va-dung-cu-y-te": "Bán buôn dược phẩm và dụng cụ y tế",  # 193
    "hoat-dong-y-te-khac": "Hoạt động y tế khác",  # 155
    # Ngành liên quan y tế, tên không có chữ "y tế"
    "hoat-dong-cua-cac-phong-kham-da-khoa-chuyen-khoa-va-nha-khoa":
        "Hoạt động của các phòng khám đa khoa, chuyên khoa và nha khoa",  # 5.579
    "san-xuat-thuoc-hoa-duoc-va-duoc-lieu": "Sản xuất thuốc, hoá dược và dược liệu",  # 1.655
    "hoat-dong-cua-cac-benh-vien-tram-xa": "Hoạt động của các bệnh viện, trạm xá",  # 1.229
    "hoat-dong-thu-y": "Hoạt động thú y",  # 367
    "hoat-dong-cua-cac-co-so-nuoi-duong-dieu-duong": "Hoạt động của các cơ sở nuôi dưỡng, điều dưỡng",  # 134
    "hoat-dong-cham-soc-dieu-duong-tap-trung": "Hoạt động chăm sóc, điều dưỡng tập trung",  # 119
}

# Số trang tối đa mỗi ngành (20 công ty / trang); None = hết danh sách của ngành. Các ngành quét xen kẽ từng trang.
MAX_PAGES_PER_INDUSTRY = None

# Dừng sau khi ghi được bấy nhiêu công ty; None = không giới hạn.
MAX_COMPANIES = None

# Thư mục kết quả, tương đối so với thư mục cao_theo_nganh. Không được trùng output/ của tool cào theo tỉnh.
OUTPUT_DIR = "output"
# True: ghi thêm contacts.csv (mỗi dòng một người liên hệ).
WRITE_CONTACTS_FILE = False

# ============================================================ NGUỒN BỔ SUNG (giống config.py của tool cào theo tỉnh)

USE_INFODOANHNGHIEP = True          # trang chi tiết: trạng thái thuế, số lao động, ngành nghề VSIC
INFODOANHNGHIEP_DELAY_SECONDS = 2
USE_DOANHNGHIEP_BIZ = True          # số điện thoại, người đại diện
DOANHNGHIEP_BIZ_DELAY_SECONDS = 2
USE_TRATENCONGTY = True             # người đại diện, loại hình, trạng thái
TRATENCONGTY_FETCH_DETAIL = True
TRATENCONGTY_SEARCH_BY_NAME = True
TRATENCONGTY_DELAY_SECONDS = 3
ENRICH_FROM_WEBSITE = True          # website công ty (khi có): email, SĐT, lãnh đạo
WEBSITE_DELAY_SECONDS = 1.5
WEBSITE_MAX_PAGES = 10

REQUEST_TIMEOUT_SECONDS = 20
MAX_RETRIES = 3

# Khai báo trung thực là bot, không giả trình duyệt.
USER_AGENT = "Mozilla/5.0 (compatible; MktLeadCrawler/1.0)"
