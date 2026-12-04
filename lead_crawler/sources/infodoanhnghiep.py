"""
infodoanhnghiep.com: tìm công ty theo tỉnh/thành (địa giới mới, công ty mới lên trước) và tra theo MST
(tìm kiếm -> trang chi tiết) lấy dữ liệu thuế, số lao động, ngành nghề. Không lấy số tài khoản ngân hàng.
Danh sách theo ngành ở infodoanhnghiep_nganh.py, dùng chung các hàm duyệt danh sách ở đây.
"""

import json
import logging
import os
import re
from collections import deque
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Optional, TypeVar

from lead_crawler.html_soup import make_soup
from lead_crawler.http_client import HttpClient
from lead_crawler.models import TAX_CODE_SOURCE_WEBSITE, Company, ContactPerson
from lead_crawler.sources.base import EnrichmentSource
from lead_crawler.sources.vietqr import VietQrSource
from lead_crawler.text_utils import clean_text, is_same_company_name, to_ascii_key

logger = logging.getLogger(__name__)

HOST = "infodoanhnghiep.com"
BASE_URL = "https://infodoanhnghiep.com"
SEARCH_URL = BASE_URL + "/tim-kiem/auto/{tax_code}/"
DETAIL_HEADING = "thong-tin-chi-tiet"
INDUSTRY_HEADING = "nganh-nghe-kinh-doanh"
MAIN_INDUSTRY_MARK = "(Ngành chính)"
MAX_INDUSTRIES = 100
BRANCH_COUNT_PATTERN = re.compile(r"có\s+([\d.,]+)\s+chi nhánh", re.IGNORECASE)
DATE_PATTERN = re.compile(r"\d{2}/\d{2}/\d{4}")
TAX_CODE_SOURCE_INFODOANHNGHIEP = "infodoanhnghiep.com"
# Số trang danh sách lỗi liên tiếp thì dừng danh sách đó; file lưu trang đã xong của từng tỉnh (trong thư mục output).
MAX_FAILED_PAGES = 3
PROGRESS_FILE_NAME = "tien_do_infodoanhnghiep.json"

# Thứ trả về cho mỗi dòng của trang danh sách khi duyệt xen kẽ (Company, hoặc (tên ngành, Company) khi cào theo ngành).
ListingResult = TypeVar("ListingResult")


class InfoDoanhNghiepSource(EnrichmentSource):
    """
    Dữ liệu đăng ký thuế theo MST từ infodoanhnghiep.com.
    """

    name = "infodoanhnghiep.com"
    uses_tax_code = True

    def __init__(
        self,
        http_client: HttpClient,
        delay_seconds: float,
        wait_if_rate_limited: bool,
        overwrite_existing: bool = False,
    ):
        """
        overwrite_existing=True (giai đoạn 2): ghi đè trạng thái / tên quốc tế, trừ công ty đã có dữ liệu VietQR.
        """
        self.http_client = http_client
        self.wait_if_rate_limited = wait_if_rate_limited
        self.overwrite_existing = overwrite_existing
        http_client.set_host_delay(
            HOST,
            delay_seconds,
        )

    def is_blocked(self) -> bool:
        """
        Site đã từ chối truy cập trong lần chạy này chưa.
        """
        return self.http_client.is_blocked(HOST)

    def iter_companies(
        self,
        cities: dict[str, list[str]],
        province_paths: dict[str, str],
        max_pages: Optional[int],
        progress_path: Optional[Path] = None,
        max_pages_by_city: Optional[dict[str, int]] = None,
    ) -> Iterator[Company]:
        """
        Duyệt danh sách công ty (/<tỉnh>/trang-N/, 20 công ty / trang) xen kẽ các tỉnh: trang 1 mọi tỉnh, rồi trang 2...
        Tối đa max_pages_by_city[tỉnh] trang, tỉnh không có trong đó thì max_pages (None = không giới hạn).
        progress_path lưu trang đã xong của từng tỉnh, chạy lại thì đọc tiếp từ trang sau đó
        (danh sách mới lên trước nên không sót công ty cũ hơn).
        """
        done_pages = read_done_pages(progress_path)
        if done_pages:
            logger.info("[%s] đọc tiếp sau trang đã xong (%s): %s", self.name, progress_path.name, done_pages)

        city_pages: dict[str, Iterator[tuple[int, list[Company]]]] = {}
        city_max_pages: dict[str, Optional[int]] = {}
        for city_name in cities:
            province_path = province_paths.get(city_name)
            if not province_path:
                logger.warning("%s: chưa có đường dẫn tỉnh cho %s (thêm vào config.ALL_CITIES)", self.name, city_name)
                continue

            city_max_pages[city_name] = (max_pages_by_city or {}).get(city_name, max_pages)
            city_pages[city_name] = self._iter_city_pages(
                city_name,
                province_path,
                done_pages.get(city_name, 0) + 1,
                city_max_pages[city_name],
            )

        logger.info(
            "[%s] số trang tối đa: %s",
            self.name,
            ", ".join(f"{city_name} {pages or 'không giới hạn'}" for city_name, pages in city_max_pages.items()),
        )

        yield from iter_interleaved_listings(
            self.http_client,
            city_pages,
            done_pages,
            progress_path,
        )

    def _iter_city_pages(
        self,
        city_name: str,
        province_path: str,
        first_page: int,
        max_pages: Optional[int],
    ) -> Iterator[tuple[int, list[Company]]]:
        """
        Từng trang danh sách của một tỉnh: (số trang, công ty).
        """
        listing_pages = iter_listing_pages(
            self.http_client,
            city_name,
            province_path,
            first_page,
            max_pages,
        )
        for page_number, listing_items in listing_pages:
            yield page_number, [company_from_listing(listing_item, city_name) for listing_item in listing_items]

    def enrich(self, company: Company) -> list[ContactPerson]:
        """
        Tìm trang chi tiết theo MST rồi đọc dữ liệu đăng ký thuế. Site không có người liên hệ nên luôn trả về [].
        """
        tax_code = re.sub(r"[^\d\-]", "", company.tax_code or "")
        if not tax_code or self.is_blocked():
            return []

        detail_url = company.infodoanhnghiep_url or self._find_detail_url(tax_code)
        if not detail_url:
            return []

        detail_html = self.http_client.get_text(
            detail_url,
            wait_if_rate_limited=self.wait_if_rate_limited,
        )
        if detail_html is None:
            return []

        info_page = parse_detail_page(detail_html)
        page_tax_code = re.sub(r"[^\d\-]", "", info_page.values.get("ma-so-thue", ""))
        if page_tax_code and page_tax_code != tax_code:
            logger.info("  infodoanhnghiep: trang %s là của MST %s, không phải %s, bỏ qua", detail_url, page_tax_code, tax_code)

            return []

        legal_name = info_page.values.get("ten-doanh-nghiep", "")

        # MST đọc từ website chưa chắc là của công ty này (có thể là MST đơn vị làm web...), nên phải khớp tên mới nhận.
        if company.tax_code_source == TAX_CODE_SOURCE_WEBSITE:
            known_names = [company.legal_name, company.company_name, company.brand_name]
            if not any(is_same_company_name(legal_name, known_name) for known_name in known_names if known_name):
                logger.info("  MST %s trên website là của '%s' (infodoanhnghiep), không khớp, bỏ MST này", tax_code, legal_name)
                company.tax_code = ""
                company.tax_code_source = ""

                return []

        self._apply(
            company,
            info_page,
        )
        company.infodoanhnghiep_url = detail_url
        company.add_source(self.name)

        return []

    def _find_detail_url(self, tax_code: str) -> Optional[str]:
        """
        Tìm theo MST, chỉ nhận kết quả có đúng MST đó. Không thấy thì trả về None.
        """
        search_html = self.http_client.get_text(
            SEARCH_URL.format(tax_code=tax_code),
            wait_if_rate_limited=self.wait_if_rate_limited,
        )
        if search_html is None:
            return None

        return find_detail_url(
            search_html,
            tax_code,
        )

    def _apply(
        self,
        company: Company,
        info_page: "InfoPage",
    ) -> None:
        """
        Tên pháp lý / trạng thái / tên quốc tế ghi đè như VietQR (trừ khi đã có VietQR); trường khác chỉ điền khi trống.
        """
        values = info_page.values
        has_vietqr_data = VietQrSource.name in company.sources
        legal_name = values.get("ten-doanh-nghiep", "")
        if legal_name and not has_vietqr_data:
            company.legal_name = legal_name
        else:
            company.set_if_empty("legal_name", legal_name)

        is_overwrite = self.overwrite_existing and not has_vietqr_data
        tax_status = values.get("tinh-trang-nguoi-nop-thue") or values.get("tinh-trang-hoat-dong", "")
        international_name = values.get("ten-quoc-te", "")
        for attribute_name, value in (("tax_status", tax_status), ("international_name", international_name)):
            if is_overwrite and value:
                setattr(company, attribute_name, value)
            else:
                company.set_if_empty(attribute_name, value)

        company.set_if_empty("short_name", values.get("ten-giao-dich", ""))
        company.set_if_empty("tax_office", values.get("noi-dang-ky-quan-ly", ""))
        # Công ty cũ không có ô "Địa chỉ" mà có "Địa chỉ (trước sáp nhập)" và "Địa chỉ (sau sáp nhập - tham khảo)":
        # địa chỉ đăng ký = trước sáp nhập, địa chỉ = sau sáp nhập (tỉnh mới).
        old_address = values.get("dia-chi-truoc-sap-nhap", "")
        new_address = values.get("dia-chi-sau-sap-nhap-tham-khao", "")
        company.set_if_empty("registered_address", values.get("dia-chi") or old_address or new_address)
        company.set_if_empty("address", new_address or old_address)
        company.set_if_empty("license_date", values.get("ngay-cap-giay-phep", ""))
        company.set_if_empty("operating_since", values.get("ngay-bat-dau-hoat-dong", ""))
        company.set_if_empty("employee_count", re.sub(r"[^\d]", "", values.get("so-lao-dong", "")))
        company.set_if_empty("branch_count", info_page.branch_count)
        company.set_if_empty("registered_industries", "; ".join(info_page.industries[:MAX_INDUSTRIES]))
        company.set_if_empty("industry", info_page.main_industry)


class InfoPage:
    """
    Dữ liệu đọc được từ một trang chi tiết: các cặp nhãn / giá trị, ngành nghề, số chi nhánh.
    """

    def __init__(
        self,
        values: dict[str, str],
        industries: list[str],
        main_industry: str,
        branch_count: str,
    ):
        self.values = values
        self.industries = industries
        self.main_industry = main_industry
        self.branch_count = branch_count


def read_done_pages(progress_path: Optional[Path]) -> dict[str, int]:
    """
    Trang danh sách đã xong của từng tỉnh, {} nếu chưa có file hoặc file hỏng.
    """
    if progress_path is None or not progress_path.exists():
        return {}

    try:
        done_pages = json.loads(progress_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        logger.warning("Không đọc được %s (%s), đọc lại từ trang 1", progress_path.name, error)

        return {}

    return {city_name: int(page_number) for city_name, page_number in done_pages.items() if str(page_number).isdigit()}


def save_done_pages(
    progress_path: Optional[Path],
    done_pages: dict[str, int],
) -> None:
    """
    Ghi trang đã xong của từng tỉnh (ghi file tạm rồi thay, không hỏng file khi bị dừng giữa chừng).
    """
    if progress_path is None:
        return

    temporary_path = progress_path.with_name(progress_path.name + ".tmp")
    try:
        temporary_path.write_text(json.dumps(done_pages, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporary_path, progress_path)
    except OSError as error:
        logger.warning("Không ghi được %s (%s)", progress_path.name, error)


def listing_page_url(
    listing_path: str,
    page_number: int,
) -> str:
    """
    Link trang N của một danh sách, vd. "Ha-Noi" -> /Ha-Noi/trang-2/, "nganh/hoat-dong-y-te" -> /nganh/hoat-dong-y-te/.
    """
    page_path = f"trang-{page_number}/" if page_number > 1 else ""

    return f"{BASE_URL}/{listing_path}/{page_path}"


def iter_listing_pages(
    http_client: HttpClient,
    listing_label: str,
    listing_path: str,
    first_page: int,
    last_page: Optional[int],
) -> Iterator[tuple[int, list[dict[str, str]]]]:
    """
    Từng trang của một danh sách (theo tỉnh hoặc theo ngành, 20 công ty / trang): (số trang, các dòng công ty chưa gặp).
    Dừng sau last_page (None = không giới hạn), khi gặp trang toàn công ty đã gặp
    hoặc MAX_FAILED_PAGES trang lỗi liên tiếp.
    """
    seen_tax_codes: set[str] = set()
    failed_count = 0
    page_number = first_page
    while last_page is None or page_number <= last_page:
        page_html = http_client.get_text(
            listing_page_url(listing_path, page_number),
            wait_if_rate_limited=True,
        )
        if page_html is None:
            failed_count += 1
            if http_client.is_blocked(HOST) or failed_count >= MAX_FAILED_PAGES:
                logger.info("[%s] %s: không đọc được trang %d, dừng danh sách này", HOST, listing_label, page_number)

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
            logger.info("[%s] %s trang %d không có công ty mới, dừng danh sách này", HOST, listing_label, page_number)

            return

        seen_tax_codes.update(listing_item["tax_code"] for listing_item in listing_items)
        last_page_text = f"/{last_page}" if last_page else ""
        logger.info("[%s] %s trang %d%s: %d công ty", HOST, listing_label, page_number, last_page_text, len(listing_items))
        yield page_number, listing_items
        page_number += 1


def iter_interleaved_listings(
    http_client: HttpClient,
    listing_pages: dict[str, Iterator[tuple[int, list[ListingResult]]]],
    done_pages: dict[str, int],
    progress_path: Optional[Path],
) -> Iterator[ListingResult]:
    """
    Duyệt xen kẽ nhiều danh sách (khóa -> các trang): trang 1 mọi danh sách, rồi trang 2...
    Mỗi trang xử lý xong thì ghi done_pages[khóa] vào progress_path để lần sau đọc tiếp từ trang sau.
    """
    listing_page_iterators = deque(listing_pages.items())
    while listing_page_iterators and not http_client.is_blocked(HOST):
        listing_key, listing_page_iterator = listing_page_iterators.popleft()
        listing_page = next(listing_page_iterator, None)
        if listing_page is None:
            continue

        page_number, listing_results = listing_page
        yield from listing_results

        # Tới đây thì mọi công ty của trang đã được xử lý xong.
        done_pages[listing_key] = page_number
        save_done_pages(
            progress_path,
            done_pages,
        )
        listing_page_iterators.append((listing_key, listing_page_iterator))


def parse_listing_page(page_html: str) -> list[dict[str, str]]:
    """
    Đọc các khối công ty của trang danh sách: [{"name", "url", "tax_code", "license_date", "address"}].
    """
    listing_items = []
    for company_item in make_soup(page_html).select("div.company-item"):
        link = company_item.select_one("h3.company-name a[href]")
        item_text = clean_text(company_item.get_text(" "))
        tax_code_match = re.search(r"Mã số thuế:\s*([\d\-]+)", item_text)
        if link is None or tax_code_match is None:
            continue

        address_match = re.search(r"Địa chỉ:\s*(.+)$", item_text)
        date_match = DATE_PATTERN.search(item_text)
        listing_items.append(
            {
                "name": clean_text(link.get_text(" ")),
                "url": absolute_url(link["href"]),
                "tax_code": tax_code_match.group(1),
                "license_date": date_match.group(0) if date_match else "",
                "address": clean_text(address_match.group(1)) if address_match else "",
            }
        )

    return listing_items


def company_from_listing(
    listing_item: dict[str, str],
    city_name: str,
) -> Company:
    """
    Tạo Company từ một dòng trong danh sách theo tỉnh.
    """
    license_date = listing_item["license_date"]

    return Company(
        record_id=f"info:{listing_item['tax_code']}",
        discovered_by=InfoDoanhNghiepSource.name,
        company_name=listing_item["name"],
        legal_name=listing_item["name"],
        tax_code=listing_item["tax_code"],
        tax_code_source=TAX_CODE_SOURCE_INFODOANHNGHIEP,
        address=listing_item["address"],
        registered_address=listing_item["address"],
        license_date=license_date,
        founded_year=license_date[-4:] if license_date else "",
        city=city_name,
        target_city=city_name,
        matched_by="Danh sách theo tỉnh (địa giới mới)",
        search_category="Danh sách doanh nghiệp theo tỉnh (infodoanhnghiep)",
        infodoanhnghiep_url=listing_item["url"],
        crawled_at=date.today().isoformat(),
    )


def find_detail_url(
    search_html: str,
    tax_code: str,
) -> Optional[str]:
    """
    Trong trang kết quả tìm kiếm, lấy link trang chi tiết của kết quả có đúng MST.
    """
    beautiful_soup = make_soup(search_html)
    for company_item in beautiful_soup.select("div.company-item"):
        item_text = clean_text(company_item.get_text(" "))
        tax_code_match = re.search(r"Mã số thuế:\s*([\d\-]+)", item_text)
        link = company_item.select_one('a[href*="/thong-tin/"]')
        if tax_code_match and link and tax_code_match.group(1) == tax_code:
            return absolute_url(link["href"])

    return None


def parse_detail_page(detail_html: str) -> InfoPage:
    """
    Đọc khối "Thông tin chi tiết" và "Ngành nghề kinh doanh"; bỏ ô tài khoản ngân hàng.
    """
    beautiful_soup = make_soup(detail_html)
    for small_tag in beautiful_soup.select("small"):
        small_tag.decompose()

    values: dict[str, str] = {}
    industries: list[str] = []
    main_industry = ""
    for section in beautiful_soup.select("div.company-info-section"):
        heading = section.find("h2")
        heading_key = to_ascii_key(heading.get_text(" ")) if heading else ""
        pairs = read_cell_pairs(section)
        if heading_key == DETAIL_HEADING:
            for label, value in pairs:
                label_key = to_ascii_key(label)
                if label_key and value and not label_key.startswith("tk-ngan-hang") and label_key not in values:
                    values[label_key] = value
        elif heading_key == INDUSTRY_HEADING:
            for industry_code, industry_text in pairs:
                if not industry_code.isdigit():
                    continue

                is_main = MAIN_INDUSTRY_MARK in industry_text
                industry_name = clean_text(industry_text.replace(MAIN_INDUSTRY_MARK, ""))
                industries.append(f"{industry_code} {industry_name}")
                if is_main and not main_industry:
                    main_industry = industry_name

    branch_match = BRANCH_COUNT_PATTERN.search(clean_text(beautiful_soup.get_text(" ")))
    branch_count = re.sub(r"[^\d]", "", branch_match.group(1)) if branch_match else ""

    return InfoPage(
        values,
        industries,
        main_industry,
        branch_count,
    )


def read_cell_pairs(section) -> list[tuple[str, str]]:
    """
    Bảng dạng ô nối tiếp: ô nhãn (responsive-table-cell-head) rồi tới ô giá trị. Trả về [(nhãn, giá trị)].
    """
    pairs: list[tuple[str, str]] = []
    current_label: Optional[str] = None
    for cell in section.select("div.responsive-table-cell"):
        cell_text = clean_text(cell.get_text(" "))
        if "responsive-table-cell-head" in (cell.get("class") or []):
            current_label = cell_text.rstrip(":").strip()
            continue

        if current_label is not None:
            pairs.append((current_label, cell_text))
            current_label = None

    return pairs


def absolute_url(href: str) -> str:
    """
    Đổi link tương đối của site thành link đầy đủ.
    """
    if href.startswith("http"):
        return href

    return BASE_URL + "/" + href.lstrip("/")
