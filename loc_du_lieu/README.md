# Lọc dữ liệu theo mã ngành VSIC

Lọc `companies.csv` (file kết quả của tool cào) lấy các doanh nghiệp có mã ngành trong cột *Ngành nghề đăng ký (mã VSIC)*, ghi ra file CSV mới. Chỉ dùng thư viện có sẵn của Python, không cần cài thêm gói.

- `loc_theo_vsic.py`: file chạy (đọc tham số, in tóm tắt).
- `lead_crawler/vsic.py`: tách cột ngành nghề thành từng mã, tìm ngành chính.
- `lead_crawler/vsic_filter.py`: đọc từng dòng `companies.csv` (không nạp cả file vào RAM), ghi file kết quả.

## Chạy trên máy (PyCharm)

Run `loc_du_lieu/loc_theo_vsic.py`: lọc mã 3250 (sửa `DEFAULT_CODES` trong file để đổi mã mặc định) từ `output_server/companies.csv`; không có file đó thì đọc `output/companies.csv`.

Dòng lệnh (đứng ở thư mục `D:\mkt-lead-crawler`):

```bash
python loc_du_lieu/loc_theo_vsic.py                    # mã 3250, ngành chính hoặc ngành phụ
python loc_du_lieu/loc_theo_vsic.py 3250 --main-only   # chỉ công ty có 3250 là ngành chính
python loc_du_lieu/loc_theo_vsic.py 3250 4772 4649     # nhiều mã cùng lúc
python loc_du_lieu/loc_theo_vsic.py 325                # cả nhóm: 3250, 32500...
python loc_du_lieu/loc_theo_vsic.py 3250 --input output_cu/companies.csv --output output_cu/vsic_3250.csv
```

## Kết quả

File `loc_vsic_<mã>.csv` (thêm `_nganh_chinh` khi dùng `--main-only`) nằm cạnh file đầu vào, vd. `output_server/loc_vsic_3250.csv`. File UTF-8 có BOM, mở thẳng bằng Excel; giữ nguyên các cột của `companies.csv` và thêm 2 cột cuối:

- *Mã VSIC khớp lọc*: mã khớp (vd. `3250`, hoặc `32500` khi nguồn ghi mã cấp 5).
- *Là ngành chính*: `Có` / `Không`. Ngành chính là ngành có nhãn `(Chính)`; không có nhãn thì là ngành trùng tên cột *Ngành nghề chính* (luôn là mã đứng đầu danh sách).

Màn hình in tóm tắt: tổng số công ty, số công ty không có mã VSIC (không lọc được), số công ty khớp, số theo Tỉnh/TP.

Cách đọc cột ngành nghề: mỗi ngành bắt đầu bằng mã ở đầu ô hoặc sau dấu `;`, có thể kèm chữ cái phân ngành (`C3250`) và nhãn `(Chính)`. Tên ngành có thể chứa `;` nên không tách ô theo `;`.

## Chạy trên server

Image `mkt-lead-crawler` đã có thư mục này (cập nhật bằng `chay_tren_server.sh`, xem README chính). Muốn chỉ cập nhật image mà không khởi động lại container đang cào: `bash /root/chay_tren_server.sh --chi-build`. Lọc không ảnh hưởng container đang cào.

Lọc dữ liệu cào theo tỉnh, trên server:

```bash
docker run --rm -v /opt/mkt-lead-crawler/output:/app/output --entrypoint python mkt-lead-crawler loc_du_lieu/loc_theo_vsic.py 3250
```

Kết quả ở `/opt/mkt-lead-crawler/output/loc_vsic_3250.csv`. Tải về máy (Git Bash):

```bash
scp root@IP_SERVER:/opt/mkt-lead-crawler/output/loc_vsic_3250.csv /d/mkt-lead-crawler/output_server/
```

Lọc dữ liệu cào theo ngành, trên server:

```bash
docker run --rm -v /opt/mkt-lead-crawler/cao_theo_nganh/output:/app/cao_theo_nganh/output --entrypoint python mkt-lead-crawler loc_du_lieu/loc_theo_vsic.py 3250 --input cao_theo_nganh/output/companies.csv
```

Kết quả ở `/opt/mkt-lead-crawler/cao_theo_nganh/output/loc_vsic_3250.csv`.
