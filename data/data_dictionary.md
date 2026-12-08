# Từ điển dữ liệu giả lập sự cố app

Bản Silent Churn dùng seed 42 và hồ sơ của 10000 khách hàng Kaggle. Kỳ quan sát từ 2024-01 đến 2024-12.
Mỗi cặp customer_id và month có một quan sát gốc trong mỗi bảng. Bản giao dịch thô có thêm các dòng sao chép để kiểm tra cleaning.

## Dữ liệu giao dịch

Tệp [synthetic_transactions_monthly.csv](raw/synthetic_transactions_monthly.csv).

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| customer_id | số nguyên | mã khách | Có trong Kaggle | Giữ nguyên khóa Kaggle. |
| month | văn bản | tháng | 2024-01 đến 2024-12 | Tháng quan sát, định dạng YYYY-MM. |
| txn_count | số nguyên | lượt | ≥ 0 | Tổng giao dịch thành công qua ba kênh. Nhu cầu nền phụ thuộc mức hoạt động, số sản phẩm, độ tuổi, dao động cá nhân và mùa vụ. Một phần khách có mức sử dụng thấp ổn định. |
| txn_amount | số thập phân | EUR | ≥ 0, bằng 0 nếu txn_count = 0 | Tổng dòng tiền vào và ra của các giao dịch thành công. |
| atm_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch ATM thành công. Tỷ trọng ATM trong giao dịch ngoài app phụ thuộc tuổi và dao động giữa khách. |
| app_txn | số nguyên | lượt | 0 đến txn_count | Số lượt thử trên app trừ số lượt thất bại. |
| branch_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch thành công ngoài app sau khi trừ phần qua ATM. |
| last_txn_date | ngày | ngày | Nằm trong month, để trống nếu txn_count = 0 | Lấy mẫu ngày cuối dựa trên số giao dịch thành công và số ngày trong tháng. |
| monthly_inflow | số thập phân | EUR | ≥ 0 | Tổng tiền vào từ giao dịch thành công, gồm khoản nhận lương nếu có. |
| monthly_outflow | số thập phân | EUR | 0 đến số dư đầu tháng cộng tiền vào | Tổng tiền ra từ giao dịch thành công trong giới hạn tiền khả dụng. |
| ending_balance | số thập phân | EUR | ≥ 0 | Số dư đầu tháng cộng tiền vào, trừ tiền ra. Dùng số dư Kaggle làm giá trị khởi tạo giả lập cho tháng 1. |
| salary_received | boolean | cờ | True hoặc False | Một giao dịch tiền vào thành công được dành cho khoản lương nếu khách còn lịch nhận lương và có giao dịch trong tháng. |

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

- Khả năng đổi kênh được lấy mẫu từ Beta(2, 2). Trong tháng 9, xác suất thử lại ngoài app của khách gặp sự cố là 15% cộng 75% nhân với khả năng đổi kênh.
  Trong tháng 10, mức giảm nhu cầu ban đầu bằng 80% tỷ lệ lỗi tháng 9 nhân với phần ít linh hoạt. Mức này giữ lại 82% sau tháng còn tồn hỗ trợ và 60% sau tháng hết tồn.
  Tỷ lệ chuyển lượt app sang kênh khác ban đầu bằng 60% tỷ lệ lỗi nhân với khả năng đổi kênh, rồi giữ lại 60% qua mỗi tháng.
- Lịch nhận lương ban đầu được lấy mẫu với xác suất 65% ở khách hoạt động và 40% ở nhóm còn lại. Thu nhập Kaggle làm tham số cho quy mô khoản lương giả lập, với mức trung vị điều kiện bằng 1.200 EUR cộng 1,2% giá trị thu nhập.
  Từ tháng 10, xác suất rời lịch nhận lương mỗi tháng bắt đầu từ 1,5%, tăng theo tỷ lệ lỗi tháng 9 và còn yêu cầu hỗ trợ ở nhóm chịu sự cố. Khách rời lịch giữ trạng thái đến hết năm. Tỷ trọng giao dịch vào thông thường lần lượt là 28% với khách còn duy trì quan hệ ban đầu và 14% sau khi rời lịch.
- Mô hình mô phỏng tài khoản không thấu chi. Nếu thiếu tiền cho các giao dịch ra, một giao dịch được phân bổ thành khoản nạp thông thường. Toàn bộ phép cân đối tiền chạy theo cent.
- Nhu cầu và hành vi được sinh từ hồ sơ khách và kịch bản. Nhãn Kaggle dành cho phân tích sau khi sinh dữ liệu.
- [Nhật ký lỗi ghi nhận](reference/injection_log.csv) lưu khóa, bảng và loại lỗi. Lỗi đăng nhập lưu thêm giá trị trước khi làm trống. Lỗi đồng bộ sao chép tối đa 120 dòng có giao dịch của nhóm chịu sự cố tháng 10.
