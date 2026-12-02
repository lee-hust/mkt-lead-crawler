"""
Lọc companies.csv theo mã ngành VSIC, ghi ra file CSV mới (giữ nguyên các cột, thêm 2 cột cuối).
PyCharm: Run file này (lọc theo DEFAULT_CODES); dòng lệnh: python loc_du_lieu/loc_theo_vsic.py --help.
"""

import argparse
import csv
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from vsic import (
    MAIN_INDUSTRY_COLUMN,
    REGISTERED_INDUSTRIES_COLUMN,
    find_main_industry,
    is_code_matched,
    normalize_code_filter,
    parse_registered_industries,
)

PROJECT_DIR = Path(__file__).resolve().parent.parent

# Mã cần lọc khi không truyền mã nào (Run thẳng trong PyCharm)
DEFAULT_CODES = ["3250"]

# Không truyền --input: lấy file đầu tiên có trong danh sách
# (output_server = file tải từ server về máy; output = file cào tại chỗ, trên server là /app/output).
DEFAULT_INPUT_PATHS = [
    PROJECT_DIR / "output_server" / "companies.csv",
    PROJECT_DIR / "output" / "companies.csv",
]

# utf-8-sig thêm BOM để Excel mở CSV tiếng Việt không lỗi font (giống file companies.csv)
CSV_ENCODING = "utf-8-sig"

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


def parse_args() -> argparse.Namespace:
    """
    Đọc tham số dòng lệnh.
    """
    argument_parser = argparse.ArgumentParser(description="Lọc doanh nghiệp theo mã ngành VSIC trong companies.csv")
    argument_parser.add_argument(
        "codes",
        nargs="*",
        help=f"Mã VSIC cần lọc, nhiều mã cách nhau dấu cách; mã ngắn lọc cả nhóm (vd. 325). Mặc định: {' '.join(DEFAULT_CODES)}",
    )
    argument_parser.add_argument(
        "--input",
        help="File companies.csv cần lọc. Mặc định: output_server/companies.csv, không có thì output/companies.csv",
    )
    argument_parser.add_argument(
        "--output",
        help="File kết quả. Mặc định: loc_vsic_<mã>.csv cạnh file đầu vào",
    )
    argument_parser.add_argument(
        "--main-only",
        action="store_true",
        help="Chỉ lấy công ty có mã cần lọc là ngành chính",
    )

    return argument_parser.parse_args()


def default_input_path() -> Optional[Path]:
    """
    File đầu vào mặc định: file đầu tiên tồn tại trong DEFAULT_INPUT_PATHS.
    """
    for input_path in DEFAULT_INPUT_PATHS:
        if input_path.exists():
            return input_path

    return None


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
    Đọc lần lượt từng dòng (không nạp cả file vào RAM), ghi các công ty có mã ngành khớp.
    """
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


def main() -> int:
    """
    Chạy lọc và in tóm tắt.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    # Ô ngành nghề có thể dài hơn giới hạn mặc định 128 KB của module csv
    csv.field_size_limit(2**31 - 1)

    arguments = parse_args()
    try:
        code_filters = list(dict.fromkeys(normalize_code_filter(code) for code in arguments.codes or DEFAULT_CODES))
    except ValueError as error:
        print(error)

        return 2

    input_path = Path(arguments.input) if arguments.input else default_input_path()
    if input_path is None or not input_path.exists():
        print(f"Không thấy file đầu vào: {input_path or ', '.join(str(path) for path in DEFAULT_INPUT_PATHS)}")

        return 1

    output_path = Path(arguments.output) if arguments.output else default_output_path(input_path, code_filters, arguments.main_only)
    if output_path.resolve() == input_path.resolve():
        print("File kết quả trùng file đầu vào, hãy chọn tên khác cho --output")

        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    mode_text = "chỉ ngành chính" if arguments.main_only else "ngành chính hoặc ngành phụ"
    print(f"Đọc {input_path}")
    print(f"Lọc mã VSIC {', '.join(code_filters)} ({mode_text})...")
    try:
        filter_summary = filter_companies(input_path, output_path, code_filters, arguments.main_only)
    except PermissionError:
        print(f"Không ghi được {output_path}: file đang mở (Excel?), đóng file rồi chạy lại")

        return 1
    except ValueError as error:
        print(error)

        return 1

    print(f"Tổng số công ty trong file:      {filter_summary.row_count:,}")
    print(f"  không có mã VSIC (bỏ qua):     {filter_summary.no_code_row_count:,}")
    print(f"Có mã {', '.join(code_filters)}:                  {filter_summary.matched_row_count:,}")
    print(f"  trong đó là ngành chính:       {filter_summary.main_industry_row_count:,}")
    print(f"Đã ghi {filter_summary.written_row_count:,} công ty vào {output_path}")
    for province, count in filter_summary.province_counter.most_common():
        print(f"  {province}: {count:,}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
