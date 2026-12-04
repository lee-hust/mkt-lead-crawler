"""
Tỉnh/thành: slug 63 tỉnh cũ của tratencongty.com (site chưa cập nhật sáp nhập 7/2025) và 34 tỉnh mới
(từ 01/07/2025), tìm tỉnh mới từ địa chỉ (địa chỉ ghi tỉnh cũ thì đổi sang tỉnh mới).
"""

import re

from lead_crawler.text_utils import to_ascii_key

PROVINCE_SLUGS = frozenset(
    {
        "an-giang", "ba-ria-vung-tau", "bac-giang", "bac-kan", "bac-lieu", "bac-ninh", "ben-tre",
        "binh-dinh", "binh-duong", "binh-phuoc", "binh-thuan", "ca-mau", "can-tho", "cao-bang",
        "da-nang", "dak-lak", "dak-nong", "dien-bien", "dong-nai", "dong-thap", "gia-lai",
        "ha-giang", "ha-nam", "ha-noi", "ha-tinh", "hai-duong", "hai-phong", "hau-giang",
        "ho-chi-minh", "hoa-binh", "hung-yen", "khanh-hoa", "kien-giang", "kon-tum", "lai-chau",
        "lam-dong", "lang-son", "lao-cai", "long-an", "nam-dinh", "nghe-an", "ninh-binh",
        "ninh-thuan", "phu-tho", "phu-yen", "quang-binh", "quang-nam", "quang-ngai", "quang-ninh",
        "quang-tri", "soc-trang", "son-la", "tay-ninh", "thai-binh", "thai-nguyen", "thanh-hoa",
        "thua-thien-hue", "tien-giang", "tra-vinh", "tuyen-quang", "vinh-long", "vinh-phuc", "yen-bai",
    }
)

# Thành phố trực thuộc trung ương: tratencongty.com dùng tiền tố "thanh-pho-" thay vì "tinh-".
CENTRAL_CITY_SLUGS = frozenset({"ha-noi", "ho-chi-minh", "da-nang", "hai-phong", "can-tho"})

# Tỉnh mới -> khóa không dấu của chính nó và các tỉnh cũ gộp vào (Nghị quyết 202/2025/QH15).
# Tên 5 thành phố viết giống cột Tỉnh/TP của cào theo tỉnh (vd. "TP. Hồ Chí Minh", config.ALL_CITIES).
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

NEW_PROVINCE_BY_KEY = {
    province_key: new_province
    for new_province, province_keys in NEW_PROVINCE_KEYS.items()
    for province_key in province_keys
}

# Tiền tố hành chính bỏ đi trước khi so: "Thành phố Hà Nội", "TP. Huế", "Tỉnh Bình Dương".
ADMINISTRATIVE_PREFIX_PATTERN = re.compile(r"^(thanh-pho-|tp-|tinh-)")

# Chỉ xét vài phần cuối của địa chỉ (tỉnh đứng cuối, đôi khi sau đó còn "Việt Nam").
MAX_TRAILING_ADDRESS_PARTS = 3


def province_from_address(
    address: str,
) -> str:
    """
    Tỉnh mới của địa chỉ, xét từ phần cuối (sau dấu phẩy) trở lên; không nhận ra thì trả về "".
    """
    address_parts = [address_part for address_part in (address or "").split(",") if address_part.strip()]
    for address_part in reversed(address_parts[-MAX_TRAILING_ADDRESS_PARTS:]):
        province_key = ADMINISTRATIVE_PREFIX_PATTERN.sub("", to_ascii_key(address_part))
        new_province = NEW_PROVINCE_BY_KEY.get(province_key)
        if new_province:
            return new_province

    return ""
