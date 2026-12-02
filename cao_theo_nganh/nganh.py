"""
Danh sách công ty theo ngành trên infodoanhnghiep.com (https://infodoanhnghiep.com/nganh/<ngành>/trang-N/, cả nước,
20 công ty / trang, mới lên trước): đọc danh mục ngành, duyệt xen kẽ các ngành từng trang, tạo Company để chạy
qua các nguồn bổ sung có sẵn của tool. Dùng lại hàm đọc trang danh sách và file tiến độ của lead_crawler, không sửa.
"""

import logging
import math
import re
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

from lead_crawler.html_soup import make_soup
from lead_crawler.http_client import HttpClient
from lead_crawler.models import Company
from lead_crawler.sources.infodoanhnghiep import (
    BASE_URL,
    HOST,
    TAX_CODE_SOURCE_INFODOANHNGHIEP,
    InfoDoanhNghiepSource,
    InfoPage,
    parse_listing_page,
    read_done_pages,
    save_done_pages,
)
from lead_crawler.text_utils import clean_text

from tinh_thanh import province_from_address

logger = logging.getLogger(__name__)

INDUSTRY_INDEX_URL = BASE_URL + "/nganh/"
COMPANIES_PER_PAGE = 20
# Số trang lỗi liên tiếp thì dừng ngành đó.
MAX_FAILED_PAGES = 3
# File lưu trang đã xong của từng ngành (trong thư mục kết quả), chạy lại thì đọc tiếp.
PROGRESS_FILE_NAME = "tien_do_nganh.json"

SCAN_AREA = "Cả nước"
SEARCH_CATEGORY_PREFIX = "Ngành (infodoanhnghiep): "
MATCHED_BY = "Địa chỉ (danh sách theo ngành)"


class InfoDoanhNghiepAddressSource(InfoDoanhNghiepSource):
    """
    Như InfoDoanhNghiepSource, thêm địa chỉ cho công ty cũ: trang chi tiết của các công ty này không có ô "Địa chỉ"
    mà có "Địa chỉ (trước sáp nhập)" và "Địa chỉ (sau sáp nhập - tham khảo)", lớp gốc không đọc hai ô đó.
    """

    def _apply(
        self,
        company: Company,
        info_page: InfoPage,
    ) -> None:
        """
        Điền như lớp gốc, rồi lấy địa chỉ đăng ký = địa chỉ trước sáp nhập, địa chỉ = địa chỉ sau sáp nhập (tỉnh mới).
        """
        super()._apply(
            company,
            info_page,
        )
        old_address = info_page.values.get("dia-chi-truoc-sap-nhap", "")
        new_address = info_page.values.get("dia-chi-sau-sap-nhap-tham-khao", "")
        company.set_if_empty("registered_address", old_address or new_address)
        company.set_if_empty("address", new_address or old_address)


@dataclass
class IndustryEntry:
    """
    Một ngành trong danh mục https://infodoanhnghiep.com/nganh/: đường dẫn, tên, số công ty (None nếu không đọc được).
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


def industry_page_url(
    slug: str,
    page_number: int,
) -> str:
    """
    Link trang danh sách N của một ngành (trang 1 không có /trang-1/).
    """
    page_path = f"trang-{page_number}/" if page_number > 1 else ""

    return f"{INDUSTRY_INDEX_URL}{slug}/{page_path}"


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
    Mỗi trang xử lý xong thì ghi vào progress_path; chạy lại đọc tiếp từ trang sau đó.
    """
    done_pages = read_done_pages(progress_path)
    if done_pages:
        logger.info("[ngành] đọc tiếp sau trang đã xong (%s): %s", progress_path.name, done_pages)

    industry_page_iterators = deque()
    for slug, industry_name in industries.items():
        first_page = done_pages.get(slug, 0) + 1
        last_page = last_page_number(
            company_counts.get(slug),
            max_pages,
        )
        if last_page is not None and first_page > last_page:
            logger.info("[ngành] %s: đã xong %d trang, bỏ qua", industry_name, last_page)
            continue

        industry_page_iterators.append(
            iter_industry_pages(
                http_client,
                slug,
                industry_name,
                first_page,
                last_page,
            )
        )

    while industry_page_iterators and not http_client.is_blocked(HOST):
        industry_page_iterator = industry_page_iterators.popleft()
        industry_page = next(industry_page_iterator, None)
        if industry_page is None:
            continue

        slug, industry_name, page_number, companies = industry_page
        for company in companies:
            yield industry_name, company

        # Tới đây thì mọi công ty của trang đã được xử lý xong.
        done_pages[slug] = page_number
        save_done_pages(
            progress_path,
            done_pages,
        )
        industry_page_iterators.append(industry_page_iterator)


def iter_industry_pages(
    http_client: HttpClient,
    slug: str,
    industry_name: str,
    first_page: int,
    last_page: Optional[int],
) -> Iterator[tuple[str, str, int, list[Company]]]:
    """
    Từng trang danh sách của một ngành: (đường dẫn, tên ngành, số trang, công ty). Dừng ở last_page, khi gặp trang
    toàn công ty đã gặp hoặc MAX_FAILED_PAGES trang lỗi liên tiếp.
    """
    seen_tax_codes: set[str] = set()
    failed_count = 0
    page_number = first_page
    while last_page is None or page_number <= last_page:
        page_html = http_client.get_text(
            industry_page_url(slug, page_number),
            wait_if_rate_limited=True,
        )
        if page_html is None:
            failed_count += 1
            if http_client.is_blocked(HOST) or failed_count >= MAX_FAILED_PAGES:
                logger.info("[ngành] %s: không đọc được trang %d, dừng ngành này", industry_name, page_number)

                return

            page_number += 1
            continue

        failed_count = 0
        listing_items = [
            listing_item
            for listing_item in parse_listing_page(page_html)
            if listing_item["tax_code"] not in seen_tax_codes
        ]
        if not listing_items:
            logger.info("[ngành] %s trang %d không có công ty mới, dừng ngành này", industry_name, page_number)

            return

        seen_tax_codes.update(listing_item["tax_code"] for listing_item in listing_items)
        logger.info(
            "[ngành] %s trang %d/%s: %d công ty",
            industry_name,
            page_number,
            last_page or "?",
            len(listing_items),
        )
        companies = [
            company_from_industry_listing(
                listing_item,
                industry_name,
            )
            for listing_item in listing_items
        ]
        yield slug, industry_name, page_number, companies

        page_number += 1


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
