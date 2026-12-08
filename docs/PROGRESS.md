# Tiến độ Capstone Project

Cập nhật ngày 08/12/2026. Đã sinh và làm sạch dữ liệu mẫu cho 10.000 khách trong 12 tháng, rồi chạy lại EDA để đối chiếu. Mỗi bảng có 120.000 dòng khách hàng–tháng.

[Backlog từng việc](project-management/BACKLOG.md) · [Kế hoạch của nhóm](project-management/plans/README.md)

| Module | Trạng thái | Kết quả hoặc phần việc còn lại |
|---|---|---|
| 1. Bài toán và sinh dữ liệu | Đã chạy thử | [Script sinh dữ liệu](../00_data_generation/generate_synthetic.py) và [từ điển dữ liệu](../data/data_dictionary.md) mô tả kịch bản sự cố app và phản ứng của khách. Hai CSV thô nằm trong [data/raw](../data/raw/). Còn chốt KPI nghiệp vụ cho bài nộp. |
| 2. EDA | Đã đối chiếu trước–sau | [EDA bản thô](../01_eda/pilot/EDA_RAW.md) và [báo cáo đối chiếu](../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) về chuyển kênh, phục hồi và độ phủ đăng nhập. Còn mở rộng EDA theo các phân khúc và KPI đã chốt. |
| 3. Làm sạch dữ liệu | Hoàn thành trên bản mẫu | [Script làm sạch](../02_data_cleaning/clean_data.py) xuất [bản sạch](../data/clean/) kèm [báo cáo chất lượng](../data/clean/QUALITY.md). Cờ `app_logins_missing` khớp 502 khóa trong [nhật ký lỗi](../data/reference/injection_log.csv). |
| 4. Tạo đặc trưng | Chưa bắt đầu | Tạo đặc trưng hành vi và giao dịch theo mốc quan sát. |
| 5. Phát triển mô hình | Chưa bắt đầu | Huấn luyện và đánh giá mô hình churn, phân cụm và mô tả từng nhóm khách. |
| 6. Triển khai | Chưa bắt đầu | Đóng gói API, giao diện tra cứu và triển khai demo. |
| 7. Giám sát | Chưa bắt đầu | Xây báo cáo drift và hiệu năng, xác định điều kiện huấn luyện lại. |
| 8. Báo cáo và thuyết trình | Đã khởi tạo khung báo cáo | [Mã LaTeX và hướng dẫn build](report/README.md) đã có bìa, mục lục và tám chương theo đề. Còn viết nội dung, khuyến nghị giữ chân và chuẩn bị slide, demo. |

## Kết quả đã xác minh trên bản thử seed 42

- **Chuyển kênh.** 789/2.841 khách chịu sự cố (27,8%) có dấu hiệu đổi kênh và vẫn giữ được tổng giao dịch, so với 176/2.359 khách đối chiếu (7,5%).
- **Phục hồi.** Tỷ lệ lỗi app của nhóm chịu sự cố từ 44,6% trong tháng 9 về 3,1% trong tháng 10. Trong 1.091 khách bị giảm giao dịch mạnh, 199 khách (18,2%) chưa từng trở lại ngưỡng phục hồi đến hết tháng 12. Tỷ lệ phục hồi vào tháng 10 là 33,9% ở khách còn yêu cầu hỗ trợ tồn và 43,2% ở khách không có yêu cầu tồn.
- **Dữ liệu thiếu.** Đức có 502/2.509 dòng thiếu lượt đăng nhập trong tháng 7. Trong số này, 464 dòng vẫn ghi nhận giao dịch app. Bản sạch giữ 502 ô NA, đánh dấu bằng cờ, và bảo toàn 3.069 giá trị đăng nhập bằng 0 cùng 1.506 ngày giao dịch trống hợp lệ.
- **Đối chiếu sau làm sạch.** Kết quả đổi kênh, phục hồi và độ phủ đăng nhập khớp bản thô. Hai CSV thô đã được đối chiếu hàm băm trước và sau khi chạy.

Đã kiểm tra khóa khách hàng–tháng, đối soát giao dịch theo kênh, tồn yêu cầu hỗ trợ và khả năng tái tạo CSV cùng seed. Lần chạy riêng với seed 43 cho cùng xu hướng, với tỷ lệ đổi kênh là 27,3% ở nhóm chịu sự cố và 7,9% ở nhóm đối chiếu. Các kết quả trên mô tả kịch bản mô phỏng.
