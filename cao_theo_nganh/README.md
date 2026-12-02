# Cào doanh nghiệp theo ngành (infodoanhnghiep.com/nganh)

Cào danh sách công ty của từng ngành trên https://infodoanhnghiep.com/nganh/ (**cả nước**), rồi tra thêm thông tin như tool cào theo tỉnh (trang chi tiết infodoanhnghiep, doanhnghiep.biz, tratencongty, website). Mặc định là **17 ngành y tế** trong `config_nganh.py`, khoảng 20.700 công ty (số trên site ngày 02/12/2026, chưa trừ trùng):

- 11 ngành có chữ "y tế" (bán lẻ thuốc, dụng cụ y tế; sản xuất thiết bị y tế; hoạt động y tế; bệnh viện, trạm y tế; quản lý nhà nước về y tế...).
- 6 ngành liên quan: phòng khám đa khoa, chuyên khoa và nha khoa; bệnh viện, trạm xá; sản xuất thuốc, hoá dược; 2 ngành điều dưỡng; thú y.

Thư mục này **không sửa code của tool cào theo tỉnh**: chỉ import lại `lead_crawler` và `main.py`. Kết quả ghi riêng vào `cao_theo_nganh/output/` và tool **không cho ghi** vào `output/`, `output_server/`, `output_cu/`.

| File | Việc |
|---|---|
| `cao_theo_nganh.py` | Chạy cào |
| `config_nganh.py` | Danh sách ngành, số trang tối đa, các nguồn bổ sung |
| `nganh.py` | Đọc danh mục ngành, duyệt danh sách công ty từng ngành |
| `tinh_thanh.py` | Lấy Tỉnh/TP (34 tỉnh mới) từ địa chỉ, đổi tỉnh cũ sang tỉnh mới |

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

Image `mkt-lead-crawler` đã có `lead_crawler`, nên chỉ cần chép thư mục này lên server rồi chạy bằng image đó, không phải build lại. Container riêng tên `mkt-crawler-yte` ghi vào `/opt/mkt-lead-crawler/cao_theo_nganh/output`, không đụng `/opt/mkt-lead-crawler/output`.

1. Trên server, tạo thư mục:

   ```bash
   mkdir -p /opt/mkt-lead-crawler/cao_theo_nganh
   ```

2. Trên máy (Git Bash), chỉ chép file code (không chép `output/` nếu đã chạy thử trên máy):

   ```bash
   scp /d/mkt-lead-crawler/cao_theo_nganh/*.py /d/mkt-lead-crawler/cao_theo_nganh/README.md root@IP_SERVER:/opt/mkt-lead-crawler/cao_theo_nganh/
   ```

3. Trên server, tạm dừng tool cào theo tỉnh (dữ liệu và tiến độ được giữ nguyên):

   ```bash
   docker stop -t 60 mkt-crawler
   ```

4. Trên server, chạy cào ngành y tế ở chế độ nền:

   ```bash
   docker run -d --name mkt-crawler-yte -v /opt/mkt-lead-crawler/cao_theo_nganh:/app/cao_theo_nganh --entrypoint python mkt-lead-crawler cao_theo_nganh/cao_theo_nganh.py
   ```

5. Xem log:

   ```bash
   docker logs -f --tail 50 mkt-crawler-yte
   ```

Dừng / chạy tiếp cào y tế: `docker stop -t 60 mkt-crawler-yte`, rồi `docker start mkt-crawler-yte` (đọc tiếp từ chỗ dừng). Cào xong (hoặc muốn quay lại) thì chạy tiếp tool cào theo tỉnh: `docker start mkt-crawler`. Không nên chạy cả hai cùng lúc vì sẽ gửi request tới infodoanhnghiep gấp đôi.

Tải kết quả về máy (Git Bash):

```bash
mkdir -p /d/mkt-lead-crawler/cao_theo_nganh/output_server && scp root@IP_SERVER:/opt/mkt-lead-crawler/cao_theo_nganh/output/companies.csv /d/mkt-lead-crawler/cao_theo_nganh/output_server/
```

Thư mục `cao_theo_nganh/output/` và `cao_theo_nganh/output_server/` đều đã nằm trong `.gitignore` (mẫu `output/`, `output_server/`), không bị đưa lên git.
