"""
Lọc companies.csv theo mã ngành VSIC, ghi ra file CSV mới (logic ở lead_crawler/vsic.py và lead_crawler/vsic_filter.py).
PyCharm: Run file này (lọc theo DEFAULT_CODES); dòng lệnh: python loc_du_lieu/loc_theo_vsic.py --help.
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

PROJECT_DIR = Path(__file__).resolve().parent.parent
# Chạy thẳng file này thì Python chỉ thấy thư mục loc_du_lieu: thêm thư mục dự án để import được lead_crawler.
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(1, str(PROJECT_DIR))

from lead_crawler.runtime import use_utf8_console  # noqa: E402
from lead_crawler.vsic import normalize_code_filter  # noqa: E402
from lead_crawler.vsic_filter import default_output_path, filter_companies  # noqa: E402

# Mã cần lọc khi không truyền mã nào (Run thẳng trong PyCharm)
DEFAULT_CODES = ["3250"]

# Không truyền --input: lấy file đầu tiên có trong danh sách
# (output_server = file tải từ server về máy; output = file cào tại chỗ, trên server là /app/output).
DEFAULT_INPUT_PATHS = [
    PROJECT_DIR / "output_server" / "companies.csv",
    PROJECT_DIR / "output" / "companies.csv",
]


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


def main() -> int:
    """
    Chạy lọc và in tóm tắt.
    """
    use_utf8_console()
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
