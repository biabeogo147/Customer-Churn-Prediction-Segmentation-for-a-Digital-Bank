# EDA trước và sau làm sạch dữ liệu sự cố app

Phân tích 120.000 dòng khách hàng–tháng của 10.000 khách.
Phần chi tiết dưới đây dùng hai CSV sạch và quốc gia trong hồ sơ Kaggle. Lượt đăng nhập thiếu được giữ ở trạng thái thiếu và có cờ.

## Đối chiếu trước–sau

Hai lần phân tích dùng cùng mốc tháng 6–8 và cùng quy tắc xác định đổi kênh và phục hồi.

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
| Khách đủ điều kiện | 5.200 | 5.200 |
| Khách đủ điều kiện, nhóm chịu sự cố | 2.841 | 2.841 |
| Đổi kênh, nhóm chịu sự cố | 789/2.841 (27,8%) | 789/2.841 (27,8%) |
| Khách đủ điều kiện, nhóm đối chiếu | 2.359 | 2.359 |
| Đổi kênh, nhóm đối chiếu | 176/2.359 (7,5%) | 176/2.359 (7,5%) |
| Khách chịu sự cố giảm giao dịch mạnh | 1.091 | 1.091 |
| Phục hồi lần đầu trong tháng 10 | 433 | 433 |
| Phục hồi lần đầu trong tháng 11 | 295 | 295 |
| Phục hồi lần đầu trong tháng 12 | 164 | 164 |
| Chưa đạt ngưỡng phục hồi đến hết tháng 12 | 199/1.091 (18,2%) | 199/1.091 (18,2%) |
| Tỷ lệ lỗi app tháng 9, nhóm chịu sự cố | 44,6% | 44,6% |
| Tỷ lệ lỗi app tháng 10, nhóm chịu sự cố | 3,1% | 3,1% |
| Lượt đăng nhập thiếu | 502 | 502 |
| Độ phủ dữ liệu đăng nhập | 119.498/120.000 (99,6%) | 119.498/120.000 (99,6%) |
| Cờ đăng nhập thiếu | 0 | 502 |

Danh sách khách trong từng nhóm, kết quả đổi kênh, bảng phục hồi, chuỗi giao dịch và độ phủ theo tháng, quốc gia đều khớp.

## 1. Chuyển kênh trong tháng 9

Nhóm phân tích có trung bình ít nhất 5 giao dịch mỗi tháng trong tháng 6–8, với ít nhất 50% qua app.
Một khách được ghi nhận có dấu hiệu đổi kênh khi lượt app giảm ít nhất 25%, lượt ATM và chi nhánh tăng, và tổng giao dịch tháng 9 đạt ít nhất 90% mốc của chính khách đó.

| Chỉ số tháng 9 | Chịu sự cố | Đối chiếu |
|---|---:|---:|
| Số khách đủ điều kiện | 2.841 | 2.359 |
| Giao dịch app giảm ít nhất 25% | 2.051/2.841 (72,2%) | 664/2.359 (28,1%) |
| Đổi kênh và giữ tổng giao dịch | 789/2.841 (27,8%) | 176/2.359 (7,5%) |
| Tổng giao dịch giảm ít nhất 20% | 1.091/2.841 (38,4%) | 545/2.359 (23,1%) |

Trong tháng 9, tỷ lệ thất bại trên số lần thử app là **44,6%** ở nhóm chịu sự cố và **3,2%** ở nhóm đối chiếu.
Dấu hiệu đổi kênh với tổng giao dịch được giữ xuất hiện ở **789/2.841 (27,8%)** khách chịu sự cố và **176/2.359 (7,5%)** khách đối chiếu.
Tỷ lệ ở nhóm đối chiếu cho thấy dao động thông thường cũng có thể thỏa quy tắc nhận diện.

![Giao dịch theo kênh quanh sự cố app](channels.png)

## 2. Phục hồi sau sự cố

Xét khách thuộc nhóm chịu sự cố có tổng giao dịch tháng 9 giảm ít nhất 20% so với mốc cá nhân.
Tháng phục hồi là tháng đầu tiên từ tháng 10 đến tháng 12 có tổng giao dịch đạt ít nhất 90% mốc. Chỉ số này đo lần đầu vượt ngưỡng.

| Tình trạng hỗ trợ cuối tháng 9 | Số khách | Tháng 10 | Tháng 11 | Tháng 12 | Chưa đạt đến hết tháng 12 |
|---|---:|---:|---:|---:|---:|
| Không có yêu cầu tồn | 678 | 293 | 158 | 101 | 126 |
| Còn yêu cầu tồn | 413 | 140 | 137 | 63 | 73 |
| Tổng | 1.091 | 433 | 295 | 164 | 199 |

Tỷ lệ lỗi app của nhóm chịu sự cố lần lượt là **44,6%** trong tháng 9 và **3,1%** trong tháng 10.
Trong nhóm đã giảm giao dịch mạnh, **199/1.091 (18,2%)** chưa từng đạt lại ngưỡng đến hết tháng 12.
Trong tháng 10, tỷ lệ lần đầu phục hồi là **140/413 (33,9%)** ở khách còn yêu cầu tồn và **293/678 (43,2%)** ở khách không có yêu cầu tồn cuối tháng 9.
Đến hết tháng 12, tỷ lệ chưa từng phục hồi ở hai nhóm lần lượt là **73/413 (17,7%)** và **126/678 (18,6%)**.
So sánh này mô tả liên hệ trong kịch bản, vì tình trạng hỗ trợ và mức giảm giao dịch đều có thể phản ánh mức độ ảnh hưởng ban đầu.

![Tháng đầu tiên phục hồi theo tình trạng hỗ trợ](recovery.png)

## 3. Khoảng trống ghi nhận lượt đăng nhập

| Tháng | Quốc gia | Dòng thiếu | Tổng dòng | Tỷ lệ thiếu | Dòng thiếu vẫn có giao dịch app |
|---|---|---:|---:|---:|---:|---:|
| 2024-07 | Germany | 502 | 2.509 | 20,0% | 464 |

Nếu tháng và quốc gia có nhiều lượt đăng nhập thiếu nhưng vẫn ghi nhận giao dịch app, biểu đồ đăng nhập chịu ảnh hưởng của độ phủ dữ liệu.
Cờ trong bản sạch giúp nhận diện các dòng thiếu khi tính chỉ số đăng nhập.

![Tỷ lệ thiếu lượt đăng nhập theo tháng và quốc gia](login_coverage.png)

Các tỷ lệ phản ánh dữ liệu mô phỏng. So sánh giữa hai nhóm giúp đọc kết quả quanh sự cố trong kịch bản này.
