# Kiểm tra chất lượng dữ liệu trước–sau

Dữ liệu sau làm sạch giữ các giá trị quan sát được. Báo cáo này mô tả hai bảng: [giao dịch](synthetic_transactions_monthly.csv) và [hành vi](synthetic_behavior_monthly.csv).

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
| Dòng giao dịch | 120.120 | 120.000 |
| Dòng hành vi | 120.000 | 120.000 |
| Bản sao hoàn toàn trong bảng giao dịch | 120 | 0 |
| Khóa thiếu hoặc trùng có xung đột | 0 | 0 |
| Vi phạm định dạng, phạm vi hoặc đối soát | 0 | 0 |
| Lượt đăng nhập thiếu | 502 | 502 |
| Lượt đăng nhập quan sát bằng 0 | 2.992 | 2.992 |
| Ngày giao dịch trống hợp lệ khi có 0 giao dịch | 1.646 | 1.646 |
| Cờ đăng nhập thiếu trong bảng hành vi | Chưa có cột | 502 |

## Kiểm tra hồ sơ Kaggle

Hồ sơ được kiểm tra trước khi xuất hai bảng sạch. Bản chạy hợp lệ giữ nguyên hồ sơ Kaggle, với 0 dòng sửa hoặc loại. Hồ sơ vi phạm làm quy trình dừng trước khi công bố kết quả.

| Quy tắc hoặc chỉ số | Trước kiểm tra | Sau kiểm tra |
|---|---:|---:|
| Hồ sơ khách | 10.000 | 10.000 |
| Mã khách trống | 0 | 0 |
| Dòng có mã khách trùng | 0 | 0 |
| Quốc gia ngoài France, Germany, Spain hoặc trống | 0 | 0 |
| Giới tính ngoài Female, Male hoặc trống | 0 | 0 |
| Tuổi thiếu, không nguyên hoặc nhỏ hơn 18 | 0 | 0 |
| Số dư thiếu, không hữu hạn hoặc âm | 0 | 0 |
| Tuổi quan sát nhỏ nhất–lớn nhất | 18–92 | 18–92 |
| Số dư quan sát nhỏ nhất–lớn nhất (EUR) | 0.00–250898.09 | 0.00–250898.09 |
| Số dư bằng 0 hợp lệ | 3.617 | 3.617 |

## Quy tắc xử lý

- Cột app_logins là số nguyên cho phép thiếu. CSV lưu NA dưới dạng ô trống. Cờ app_logins_missing là boolean, bằng True đúng tại các ô đó.
- Các tháng có 0 giao dịch giữ ngày giao dịch trống. Các ngày còn lại thuộc đúng tháng quan sát.
- Bản sao hoàn toàn được loại bỏ trước khi kiểm tra khóa. Dòng cùng khóa có giá trị khác nhau làm quy trình dừng.
- Đã đối soát tổng giao dịch theo ba kênh, lượt thử app và tồn yêu cầu hỗ trợ.
- Khi có các cột dòng tiền, đã đối soát tổng giá trị giao dịch, dòng tiền và số dư giữa các tháng đến cent.
- Khóa đăng nhập thiếu và số bản sao theo khóa khớp nhật ký lỗi. Nhật ký cung cấp khóa, tên cột và loại lỗi để kiểm chứng.
