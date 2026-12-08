# Tiến độ Capstone Project

Cập nhật ngày 08/12/2026. Bản Silent Churn v2 bổ sung dòng tiền và khoản nhận lương định kỳ cho 10.000 khách trong 12 tháng. Seed 42 là bộ dữ liệu chính. Bản giao dịch thô có 120.120 dòng và mỗi bảng sạch có 120.000 dòng khách hàng–tháng.

[Backlog từng việc](project-management/BACKLOG.md) · [Kế hoạch của nhóm](project-management/plans/README.md)

| Module | Trạng thái | Kết quả hoặc phần việc còn lại |
|---|---|---|
| 1. Bài toán và sinh dữ liệu | Đã chạy v2 | [Script sinh dữ liệu](../00_data_generation/generate_synthetic.py) và [từ điển dữ liệu](../data/data_dictionary.md) mô tả sự cố app, thay đổi hành vi qua các tháng và cân đối dòng tiền. Hai CSV thô nằm trong [data/raw](../data/raw/). Còn chốt KPI nghiệp vụ cho bài nộp. |
| 2. EDA | Đã đối chiếu trước–sau | [EDA bản thô](../01_eda/pilot/EDA_RAW.md) và [báo cáo đối chiếu](../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) đo chuyển kênh, phục hồi, Silent Churn và mức đội giao dịch do sao chép. Còn mở rộng EDA theo các phân khúc và KPI đã chốt. |
| 3. Làm sạch dữ liệu | Hoàn thành trên bản mẫu v2 | [Script làm sạch](../02_data_cleaning/clean_data.py) xuất [bản sạch](../data/clean/) kèm [báo cáo chất lượng](../data/clean/QUALITY.md). Đã loại 120 bản sao giao dịch, giữ 502 ô NA và đối soát cả hai loại lỗi với [nhật ký](../data/reference/injection_log.csv). |
| 4. Tạo đặc trưng | Chưa bắt đầu | Tạo đặc trưng hành vi và giao dịch theo mốc quan sát. |
| 5. Phát triển mô hình | Chưa bắt đầu | Huấn luyện và đánh giá mô hình churn, phân cụm và mô tả từng nhóm khách. |
| 6. Triển khai | Chưa bắt đầu | Đóng gói API, giao diện tra cứu và triển khai demo. |
| 7. Giám sát | Chưa bắt đầu | Xây báo cáo drift và hiệu năng, xác định điều kiện huấn luyện lại. |
| 8. Báo cáo và thuyết trình | Đã có bản nháp Chương 1–3 | [Mã LaTeX và hướng dẫn build](report/README.md) đã có nội dung tiếng Anh về bài toán, dữ liệu, EDA và cleaning, cùng hai hình và hai bảng. Còn viết Chương 4–8, khuyến nghị giữ chân và chuẩn bị slide, demo. |

## Kết quả đã xác minh với seed 42

- **Silent Churn.** 319/5.238 khách đủ điều kiện chịu sự cố (6,1%) và 112/4.261 khách đối chiếu (2,6%) đạt tiêu chí. Trong số khách đủ điều kiện đã nhận lương ít nhất hai tháng ở kỳ nền, tỷ lệ vắng khoản lương hai tháng liên tiếp lần lượt là 19,7% và 3,2%.
- **Chuyển kênh và phục hồi.** Dấu hiệu đổi kênh xuất hiện ở 821/2.787 khách chịu sự cố (29,5%) và 169/2.278 khách đối chiếu (7,4%). Trong 1.014 khách giảm giao dịch mạnh, 164 khách (16,2%) chưa từng trở lại ngưỡng phục hồi đến hết tháng 12.
- **Tác động của lỗi dữ liệu.** 120 bản sao thêm 1.098 lượt vào tổng tháng 10, làm chỉ số toàn bộ khách bị đội 1,1% và chỉ số nhóm chịu sự cố bị đội 2,1%. Cleaner giữ cả 502 ô NA, 2.992 lượt đăng nhập bằng 0 và 1.646 ngày giao dịch trống hợp lệ. EDA trên tập một dòng mỗi khách–tháng cho cùng kết quả hành vi trước và sau cleaning.

## Độ nhạy theo seed

| Seed | Silent Churn, nhóm chịu sự cố | Silent Churn, nhóm đối chiếu | Mức đội giao dịch tháng 10 của nhóm chịu sự cố |
|---|---:|---:|---:|
| 42 | 319/5.238 (6,1%) | 112/4.261 (2,6%) | 2,1% |
| 43 | 272/5.220 (5,2%) | 88/4.303 (2,0%) | 2,5% |
| 44 | 284/5.241 (5,4%) | 117/4.271 (2,7%) | 2,0% |

Các lần chạy đã đối soát dòng tiền và số dư đến cent. Các tỷ lệ mô tả kết quả mô phỏng với cùng giả định nghiệp vụ. Bản v1 và kết quả EDA cũ được lưu tại commit `36e5dd5`.
