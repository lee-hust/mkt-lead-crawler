"""
Tìm tỉnh/thành (34 tỉnh theo địa giới mới từ 01/07/2025) từ địa chỉ; địa chỉ ghi tỉnh cũ thì đổi sang tỉnh mới.
"""

import re

from lead_crawler.text_utils import to_ascii_key

# Tỉnh mới -> khóa không dấu của chính nó và các tỉnh cũ gộp vào (Nghị quyết 202/2025/QH15).
# Tên 5 thành phố viết giống cột Tỉnh/TP của tool cào theo tỉnh (vd. "TP. Hồ Chí Minh").
NEW_PROVINCE_KEYS = {
    "Hà Nội": ["ha-noi"],
    "Huế": ["hue", "thua-thien-hue"],
    "Lai Châu": ["lai-chau"],
    "Điện Biên": ["dien-bien"],
    "Sơn La": ["son-la"],
    "Lạng Sơn": ["lang-son"],
    "Quảng Ninh": ["quang-ninh"],
    "Thanh Hóa": ["thanh-hoa"],
    "Nghệ An": ["nghe-an"],
    "Hà Tĩnh": ["ha-tinh"],
    "Cao Bằng": ["cao-bang"],
    "Tuyên Quang": ["tuyen-quang", "ha-giang"],
    "Lào Cai": ["lao-cai", "yen-bai"],
    "Thái Nguyên": ["thai-nguyen", "bac-kan"],
    "Phú Thọ": ["phu-tho", "vinh-phuc", "hoa-binh"],
    "Bắc Ninh": ["bac-ninh", "bac-giang"],
    "Hưng Yên": ["hung-yen", "thai-binh"],
    "Hải Phòng": ["hai-phong", "hai-duong"],
    "Ninh Bình": ["ninh-binh", "ha-nam", "nam-dinh"],
    "Quảng Trị": ["quang-tri", "quang-binh"],
    "Đà Nẵng": ["da-nang", "quang-nam"],
    "Quảng Ngãi": ["quang-ngai", "kon-tum"],
    "Gia Lai": ["gia-lai", "binh-dinh"],
    "Khánh Hòa": ["khanh-hoa", "ninh-thuan"],
    "Lâm Đồng": ["lam-dong", "dak-nong", "binh-thuan"],
    "Đắk Lắk": ["dak-lak", "phu-yen"],
    "TP. Hồ Chí Minh": ["ho-chi-minh", "hcm", "tphcm", "binh-duong", "ba-ria-vung-tau", "brvt"],
    "Đồng Nai": ["dong-nai", "binh-phuoc"],
    "Tây Ninh": ["tay-ninh", "long-an"],
    "Cần Thơ": ["can-tho", "soc-trang", "hau-giang"],
    "Vĩnh Long": ["vinh-long", "ben-tre", "tra-vinh"],
    "Đồng Tháp": ["dong-thap", "tien-giang"],
    "Cà Mau": ["ca-mau", "bac-lieu"],
    "An Giang": ["an-giang", "kien-giang"],
}

PROVINCE_BY_KEY = {
    province_key: new_province
    for new_province, province_keys in NEW_PROVINCE_KEYS.items()
    for province_key in province_keys
}

# Tiền tố hành chính bỏ đi trước khi so: "Thành phố Hà Nội", "TP. Huế", "Tỉnh Bình Dương".
ADMINISTRATIVE_PREFIX_PATTERN = re.compile(r"^(thanh-pho-|tp-|tinh-)")

# Chỉ xét vài phần cuối của địa chỉ (tỉnh đứng cuối, đôi khi sau đó còn "Việt Nam").
MAX_TRAILING_PARTS = 3


def province_from_address(
    address: str,
) -> str:
    """
    Tỉnh mới của địa chỉ, xét từ phần cuối (sau dấu phẩy) trở lên; không nhận ra thì trả về "".
    """
    address_parts = [address_part for address_part in (address or "").split(",") if address_part.strip()]
    for address_part in reversed(address_parts[-MAX_TRAILING_PARTS:]):
        province_key = ADMINISTRATIVE_PREFIX_PATTERN.sub("", to_ascii_key(address_part))
        new_province = PROVINCE_BY_KEY.get(province_key)
        if new_province:
            return new_province

    return ""
