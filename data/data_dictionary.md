# Từ điển dữ liệu giả lập sự cố app

Bản thử dùng seed 42 và hồ sơ của 10000 khách hàng Kaggle. Kỳ quan sát từ 2024-01 đến 2024-12.
Mỗi bảng có một dòng cho mỗi cặp customer_id và month.

## Dữ liệu giao dịch

Tệp [synthetic_transactions_monthly.csv](raw/synthetic_transactions_monthly.csv).

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| customer_id | số nguyên | mã khách | Có trong Kaggle | Giữ nguyên khóa Kaggle. |
| month | văn bản | tháng | 2024-01 đến 2024-12 | Tháng quan sát, định dạng YYYY-MM. |
| txn_count | số nguyên | lượt | ≥ 0 | Tổng giao dịch thành công qua ba kênh. Nhu cầu nền phụ thuộc mức hoạt động, số sản phẩm, độ tuổi, dao động cá nhân và mùa vụ. Một phần khách có mức sử dụng thấp ổn định. |
| txn_amount | số thập phân | EUR | ≥ 0, bằng 0 nếu txn_count = 0 | Tổng lượt thành công nhân giá trị trung bình mỗi lượt giả lập từ thu nhập và độ biến thiên theo khách, theo tháng. |
| atm_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch ATM thành công. Tỷ trọng ATM trong giao dịch ngoài app phụ thuộc tuổi và dao động giữa khách. |
| app_txn | số nguyên | lượt | 0 đến txn_count | Số lượt thử trên app trừ số lượt thất bại. |
| branch_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch thành công ngoài app sau khi trừ phần qua ATM. |
| last_txn_date | ngày | ngày | Nằm trong month, để trống nếu txn_count = 0 | Lấy mẫu ngày cuối dựa trên số giao dịch thành công và số ngày trong tháng. |

## Dữ liệu hành vi

Tệp [synthetic_behavior_monthly.csv](raw/synthetic_behavior_monthly.csv).

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| customer_id | số nguyên | mã khách | Có trong Kaggle | Khóa nối với giao dịch và hồ sơ khách. |
| month | văn bản | tháng | 2024-01 đến 2024-12 | Tháng quan sát, định dạng YYYY-MM. |
| app_incident_exposed | boolean | cờ | True hoặc False | Chỉ định ngẫu nhiên 55% khách thuộc nhóm chịu sự cố tháng 9. Cờ nhóm được lặp lại cho cả năm để so sánh trước và sau. |
| app_attempts | số nguyên | lượt | ≥ 0 | Nhu cầu dùng app dựa trên tỷ trọng app của khách. Sau sự cố, lượt dự kiến có thể được chuyển kênh hoặc tạm hoãn. |
| app_failures | số nguyên | lượt | 0 đến app_attempts | Xác suất lỗi mỗi lượt là 3% trong điều kiện thường và 45% trong tháng 9 ở nhóm chịu sự cố. Một phần lượt lỗi được thực hiện lại thành công ngoài app. |
| app_logins | số nguyên có thể trống | lượt | ≥ 0 hoặc trống nếu thiếu số liệu | Sinh theo số lượt thử giao dịch và mức ưa thích app. Mô phỏng thiếu dữ liệu ở 20% khách tại Đức trong tháng 7. |
| tickets_opened | số nguyên | yêu cầu | ≥ 0 | Kết hợp yêu cầu nền và xác suất phát sinh yêu cầu sau giao dịch app thất bại. |
| tickets_closed | số nguyên | yêu cầu | 0 đến tồn đầu tháng + tickets_opened | Xác suất xử lý là 78% trong điều kiện thường, 38% trong tháng 9 và 60% trong tháng 10 đối với nhóm chịu sự cố. |
| tickets_open_eom | số nguyên | yêu cầu | ≥ 0 | Tồn đầu tháng cộng mở mới, trừ đã xử lý. Tháng 1 khởi tạo tồn bằng 0. |

## Giả định của kịch bản

- Xác suất phản ứng của khách chịu sự cố là 40% chuyển kênh, 35% phục hồi dần và 25% giảm kéo dài.
  Trong tháng 9, xác suất thực hiện lại một giao dịch app thất bại ở kênh khác lần lượt là 85%, 25% và 8%.
  Trong tháng 10–12, nhóm chuyển kênh chuyển lần lượt 22%, 14% và 7% nhu cầu app sang kênh khác.
  Hai nhóm còn lại tạm hoãn lần lượt 28%/8%/0% và 65%/55%/43% nhu cầu app.
- Nhu cầu và hành vi được sinh từ hồ sơ khách và kịch bản. Nhãn Kaggle dành cho phân tích sau khi sinh dữ liệu.
- [Nhật ký lỗi ghi nhận](reference/injection_log.csv) lưu khóa, tên trường, loại lỗi và giá trị gốc của các ô đã bị làm trống.
  Hai bảng trong thư mục raw phản ánh dữ liệu quan sát được.
