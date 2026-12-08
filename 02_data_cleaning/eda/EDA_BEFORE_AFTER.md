# EDA trước và sau làm sạch dữ liệu sự cố app

Phân tích 120.000 dòng khách hàng–tháng của 10.000 khách.
Phần chi tiết dưới đây dùng hai CSV sạch và quốc gia trong hồ sơ Kaggle. Lượt đăng nhập thiếu được giữ ở trạng thái thiếu và có cờ.

## Ảnh hưởng của dòng giao dịch sao chép

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
| Số dòng giao dịch | 120.120 | 120.000 |
| Dòng giao dịch sao chép hoàn toàn | 120 | 0 |
| Tổng lượt giao dịch tháng 10, toàn bộ khách | 105.121 | 104.023 |
| Tổng lượt giao dịch tháng 10, nhóm chịu sự cố | 53.757 | 52.659 |

Chênh lệch tổng lượt tháng 10 giữa bản thô và bản sau loại trùng là **1,1%** trên toàn bộ khách và **2,1%** trong nhóm chịu sự cố, tính trên tổng sau loại trùng.
Các chỉ số hành vi bên dưới dùng bản đọc có một dòng mỗi khách hàng–tháng ở cả hai bảng trước khi nối.

## Đối chiếu trước–sau

Hai lần phân tích dùng cùng mốc tháng 6–8 và cùng quy tắc xác định đổi kênh và phục hồi.

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
| Khách đủ điều kiện | 5.065 | 5.065 |
| Khách đủ điều kiện, nhóm chịu sự cố | 2.787 | 2.787 |
| Đổi kênh, nhóm chịu sự cố | 821/2.787 (29,5%) | 821/2.787 (29,5%) |
| Khách đủ điều kiện, nhóm đối chiếu | 2.278 | 2.278 |
| Đổi kênh, nhóm đối chiếu | 169/2.278 (7,4%) | 169/2.278 (7,4%) |
| Khách chịu sự cố giảm giao dịch mạnh | 1.014 | 1.014 |
| Phục hồi lần đầu trong tháng 10 | 431 | 431 |
| Phục hồi lần đầu trong tháng 11 | 283 | 283 |
| Phục hồi lần đầu trong tháng 12 | 136 | 136 |
| Chưa đạt ngưỡng phục hồi đến hết tháng 12 | 164/1.014 (16,2%) | 164/1.014 (16,2%) |
| Tỷ lệ lỗi app tháng 9, nhóm chịu sự cố | 44,8% | 44,8% |
| Tỷ lệ lỗi app tháng 10, nhóm chịu sự cố | 2,9% | 2,9% |
| Lượt đăng nhập thiếu | 502 | 502 |
| Độ phủ dữ liệu đăng nhập | 119.498/120.000 (99,6%) | 119.498/120.000 (99,6%) |
| Cờ đăng nhập thiếu | 0 | 502 |

Danh sách khách trong từng nhóm, kết quả đổi kênh, bảng phục hồi, chuỗi giao dịch và độ phủ theo tháng, quốc gia đều khớp.

Nhóm Silent Churn và chuỗi đăng nhập, dòng tiền cũng khớp trước–sau.

## 1. Chuyển kênh trong tháng 9

Nhóm phân tích có trung bình ít nhất 5 giao dịch mỗi tháng trong tháng 6–8, với ít nhất 50% qua app.
Một khách được ghi nhận có dấu hiệu đổi kênh khi lượt app giảm ít nhất 25%, lượt ATM và chi nhánh tăng, và tổng giao dịch tháng 9 đạt ít nhất 90% mốc của chính khách đó.

| Chỉ số tháng 9 | Chịu sự cố | Đối chiếu |
|---|---:|---:|
| Số khách đủ điều kiện | 2.787 | 2.278 |
| Giao dịch app giảm ít nhất 25% | 2.028/2.787 (72,8%) | 666/2.278 (29,2%) |
| Đổi kênh và giữ tổng giao dịch | 821/2.787 (29,5%) | 169/2.278 (7,4%) |
| Tổng giao dịch giảm ít nhất 20% | 1.014/2.787 (36,4%) | 534/2.278 (23,4%) |

Trong tháng 9, tỷ lệ thất bại trên số lần thử app là **44,8%** ở nhóm chịu sự cố và **2,9%** ở nhóm đối chiếu.
Dấu hiệu đổi kênh với tổng giao dịch được giữ xuất hiện ở **821/2.787 (29,5%)** khách chịu sự cố và **169/2.278 (7,4%)** khách đối chiếu.
Tỷ lệ ở nhóm đối chiếu cho thấy dao động thông thường cũng có thể thỏa quy tắc nhận diện.

![Giao dịch theo kênh quanh sự cố app](channels.png)

## 2. Phục hồi sau sự cố

Xét khách thuộc nhóm chịu sự cố có tổng giao dịch tháng 9 giảm ít nhất 20% so với mốc cá nhân.
Tháng phục hồi là tháng đầu tiên từ tháng 10 đến tháng 12 có tổng giao dịch đạt ít nhất 90% mốc. Chỉ số này đo lần đầu vượt ngưỡng.

| Tình trạng hỗ trợ cuối tháng 9 | Số khách | Tháng 10 | Tháng 11 | Tháng 12 | Chưa đạt đến hết tháng 12 |
|---|---:|---:|---:|---:|---:|
| Không có yêu cầu tồn | 643 | 285 | 181 | 84 | 93 |
| Còn yêu cầu tồn | 371 | 146 | 102 | 52 | 71 |
| Tổng | 1.014 | 431 | 283 | 136 | 164 |

Tỷ lệ lỗi app của nhóm chịu sự cố lần lượt là **44,8%** trong tháng 9 và **2,9%** trong tháng 10.
Trong nhóm đã giảm giao dịch mạnh, **164/1.014 (16,2%)** chưa từng đạt lại ngưỡng đến hết tháng 12.
Trong tháng 10, tỷ lệ lần đầu phục hồi là **146/371 (39,4%)** ở khách còn yêu cầu tồn và **285/643 (44,3%)** ở khách không có yêu cầu tồn cuối tháng 9.
Đến hết tháng 12, tỷ lệ chưa từng phục hồi ở hai nhóm lần lượt là **71/371 (19,1%)** và **93/643 (14,5%)**.
So sánh này mô tả liên hệ trong kịch bản, vì tình trạng hỗ trợ và mức giảm giao dịch đều có thể phản ánh mức độ ảnh hưởng ban đầu.

![Tháng đầu tiên phục hồi theo tình trạng hỗ trợ](recovery.png)

## 3. Khoảng trống ghi nhận lượt đăng nhập

| Tháng | Quốc gia | Dòng thiếu | Tổng dòng | Tỷ lệ thiếu | Dòng thiếu vẫn có giao dịch app |
|---|---|---:|---:|---:|---:|---:|
| 2024-07 | Germany | 502 | 2.509 | 20,0% | 468 |

Nếu tháng và quốc gia có nhiều lượt đăng nhập thiếu nhưng vẫn ghi nhận giao dịch app, biểu đồ đăng nhập chịu ảnh hưởng của độ phủ dữ liệu.
Cờ trong bản sạch giúp nhận diện các dòng thiếu khi tính chỉ số đăng nhập.

![Tỷ lệ thiếu lượt đăng nhập theo tháng và quốc gia](login_coverage.png)

## 4. Dấu hiệu Silent Churn

Mốc cá nhân là trung bình tháng 6–8, với ít nhất hai tháng quan sát được lượt đăng nhập, mức đăng nhập nền dương và dòng tiền vào trong ít nhất hai tháng.
Khách có dấu hiệu Silent Churn khi hai tháng liên tiếp trong tháng 10–12 có lượt đăng nhập đạt ít nhất 90% mốc và dòng tiền vào còn tối đa 60%.
Cột cuối đo hai tháng liên tiếp vắng khoản lương trong số khách đủ điều kiện đã nhận lương ít nhất hai tháng ở kỳ nền.

| Nhóm | Khách đủ điều kiện | Có dấu hiệu Silent Churn | Vắng khoản lương định kỳ |
|---|---:|---:|---:|
| Chịu sự cố | 5.238 | 319/5.238 (6,1%) | 571/2.899 (19,7%) |
| Đối chiếu | 4.261 | 112/4.261 (2,6%) | 75/2.355 (3,2%) |

![Đăng nhập và dòng tiền của khách có dấu hiệu Silent Churn](silent_churn.png)

Biểu đồ lấy trung bình tỷ lệ so với mốc của từng khách được gắn dấu hiệu. Dòng tiền và khoản nhận lương là tín hiệu mô phỏng về mức sử dụng ngân hàng chính.

Các tỷ lệ phản ánh dữ liệu mô phỏng. So sánh giữa hai nhóm giúp đọc kết quả quanh sự cố trong kịch bản này.
