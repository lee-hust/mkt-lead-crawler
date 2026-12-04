"""
Lọc companies.csv theo mã ngành VSIC, ghi ra file CSV mới: giữ nguyên các cột, thêm 2 cột cuối
(mã khớp, có phải ngành chính không). Đọc lần lượt từng dòng, không nạp cả file vào RAM.
"""

import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from lead_crawler.storage import CSV_ENCODING
from lead_crawler.vsic import (
    MAIN_INDUSTRY_COLUMN,
    REGISTERED_INDUSTRIES_COLUMN,
    find_main_industry,
    is_code_matched,
    parse_registered_industries,
)

MATCHED_CODES_COLUMN = "Mã VSIC khớp lọc"
IS_MAIN_INDUSTRY_COLUMN = "Là ngành chính"
PROVINCE_COLUMN = "Tỉnh/TP"


@dataclass
class FilterSummary:
    """
    Số liệu sau khi lọc.
    """

    row_count: int = 0
    no_code_row_count: int = 0
    matched_row_count: int = 0
    main_industry_row_count: int = 0
    written_row_count: int = 0
    province_counter: Counter = field(default_factory=Counter)


def default_output_path(
    input_path: Path,
    code_filters: list[str],
    main_only: bool,
) -> Path:
    """
    loc_vsic_3250.csv (thêm _nganh_chinh khi chỉ lấy ngành chính), cạnh file đầu vào.
    """
    suffix = "_nganh_chinh" if main_only else ""

    return input_path.with_name(f"loc_vsic_{'_'.join(code_filters)}{suffix}.csv")


def filter_companies(
    input_path: Path,
    output_path: Path,
    code_filters: list[str],
    main_only: bool,
) -> FilterSummary:
    """
    Ghi các công ty có mã ngành khớp code_filters (main_only: chỉ khi mã đó là ngành chính) vào output_path.
    File đầu vào thiếu cột ngành nghề đăng ký thì báo ValueError.
    """
    # Ô ngành nghề có thể dài hơn giới hạn mặc định 128 KB của module csv
    csv.field_size_limit(2**31 - 1)
    filter_summary = FilterSummary()
    with (
        input_path.open("r", encoding=CSV_ENCODING, newline="") as input_file,
        output_path.open("w", encoding=CSV_ENCODING, newline="") as output_file,
    ):
        csv_reader = csv.reader(input_file)
        headers = next(csv_reader, None)
        if not headers or REGISTERED_INDUSTRIES_COLUMN not in headers:
            raise ValueError(f'File không có cột "{REGISTERED_INDUSTRIES_COLUMN}": {input_path}')

        registered_industries_index = headers.index(REGISTERED_INDUSTRIES_COLUMN)
        main_industry_index = headers.index(MAIN_INDUSTRY_COLUMN) if MAIN_INDUSTRY_COLUMN in headers else -1
        province_index = headers.index(PROVINCE_COLUMN) if PROVINCE_COLUMN in headers else -1

        csv_writer = csv.writer(output_file)
        csv_writer.writerow(headers + [MATCHED_CODES_COLUMN, IS_MAIN_INDUSTRY_COLUMN])

        for row in csv_reader:
            if not any(row):
                continue

            filter_summary.row_count += 1
            row = row + [""] * (len(headers) - len(row))
            registered_industries = parse_registered_industries(row[registered_industries_index])
            if not registered_industries:
                filter_summary.no_code_row_count += 1
                continue

            matched_industries = [
                registered_industry
                for registered_industry in registered_industries
                if is_code_matched(registered_industry.code, code_filters)
            ]
            if not matched_industries:
                continue

            main_industry_name = row[main_industry_index] if main_industry_index >= 0 else ""
            main_industry = find_main_industry(registered_industries, main_industry_name)
            is_main_industry = any(
                matched_industry is main_industry
                for matched_industry in matched_industries
            )
            filter_summary.matched_row_count += 1
            if is_main_industry:
                filter_summary.main_industry_row_count += 1

            if main_only and not is_main_industry:
                continue

            matched_codes = list(dict.fromkeys(matched_industry.code for matched_industry in matched_industries))
            csv_writer.writerow(row + ["; ".join(matched_codes), "Có" if is_main_industry else "Không"])
            filter_summary.written_row_count += 1
            province = row[province_index].strip() if province_index >= 0 else ""
            filter_summary.province_counter[province or "(trống)"] += 1

    return filter_summary
