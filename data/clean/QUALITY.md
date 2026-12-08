# Kiểm tra chất lượng dữ liệu trước–sau

Dữ liệu sau làm sạch giữ các giá trị quan sát được. Báo cáo này mô tả hai bảng: [giao dịch](synthetic_transactions_monthly.csv) và [hành vi](synthetic_behavior_monthly.csv).

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
| Dòng trong mỗi bảng | 120.000 | 120.000 |
| Khóa khách hàng–tháng thiếu hoặc trùng | 0 | 0 |
| Vi phạm định dạng, phạm vi hoặc đối soát | 0 | 0 |
| Lượt đăng nhập thiếu | 502 | 502 |
| Lượt đăng nhập quan sát bằng 0 | 3.069 | 3.069 |
| Ngày giao dịch trống hợp lệ khi có 0 giao dịch | 1.506 | 1.506 |
| Cờ đăng nhập thiếu trong bảng hành vi | Chưa có cột | 502 |

## Quy tắc xử lý

- Cột app_logins là số nguyên cho phép thiếu. CSV lưu NA dưới dạng ô trống. Cờ app_logins_missing là boolean, bằng True đúng tại các ô đó.
- Các tháng có 0 giao dịch giữ ngày giao dịch trống. Các ngày còn lại thuộc đúng tháng quan sát.
- Đã đối soát tổng giao dịch theo ba kênh, lượt thử app và tồn yêu cầu hỗ trợ.
- Danh sách khóa được gắn cờ khớp nhật ký lỗi. Nhật ký chỉ được đọc theo khóa, tên cột và loại lỗi để kiểm chứng.
