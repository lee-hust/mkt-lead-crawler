"""
Cào doanh nghiệp theo ngành trên infodoanhnghiep.com, cả nước (mặc định 17 ngành y tế trong config_nganh.py).
Kết quả ghi riêng vào cao_theo_nganh/output/ (companies.csv cùng bộ cột với cào theo tỉnh), không đụng output/.
Logic ở lead_crawler/industry_pipeline.py và lead_crawler/sources/infodoanhnghiep_nganh.py.
PyCharm: Run file này; dòng lệnh (ở thư mục dự án): python cao_theo_nganh/cao_theo_nganh.py --help.
"""

import argparse
import logging
import signal
import sys
from pathlib import Path
from typing import Optional

FOLDER_DIR = Path(__file__).resolve().parent
PROJECT_DIR = FOLDER_DIR.parent
# Chạy thẳng file này thì Python chỉ thấy thư mục cao_theo_nganh: thêm thư mục dự án để import được lead_crawler.
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(1, str(PROJECT_DIR))

import config_nganh  # noqa: E402
from lead_crawler.industry_pipeline import run_industry_crawl  # noqa: E402
from lead_crawler.pipeline import Settings, build_http_client  # noqa: E402
from lead_crawler.runtime import (  # noqa: E402
    acquire_run_lock,
    handle_stop_signal,
    setup_logging,
    use_utf8_console,
)
from lead_crawler.sources.infodoanhnghiep_nganh import fetch_industry_index, find_industries  # noqa: E402

logger = logging.getLogger("cao_theo_nganh")

# Thư mục kết quả của cào theo tỉnh: không cho ghi vào để khỏi lẫn / mất dữ liệu đã cào.
PROTECTED_OUTPUT_DIRS = [
    PROJECT_DIR / "output",
    PROJECT_DIR / "output_server",
    PROJECT_DIR / "output_cu",
]


def parse_args() -> argparse.Namespace:
    """
    Đọc tham số dòng lệnh; tham số nào không truyền thì lấy theo config_nganh.py.
    """
    argument_parser = argparse.ArgumentParser(description="Cào doanh nghiệp theo ngành trên infodoanhnghiep.com")
    argument_parser.add_argument(
        "--industries",
        nargs="+",
        metavar="DUONG_DAN_NGANH",
        help="Đường dẫn ngành (phần sau infodoanhnghiep.com/nganh/), thay danh sách INDUSTRIES trong config_nganh.py",
    )
    argument_parser.add_argument(
        "--list-industries",
        nargs="?",
        const="",
        metavar="TU_KHOA",
        help='Chỉ in danh mục ngành trên site có chứa từ khóa (không phân biệt dấu), vd. "y tế", rồi thoát',
    )
    argument_parser.add_argument("--max-pages", type=int, help="Số trang tối đa mỗi ngành (20 công ty / trang)")
    argument_parser.add_argument("--max-companies", type=int, help="Dừng sau N doanh nghiệp")
    argument_parser.add_argument(
        "--output",
        help="Thư mục kết quả, tương đối so với thư mục cao_theo_nganh (mặc định: output)",
    )
    argument_parser.add_argument("--no-infodoanhnghiep", action="store_true", help="Không đọc trang chi tiết infodoanhnghiep")
    argument_parser.add_argument("--no-doanhnghiep-biz", action="store_true", help="Không tra doanhnghiep.biz (số điện thoại)")
    argument_parser.add_argument("--no-registry", action="store_true", help="Không tra tratencongty.com")
    argument_parser.add_argument("--no-website", action="store_true", help="Không đọc website công ty")
    argument_parser.add_argument("--contacts-file", action="store_true", help="Ghi thêm contacts.csv")

    return argument_parser.parse_args()


def resolve_output_dir(
    output_text: Optional[str],
) -> Path:
    """
    Thư mục kết quả (tương đối thì tính từ thư mục cao_theo_nganh); trùng thư mục của cào theo tỉnh thì dừng.
    """
    output_dir = Path(output_text or config_nganh.OUTPUT_DIR)
    if not output_dir.is_absolute():
        output_dir = FOLDER_DIR / output_dir

    output_dir = output_dir.resolve()
    if output_dir in [protected_dir.resolve() for protected_dir in PROTECTED_OUTPUT_DIRS]:
        sys.exit(f"Không ghi vào {output_dir}: đó là thư mục kết quả của cào theo tỉnh. Chọn thư mục khác.")

    return output_dir


def build_settings(
    arguments: argparse.Namespace,
) -> Settings:
    """
    Gộp config_nganh.py với tham số dòng lệnh thành Settings của lead_crawler (không quét theo tỉnh).
    """
    return Settings(
        cities={},
        discovery_sources=[],
        max_companies=arguments.max_companies or config_nganh.MAX_COMPANIES,
        use_vietqr_tax_lookup=False,
        use_infodoanhnghiep=config_nganh.USE_INFODOANHNGHIEP and not arguments.no_infodoanhnghiep,
        infodoanhnghiep_delay_seconds=config_nganh.INFODOANHNGHIEP_DELAY_SECONDS,
        use_doanhnghiep_biz=config_nganh.USE_DOANHNGHIEP_BIZ and not arguments.no_doanhnghiep_biz,
        doanhnghiep_biz_delay_seconds=config_nganh.DOANHNGHIEP_BIZ_DELAY_SECONDS,
        use_tratencongty=config_nganh.USE_TRATENCONGTY and not arguments.no_registry,
        tratencongty_fetch_detail=config_nganh.TRATENCONGTY_FETCH_DETAIL,
        tratencongty_search_by_name=config_nganh.TRATENCONGTY_SEARCH_BY_NAME,
        enrich_from_website=config_nganh.ENRICH_FROM_WEBSITE and not arguments.no_website,
        tratencongty_delay_seconds=config_nganh.TRATENCONGTY_DELAY_SECONDS,
        website_delay_seconds=config_nganh.WEBSITE_DELAY_SECONDS,
        website_max_pages=config_nganh.WEBSITE_MAX_PAGES,
        request_timeout_seconds=config_nganh.REQUEST_TIMEOUT_SECONDS,
        max_retries=config_nganh.MAX_RETRIES,
        user_agent=config_nganh.USER_AGENT,
        output_dir=resolve_output_dir(arguments.output),
        write_contacts_file=config_nganh.WRITE_CONTACTS_FILE or arguments.contacts_file,
    )


def print_industries(
    settings: Settings,
    keyword: str,
) -> int:
    """
    In các ngành trên site có chứa từ khóa: số công ty | đường dẫn | tên ngành.
    """
    industry_entries = fetch_industry_index(build_http_client(settings))
    if not industry_entries:
        print("Không đọc được danh mục ngành https://infodoanhnghiep.com/nganh/")

        return 1

    matched_entries = find_industries(
        industry_entries,
        keyword,
    )
    for industry_entry in matched_entries:
        company_count = f"{industry_entry.company_count:,}" if industry_entry.company_count is not None else "?"
        print(f'{company_count:>8} | "{industry_entry.slug}" | {industry_entry.name}')

    print(f"{len(matched_entries)} / {len(industry_entries)} ngành khớp từ khóa \"{keyword}\"")

    return 0


def main() -> int:
    """
    Chạy chương trình; trả về mã thoát (0 = thành công).
    """
    use_utf8_console()
    arguments = parse_args()
    settings = build_settings(arguments)
    if arguments.list_industries is not None:
        return print_industries(
            settings,
            arguments.list_industries,
        )

    industries = dict(config_nganh.INDUSTRIES)
    if arguments.industries:
        slugs = [slug.strip("/") for slug in arguments.industries]
        industries = {slug: config_nganh.INDUSTRIES.get(slug, slug) for slug in slugs}

    setup_logging(settings.output_dir)
    signal.signal(signal.SIGTERM, handle_stop_signal)

    # Giữ biến run_lock tới hết hàm main: file còn mở thì khóa còn hiệu lực.
    run_lock = acquire_run_lock(settings.output_dir)
    if run_lock is None:
        logger.error("Đang có một lần chạy khác dùng thư mục %s, thoát.", settings.output_dir)

        return 2

    try:
        written_count = run_industry_crawl(
            settings,
            industries,
            arguments.max_pages or config_nganh.MAX_PAGES_PER_INDUSTRY,
        )
    except KeyboardInterrupt:
        logger.warning("Đã dừng. Chạy lại để tiếp tục từ chỗ dừng.")

        return 130

    logger.info("Xong. Ghi mới %d doanh nghiệp vào %s", written_count, settings.output_dir / "companies.csv")

    return 0


if __name__ == "__main__":
    sys.exit(main())
