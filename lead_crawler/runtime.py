"""
Phần chạy dùng chung cho các công cụ (cào theo tỉnh, cào theo ngành): console UTF-8, log, khóa thư mục kết quả,
dừng an toàn khi server gửi SIGTERM.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional, TextIO


def use_utf8_console() -> None:
    """
    Console Windows mặc định cp1252 không in được tiếng Việt: chuyển stdout / stderr sang UTF-8.
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def setup_logging(
    output_dir: Path,
) -> None:
    """
    Log ra màn hình và file <thư mục kết quả>/crawl.log (tự xoay vòng: tối đa 5 file x 10 MB để không đầy ổ server).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            RotatingFileHandler(
                output_dir / "crawl.log",
                maxBytes=10 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8",
            ),
        ],
    )


def acquire_run_lock(
    output_dir: Path,
) -> Optional[TextIO]:
    """
    Khóa thư mục kết quả để không có 2 tiến trình cùng ghi CSV. Trả về None nếu đang bị khóa.
    Giữ đối tượng trả về tới khi chạy xong: file còn mở thì khóa còn hiệu lực.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    lock_file = (output_dir / ".run.lock").open("a+")
    try:
        if os.name == "nt":
            import msvcrt

            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock_file.close()

        return None

    return lock_file


def handle_stop_signal(
    signal_number,
    frame,
) -> None:
    """
    Server gửi SIGTERM khi dừng dịch vụ (systemctl stop, docker stop): dừng giống Ctrl+C để đóng file gọn gàng.
    """
    raise KeyboardInterrupt
