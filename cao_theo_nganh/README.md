# Cào doanh nghiệp theo ngành (infodoanhnghiep.com/nganh)

Cào danh sách công ty của từng ngành trên https://infodoanhnghiep.com/nganh/ (**cả nước**), rồi tra thêm thông tin như tool cào theo tỉnh (trang chi tiết infodoanhnghiep, doanhnghiep.biz, tratencongty, website). Mặc định là **17 ngành y tế** trong `config_nganh.py`, khoảng 20.700 công ty (số trên site ngày 02/12/2026, chưa trừ trùng):

- 11 ngành có chữ "y tế" (bán lẻ thuốc, dụng cụ y tế; sản xuất thiết bị y tế; hoạt động y tế; bệnh viện, trạm y tế; quản lý nhà nước về y tế...).
- 6 ngành liên quan: phòng khám đa khoa, chuyên khoa và nha khoa; bệnh viện, trạm xá; sản xuất thuốc, hoá dược; 2 ngành điều dưỡng; thú y.

Kết quả ghi riêng vào `cao_theo_nganh/output/`; tool **không cho ghi** vào `output/`, `output_server/`, `output_cu/` (thư mục của cào theo tỉnh).

Thư mục này chỉ có file chạy và file cấu hình, phần xử lý nằm trong `lead_crawler` (dùng chung với cào theo tỉnh):

| File | Việc |
|---|---|
| `cao_theo_nganh.py` | Chạy cào: đọc tham số, chọn thư mục kết quả, ghi log, khóa thư mục |
| `config_nganh.py` | Danh sách ngành, số trang tối đa, các nguồn bổ sung |
| `lead_crawler/industry_pipeline.py` | Luồng cào: danh mục ngành → danh sách công ty → các nguồn bổ sung → ghi CSV |
| `lead_crawler/sources/infodoanhnghiep_nganh.py` | Đọc danh mục ngành, duyệt danh sách công ty từng ngành (xen kẽ, đọc tiếp) |
| `lead_crawler/sources/infodoanhnghiep.py` | Đọc trang danh sách / trang chi tiết infodoanhnghiep (chung với cào theo tỉnh) |
| `lead_crawler/provinces.py` | Lấy Tỉnh/TP (34 tỉnh mới) từ địa chỉ, đổi tỉnh cũ sang tỉnh mới |

## Kết quả

`cao_theo_nganh/output/companies.csv`: cùng 37 cột với file cào theo tỉnh, UTF-8 có BOM, mở thẳng bằng Excel.

- *Danh mục quét*: ngành tìm thấy công ty, vd. `Ngành (infodoanhnghiep): Hoạt động thú y`.
- *Khu vực quét*: `Cả nước`.
- *Tỉnh/TP*: lấy từ địa chỉ, tỉnh cũ đổi sang tỉnh mới (vd. Bình Dương → TP. Hồ Chí Minh). Công ty cũ không có địa chỉ trong danh sách thì lấy từ trang chi tiết (*Địa chỉ trước / sau sáp nhập*).

Cùng thư mục có `crawl.log` (nhật ký) và `tien_do_nganh.json` (trang đã xong của từng ngành). Các ngành được quét xen kẽ từng trang. Bị dừng giữa chừng thì chạy lại, tool đọc tiếp từ trang sau.

Lọc tiếp theo mã ngành bằng `loc_du_lieu`, vd.:

```bash
python loc_du_lieu/loc_theo_vsic.py 3250 --input cao_theo_nganh/output/companies.csv
```

## Chạy trên máy (PyCharm)

Run `cao_theo_nganh/cao_theo_nganh.py`. Dòng lệnh (ở thư mục `D:\mkt-lead-crawler`):

```bash
python cao_theo_nganh/cao_theo_nganh.py                       # 17 ngành trong config_nganh.py
python cao_theo_nganh/cao_theo_nganh.py --max-companies 20    # chạy thử 20 công ty
python cao_theo_nganh/cao_theo_nganh.py --list-industries "nha khoa"   # tìm đường dẫn ngành để thêm vào config
python cao_theo_nganh/cao_theo_nganh.py --industries hoat-dong-thu-y   # chỉ cào 1 ngành
python cao_theo_nganh/cao_theo_nganh.py --no-registry         # bỏ tratencongty cho nhanh hơn
```

## Chạy trên server

Code cào theo ngành nằm trong image `mkt-lead-crawler`, cập nhật bằng cùng file `chay_tren_server.sh` với cào theo tỉnh. Container riêng tên `mkt-crawler-yte` ghi vào `/opt/mkt-lead-crawler/cao_theo_nganh/output`, không đụng `/opt/mkt-lead-crawler/output`.

1. Trên máy (Git Bash), chép script lên server:

   ```bash
   scp /d/mkt-lead-crawler/chay_tren_server.sh root@IP_SERVER:/root/
   ```

2. Trên server, tạm dừng tool cào theo tỉnh nếu đang chạy (dữ liệu và tiến độ được giữ nguyên):

   ```bash
   docker stop -t 60 mkt-crawler
   ```

3. Trên server, cập nhật code, build lại image và chạy cào theo ngành ở chế độ nền:

   ```bash
   bash /root/chay_tren_server.sh --nganh
   ```

   Container `mkt-crawler-yte` cũ (nếu có) được dừng an toàn rồi tạo lại; `companies.csv` và `tien_do_nganh.json` giữ nguyên nên tool đọc tiếp từ trang đã dừng. Tham số thêm sau `--nganh` được chuyển cho `cao_theo_nganh.py`, vd. `bash /root/chay_tren_server.sh --nganh --no-registry`.

4. Xem log:

   ```bash
   docker logs -f --tail 50 mkt-crawler-yte
   ```

Dừng / chạy tiếp cào theo ngành: `docker stop -t 60 mkt-crawler-yte`, rồi `docker start mkt-crawler-yte` (đọc tiếp từ chỗ dừng). Cào xong thì chạy tiếp tool cào theo tỉnh: `docker start mkt-crawler`. Không nên chạy cả hai cùng lúc vì sẽ gửi request tới infodoanhnghiep gấp đôi (script in dòng `Luu y` khi thấy container kia đang chạy).

Tải kết quả về máy (Git Bash):

```bash
mkdir -p /d/mkt-lead-crawler/cao_theo_nganh/output_server && scp root@IP_SERVER:/opt/mkt-lead-crawler/cao_theo_nganh/output/companies.csv /d/mkt-lead-crawler/cao_theo_nganh/output_server/
```

Thư mục `cao_theo_nganh/output/` và `cao_theo_nganh/output_server/` đều đã nằm trong `.gitignore` (mẫu `output/`, `output_server/`), không bị đưa lên git.
