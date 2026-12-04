"""
Luồng cào theo ngành: danh mục ngành -> danh sách công ty từng ngành (cả nước, xen kẽ từng trang)
-> các nguồn bổ sung như cào theo tỉnh -> gộp trùng, ghi CSV.
"""

import logging
from typing import Optional

from lead_crawler.models import Company
from lead_crawler.pipeline import (
    Settings,
    build_enrichment_sources,
    build_http_client,
    enrich_company,
    finalize_contacts,
)
from lead_crawler.provinces import province_from_address
from lead_crawler.sources.infodoanhnghiep import InfoDoanhNghiepSource
from lead_crawler.sources.infodoanhnghiep_nganh import (
    PROGRESS_FILE_NAME,
    fetch_industry_index,
    iter_industry_companies,
)
from lead_crawler.sources.tratencongty import TraTenCongTySource
from lead_crawler.storage import CsvStore

logger = logging.getLogger(__name__)


def run_industry_crawl(
    settings: Settings,
    industries: dict[str, str],
    max_pages: Optional[int],
) -> int:
    """
    Cào các ngành trong industries (đường dẫn ngành -> tên; tên trùng đường dẫn thì lấy tên theo danh mục của site),
    tối đa max_pages trang mỗi ngành. Kết quả ghi vào settings.output_dir. Trả về số công ty mới ghi được.
    """
    http_client = build_http_client(settings)
    # Khởi tạo để đặt giãn cách request cho infodoanhnghiep.com (kể cả khi tắt trang chi tiết).
    InfoDoanhNghiepSource(
        http_client,
        settings.infodoanhnghiep_delay_seconds,
        False,
    )
    tra_ten_cong_ty_source = TraTenCongTySource(
        http_client,
        settings.tratencongty_delay_seconds,
        settings.tratencongty_fetch_detail,
        settings.tratencongty_search_by_name,
        {},
    )
    enrichment_sources = build_enrichment_sources(
        settings,
        http_client,
        tra_ten_cong_ty_source,
    )

    industries = dict(industries)
    industry_entries = {industry_entry.slug: industry_entry for industry_entry in fetch_industry_index(http_client)}
    if not industry_entries:
        logger.warning("Không đọc được danh mục ngành, không biết trước số trang (dừng khi hết công ty mới)")

    company_counts = {}
    for slug, industry_name in list(industries.items()):
        industry_entry = industry_entries.get(slug)
        if industry_entries and industry_entry is None:
            logger.warning("Ngành '%s' (%s) không còn trong danh mục của site, kiểm tra lại đường dẫn", industry_name, slug)

        if industry_entry is not None and industry_name == slug:
            industries[slug] = industry_entry.name

        company_counts[slug] = industry_entry.company_count if industry_entry else None

    known_total = sum(company_count or 0 for company_count in company_counts.values())
    logger.info(
        "Cào %d ngành, khoảng %s công ty (cả nước) | Nguồn bổ sung: %s | Kết quả: %s",
        len(industries),
        f"{known_total:,}",
        ", ".join(enrichment_source.name for enrichment_source in enrichment_sources) or "không",
        settings.output_dir / "companies.csv",
    )

    csv_store = CsvStore(
        settings.output_dir,
        settings.write_contacts_file,
    )
    written_count = 0
    try:
        industry_companies = iter_industry_companies(
            http_client,
            industries,
            company_counts,
            max_pages,
            settings.output_dir / PROGRESS_FILE_NAME,
        )
        for industry_name, company in industry_companies:
            if csv_store.is_known(company):
                continue

            contact_persons = enrich_company(
                company,
                enrichment_sources,
            )
            complete_company(
                company,
                industry_name,
            )
            if csv_store.is_known(company):
                logger.info("  Bỏ qua (đã có, MST %s): %s", company.tax_code or "-", company.company_name)
                csv_store.remember(company)
                continue

            contact_persons = finalize_contacts(
                company,
                contact_persons,
            )
            csv_store.write(
                company,
                contact_persons,
            )
            written_count += 1
            logger.info(
                "  [%d] %s | %s | MST %s | SĐT %s | nguồn: %s",
                written_count,
                company.company_name,
                company.city or "-",
                company.tax_code or "-",
                company.phone or "-",
                ", ".join(company.sources),
            )

            if settings.max_companies and written_count >= settings.max_companies:
                logger.info("Đã đạt giới hạn %d công ty", settings.max_companies)
                break
    finally:
        csv_store.close()

    return written_count


def complete_company(
    company: Company,
    industry_name: str,
) -> None:
    """
    Sau khi tra các nguồn: điền địa chỉ / ngành chính còn trống, lấy Tỉnh/TP từ địa chỉ (tỉnh mới).
    """
    company.set_if_empty("address", company.registered_address)
    company.set_if_empty("industry", industry_name)
    company.city = (
        province_from_address(company.address)
        or province_from_address(company.registered_address)
        or company.city
    )
