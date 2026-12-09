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

## Các trường bổ sung trong bảng sạch và mô phỏng 2025

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| app_logins_missing | boolean | cờ | True hoặc False | Trong bảng hành vi sạch và tiếp nối, bằng True đúng khi app_logins bị thiếu. Lượt đăng nhập quan sát bằng 0 có cờ False. |
| churn_next_quarter_simulated | số nguyên | cờ | 0 hoặc 1 | Bằng 1 khi sự kiện được lấy mẫu trong quý và 0 với khách đủ điều kiện không có sự kiện. |
| event_month | văn bản có thể trống | tháng | 2025-01 đến 2025-03 cho Q1 và 2025-04 đến 2025-06 cho Q2 | Tháng đầu tiên có sự kiện mô phỏng. Với khách đủ điều kiện, ô trống tương ứng với nhãn 0. |
| customer_id trong bảng nhãn | số nguyên | mã khách | Có trong Kaggle và thuộc tập đủ điều kiện của quý | Mỗi khách xuất hiện tối đa một lần trong bảng nhãn của mỗi quý và mỗi kịch bản. |

- Q1 mô phỏng cho các khách trong bảng đặc trưng tại 31/12/2024. Q2 xét khách chưa có sự kiện trong Q1. Khách có sự kiện Q1 không có dòng nhãn Q2.
- Xác suất sự kiện tháng là sigmoid của tổng gồm hệ số chặn −3,6, mức giảm dòng tiền vào, 0,75 lần mức giảm giao dịch, 0,5 lần số yêu cầu còn mở chia 3 và hai nhiễu chuẩn có độ lệch chuẩn 0,75 theo khách và 0,4 theo tháng. Hai mức giảm và tồn đã chuẩn hóa được chặn trong [0, 1]. Mức giảm bằng 0 nếu không có kỳ nền dương. Q1 dùng tín hiệu đã biết khi chốt cuối năm. Q2 dùng hai cửa sổ ba tháng đã kết thúc trước tháng sự kiện và tồn của tháng liền trước.
- Các dòng 2025 gồm tháng sự kiện và dừng sau tháng đó. Telemetry chọn không hoàn lại 20% (làm tròn) tập đủ điều kiện Q2 rồi làm trống log của các tháng 4–5 còn quan sát được. Kịch bản tài chính chọn 15% (làm tròn) trong số khách đủ điều kiện Q2 có ít nhất hai khoản lương ghi nhận ở Q1 rồi ngừng lịch nhận lương từ tháng 4.

### Quy tắc riêng cho hai bảng tiếp nối 2025

Hai bảng giữ kiểu và đơn vị như giai đoạn 2024. Các quy tắc sau xác định miền thời gian và cơ chế sinh cho năm 2025.

| Trường | Miền hoặc cách sinh trong giai đoạn tiếp nối |
|---|---|
| customer_id, month | Mã khách Kaggle. Tháng từ 2025-01 đến 2025-06, giới hạn đến tháng sự kiện nếu có. |
| txn_count | Tổng giao dịch thành công theo kênh. Nhu cầu Poisson lấy mức bình quân Q4/2024 sau khi loại mùa vụ, rồi áp lại mùa vụ và nhiễu lognormal độ lệch chuẩn log 0,10. |
| app_attempts, app_failures, app_txn | Lượt thử lấy mẫu từ nhu cầu với xác suất app dựa trên Q4/2024, làm trơn bằng 5 lượt theo thiên hướng app của tuổi. Xác suất lỗi mỗi lượt là 3%. App thành công bằng lượt thử trừ lượt lỗi. |
| atm_txn, branch_txn | Giao dịch ngoài app gồm lượt dự kiến ngoài app và 15% lượt lỗi được lấy mẫu thử lại. Xác suất ATM làm trơn từ số lượt ngoài app ở Q4/2024, cộng 1,5 lượt ATM trên 5 lượt giả định. Phần còn lại qua chi nhánh. |
| txn_amount, monthly_inflow, monthly_outflow, ending_balance | Giá trị giao dịch gộp bằng tiền vào cộng tiền ra. Luồng tiền dùng cùng cơ chế không thấu chi, với số dư mở tháng 1 lấy từ cuối tháng 12 và quy mô giao dịch thường ước tính từ lịch sử sau khi trừ phần lương. Số dư cuối tháng nối sang đầu tháng sau. |
| salary_received | Khởi tạo lịch nhận lương cho khách có ít nhất hai lần nhận lương trong 2024 và còn nhận ở tháng hoạt động gần nhất. Ước tính khoản lương bằng số tiền vào nhỏ nhất trong các tháng từng nhận lương. Một lượt tiền vào dành cho lương nếu lịch còn hoạt động và tháng có giao dịch. |
| last_txn_date | Ngày cuối được lấy mẫu từ số ngày trong tháng và số giao dịch thành công. Trống hợp lệ khi không có giao dịch. |
| app_incident_exposed | Giữ nguyên cờ nhóm chịu sự cố tháng 9/2024. |
| app_logins, app_logins_missing | Lượt login lấy mẫu Poisson với kỳ vọng 0,2 + 2 lần xác suất app + 1,5 lần lượt thử. Cờ thiếu chỉ bật khi dữ liệu bị che trong kịch bản telemetry. |
| tickets_opened, tickets_closed, tickets_open_eom | Mở mới gồm mẫu nhị thức từ số lỗi với xác suất 25% và nhiễu Poisson 0,07. Xử lý với xác suất 78% trên số yêu cầu khả dụng. Tồn đầu tháng 1 lấy từ tháng 12, sau đó cộng mở mới và trừ đã xử lý. |

## KPI nghiệp vụ

| Chỉ số | Công thức và đơn vị | Kỳ đo và đối tượng |
|---|---|---|
| Churn Kaggle | Số hồ sơ có nhãn churn bằng 1 chia tổng hồ sơ trong nhóm, % | Dữ liệu gốc có một dòng mỗi khách. Nhãn không kèm ngày hoặc quý. |
| Churn mô phỏng Q1 | Số khách có sự kiện tháng 1–3 chia số khách có nhãn Q1 trong tập đang báo cáo, % | Q1/2025. Ghi riêng mẫu số toàn bộ hồ sơ và tập kiểm thử khi so sánh. |
| Churn mô phỏng Q2 | Số khách có sự kiện tháng 4–6 chia số khách có nhãn Q2 trong tập và kịch bản đang báo cáo, % | Q2/2025. Tập kiểm thử forward gồm những khách kiểm thử Q1 còn đủ điều kiện tại 31/03. |
| Silent Churn | Số khách có login ≥90% và tiền vào ≤60% mức bình quân nền trong cùng hai tháng liên tiếp, chia số khách đủ điều kiện trong nhóm, % | Kỳ nền tháng 6–8 có ít nhất hai số login quan sát, login bình quân dương và ít nhất hai tháng có tiền vào dương. Kiểm tra các cặp tháng 10–11 hoặc 11–12. Một tháng thiếu login không đạt điều kiện. |
| CLV | Tổng đóng góp ròng kỳ vọng trong tương lai của một khách, chiết khấu về hiện tại, EUR/khách | Để ước tính cần đóng góp ròng theo kỳ, xác suất duy trì, thời hạn và tỷ lệ chiết khấu. |
| Chi phí liên hệ | Số lượt thực hiện nhân 6 EUR/lượt, tối đa 900 EUR nếu dùng đủ 150 lượt trong kịch bản cơ sở | Một chiến dịch của quý mô phỏng. |
| Đóng góp giữ chân một quý | 12 EUR + biên quý nhân số dư cuối tháng bình quân trong ba tháng gần nhất, EUR/khách giữ được | Giả định của Campaign Planner để tính giá trị giữ chân kỳ vọng trong một quý. |

Với dữ liệu tham chiếu seed 42, nhãn Kaggle có 2.037/10.000 ca. Q1 mô phỏng có 1.286/10.000 ca toàn bộ và 193/1.500 ca trong tập kiểm thử. Q2 có 170/1.307 ca trong hai kịch bản bình thường và telemetry, 174/1.307 trong kịch bản tài chính. Silent Churn có 319/5.238 khách đủ điều kiện trong nhóm chịu sự cố và 112/4.261 khách đủ điều kiện trong nhóm đối chiếu.
