# Image chạy tool trên server. Mặc định cào theo tỉnh (main.py), kết quả ghi vào /app/output (gắn volume ra ngoài).
# Cào theo ngành / lọc VSIC chạy bằng --entrypoint python (xem chay_tren_server.sh --nganh).
# Cùng phiên bản Python với máy local (.venv 3.14) để chạy giống nhau
FROM python:3.14-slim

# TZ=ICT-7: giờ Việt Nam (UTC+7) cho log, không cần cài thêm gói tzdata
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=ICT-7

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config.py main.py ./
COPY lead_crawler ./lead_crawler
# Chỉ chép file code của các công cụ, không chép thư mục dữ liệu bên trong (vd. cao_theo_nganh/output).
COPY cao_theo_nganh/cao_theo_nganh.py cao_theo_nganh/config_nganh.py ./cao_theo_nganh/
COPY loc_du_lieu/loc_theo_vsic.py ./loc_du_lieu/

VOLUME ["/app/output"]

ENTRYPOINT ["python", "main.py"]
