"""
infodoanhnghiep.com: danh mục ngành (https://infodoanhnghiep.com/nganh/) và danh sách công ty của từng ngành
(/nganh/<ngành>/trang-N/, cả nước, 20 công ty / trang, mới lên trước). Dùng chung hàm duyệt danh sách,
file tiến độ và cách đọc trang danh sách với danh sách theo tỉnh (infodoanhnghiep.py).
"""

import logging
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

from lead_crawler.html_soup import make_soup
from lead_crawler.http_client import HttpClient
from lead_crawler.models import Company
from lead_crawler.provinces import province_from_address
from lead_crawler.sources.infodoanhnghiep import (
    BASE_URL,
    TAX_CODE_SOURCE_INFODOANHNGHIEP,
    InfoDoanhNghiepSource,
    iter_interleaved_listings,
    iter_listing_pages,
    read_done_pages,
)
from lead_crawler.text_utils import clean_text, to_ascii_key

logger = logging.getLogger(__name__)

INDUSTRY_INDEX_URL = BASE_URL + "/nganh/"
COMPANIES_PER_PAGE = 20
# File lưu trang đã xong của từng ngành (trong thư mục kết quả), chạy lại thì đọc tiếp.
PROGRESS_FILE_NAME = "tien_do_nganh.json"

SCAN_AREA = "Cả nước"
SEARCH_CATEGORY_PREFIX = "Ngành (infodoanhnghiep): "
MATCHED_BY = "Địa chỉ (danh sách theo ngành)"


@dataclass
class IndustryEntry:
    """
    Một ngành trong danh mục: đường dẫn (phần sau /nganh/), tên, số công ty (None nếu không đọc được).
    """

    slug: str
    name: str
    company_count: Optional[int]


def parse_industry_index(
    index_html: str,
) -> list[IndustryEntry]:
    """
    Đọc danh mục ngành: mỗi ngành là link /nganh/<đường dẫn>/ có span.industry-name và span.industry-count.
    """
    industry_entries: dict[str, IndustryEntry] = {}
    for link in make_soup(index_html).select('a[href*="/nganh/"]'):
        name_tag = link.select_one(".industry-name")
        if name_tag is None:
            continue

        slug = link["href"].split("/nganh/", 1)[1].strip("/")
        if not slug or "/" in slug or slug in industry_entries:
            continue

        count_tag = link.select_one(".industry-count")
        count_text = re.sub(r"[^\d]", "", count_tag.get_text()) if count_tag else ""
        industry_entries[slug] = IndustryEntry(
            slug=slug,
            name=clean_text(name_tag.get_text(" ")).rstrip(";").strip(),
            company_count=int(count_text) if count_text else None,
        )

    return list(industry_entries.values())


def fetch_industry_index(
    http_client: HttpClient,
) -> list[IndustryEntry]:
    """
    Tải và đọc danh mục ngành; lỗi thì trả về [].
    """
    index_html = http_client.get_text(
        INDUSTRY_INDEX_URL,
        wait_if_rate_limited=True,
    )
    if index_html is None:
        return []

    return parse_industry_index(index_html)


def find_industries(
    industry_entries: list[IndustryEntry],
    keyword: str,
) -> list[IndustryEntry]:
    """
    Các ngành có tên chứa từ khóa (không phân biệt dấu, hoa thường).
    """
    keyword_key = to_ascii_key(keyword)

    return [
        industry_entry
        for industry_entry in industry_entries
        if keyword_key in to_ascii_key(industry_entry.name)
    ]


def last_page_number(
    company_count: Optional[int],
    max_pages: Optional[int],
) -> Optional[int]:
    """
    Trang cuối cần đọc: theo số công ty của ngành (site chuyển trang quá cuối về trang 1) và giới hạn max_pages.
    """
    page_limits = [page_limit for page_limit in (max_pages,) if page_limit]
    if company_count is not None:
        page_limits.append(max(math.ceil(company_count / COMPANIES_PER_PAGE), 1))

    return min(page_limits) if page_limits else None


def iter_industry_companies(
    http_client: HttpClient,
    industries: dict[str, str],
    company_counts: dict[str, Optional[int]],
    max_pages: Optional[int],
    progress_path: Optional[Path],
) -> Iterator[tuple[str, Company]]:
    """
    Duyệt danh sách các ngành xen kẽ (trang 1 mọi ngành, rồi trang 2...), trả về (tên ngành, công ty).
    industries: đường dẫn ngành -> tên; company_counts: đường dẫn ngành -> số công ty (để biết trang cuối).
    Mỗi trang xử lý xong thì ghi vào progress_path; chạy lại đọc tiếp từ trang sau đó.
    """
    done_pages = read_done_pages(progress_path)
    if done_pages:
        logger.info("[ngành] đọc tiếp sau trang đã xong (%s): %s", progress_path.name, done_pages)

    industry_pages: dict[str, Iterator[tuple[int, list[tuple[str, Company]]]]] = {}
    for slug, industry_name in industries.items():
        first_page = done_pages.get(slug, 0) + 1
        last_page = last_page_number(
            company_counts.get(slug),
            max_pages,
        )
        if last_page is not None and first_page > last_page:
            logger.info("[ngành] %s: đã xong %d trang, bỏ qua", industry_name, last_page)
            continue

        industry_pages[slug] = iter_industry_pages(
            http_client,
            slug,
            industry_name,
            first_page,
            last_page,
        )

    yield from iter_interleaved_listings(
        http_client,
        industry_pages,
        done_pages,
        progress_path,
    )


def iter_industry_pages(
    http_client: HttpClient,
    slug: str,
    industry_name: str,
    first_page: int,
    last_page: Optional[int],
) -> Iterator[tuple[int, list[tuple[str, Company]]]]:
    """
    Từng trang danh sách của một ngành: (số trang, [(tên ngành, công ty)]).
    """
    listing_pages = iter_listing_pages(
        http_client,
        industry_name,
        f"nganh/{slug}",
        first_page,
        last_page,
    )
    for page_number, listing_items in listing_pages:
        companies = [
            (industry_name, company_from_industry_listing(listing_item, industry_name))
            for listing_item in listing_items
        ]
        yield page_number, companies


def company_from_industry_listing(
    listing_item: dict[str, str],
    industry_name: str,
) -> Company:
    """
    Tạo Company từ một dòng trong danh sách theo ngành; Tỉnh/TP lấy từ địa chỉ (đổi tỉnh cũ sang tỉnh mới).
    """
    license_date = listing_item["license_date"]
    address = listing_item["address"]

    return Company(
        record_id=f"info:{listing_item['tax_code']}",
        discovered_by=InfoDoanhNghiepSource.name,
        company_name=listing_item["name"],
        legal_name=listing_item["name"],
        tax_code=listing_item["tax_code"],
        tax_code_source=TAX_CODE_SOURCE_INFODOANHNGHIEP,
        address=address,
        registered_address=address,
        license_date=license_date,
        founded_year=license_date[-4:] if license_date else "",
        city=province_from_address(address),
        target_city=SCAN_AREA,
        matched_by=MATCHED_BY,
        search_category=SEARCH_CATEGORY_PREFIX + industry_name,
        infodoanhnghiep_url=listing_item["url"],
        crawled_at=date.today().isoformat(),
    )
