"""
Đọc cột "Ngành nghề đăng ký (mã VSIC)" thành từng ngành (mã + tên) và tìm ngành chính của công ty.
"""

import re
from dataclasses import dataclass
from typing import Optional

REGISTERED_INDUSTRIES_COLUMN = "Ngành nghề đăng ký (mã VSIC)"
MAIN_INDUSTRY_COLUMN = "Ngành nghề chính"

# Mỗi ngành bắt đầu bằng mã, ở đầu ô hoặc sau dấu ";". Mã có thể kèm chữ cái phân ngành và nhãn "(Chính)":
# "4759 Bán lẻ ...", "C3250 Sản xuất ...", "G4649 (Chính) Bán buôn ...".
# Tên ngành cũng có thể chứa ";" ("Gia công cơ khí; xử lý và tráng phủ kim loại") nên không tách ô theo ";".
INDUSTRY_CODE_PATTERN = re.compile(r"(?:^|;)\s*[A-Ua-u]?(\d{3,7})(?=\s|;|$)\s*(\(\s*Chính\s*\))?\s*")

CODE_FILTER_PATTERN = re.compile(r"[A-Ua-u]?(\d{2,7})")


@dataclass
class RegisteredIndustry:
    """
    Một ngành nghề đăng ký: mã VSIC (chỉ chữ số), tên ngành, có nhãn "(Chính)" trong ô hay không.
    """

    code: str
    name: str
    is_marked_main: bool


def parse_registered_industries(
    text: str,
) -> list[RegisteredIndustry]:
    """
    Tách ô ngành nghề đăng ký thành từng ngành, giữ thứ tự trong ô.
    """
    text = text or ""
    matches = list(INDUSTRY_CODE_PATTERN.finditer(text))
    registered_industries = []
    for index, match in enumerate(matches):
        name_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        name = text[match.end():name_end].strip().rstrip(";").strip()
        registered_industries.append(
            RegisteredIndustry(
                code=match.group(1),
                name=name,
                is_marked_main=bool(match.group(2)),
            )
        )

    return registered_industries


def find_main_industry(
    registered_industries: list[RegisteredIndustry],
    main_industry_name: str,
) -> Optional[RegisteredIndustry]:
    """
    Ngành chính theo thứ tự ưu tiên:
    ngành có nhãn "(Chính)"; ngành trùng tên với cột "Ngành nghề chính";
    không có cả hai thì ngành đứng đầu (nguồn liệt kê ngành chính trước).
    """
    if not registered_industries:
        return None

    for registered_industry in registered_industries:
        if registered_industry.is_marked_main:
            return registered_industry

    main_industry_key = name_key(main_industry_name)
    if main_industry_key:
        for registered_industry in registered_industries:
            if name_key(registered_industry.name) == main_industry_key:
                return registered_industry

    return registered_industries[0]


def name_key(
    name: str,
) -> str:
    """
    Khóa so tên ngành: chữ thường, gộp khoảng trắng.
    """
    return " ".join((name or "").split()).casefold()


def normalize_code_filter(
    code_filter: str,
) -> str:
    """
    Chuẩn hóa mã cần lọc: " C3250 " -> "3250". Mã có 2–7 chữ số; mã ngắn lọc cả nhóm ngành
    (vd. "325" khớp 3250, 32500). Mã sai định dạng thì báo ValueError.
    """
    match = CODE_FILTER_PATTERN.fullmatch((code_filter or "").strip())
    if not match:
        raise ValueError(f'Mã VSIC không hợp lệ: "{code_filter}" (cần 2–7 chữ số, vd. 3250)')

    return match.group(1)


def is_code_matched(
    code: str,
    code_filters: list[str],
) -> bool:
    """
    Mã ngành khớp khi bắt đầu bằng một mã cần lọc (mã cấp 5 như 32500 thuộc mã cấp 4 là 3250).
    """
    return any(code.startswith(code_filter) for code_filter in code_filters)
