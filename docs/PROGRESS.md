# Tiến độ Capstone Project

Cập nhật ngày 10/12/2026. Bản Silent Churn v2 bổ sung dòng tiền và khoản nhận lương định kỳ cho 10.000 khách trong 12 tháng. Seed 42 là bộ dữ liệu chính. Bản giao dịch thô có 120.120 dòng và mỗi bảng sạch có 120.000 dòng khách hàng–tháng.

[Backlog từng việc](project-management/BACKLOG.md) · [Kế hoạch của nhóm](project-management/plans/README.md)

| Module | Trạng thái | Kết quả hoặc phần việc còn lại |
|---|---|---|
| 1. Bài toán và sinh dữ liệu | Đã kiểm chứng KPI và từ điển | [Từ điển dữ liệu MD](../data/data_dictionary.md) và [Excel v2](../data/data_dictionary.xlsx) mô tả dữ liệu 2024, tiếp nối 2025, nhãn và điều kiện Q1/Q2, cách tính churn, CLV và chi phí giữ chân. Đã dọn toàn bộ tệp v1 cũ trong `00_data_generation/`. Hai CSV thô nằm trong [data/raw](../data/raw/). |
| 2. EDA | Đã đối chiếu trước–sau và hồ sơ gốc | [EDA Kaggle](../01_eda/kaggle/EDA_KAGGLE.md) có phân phối, tương quan và tỷ lệ churn theo tuổi, sản phẩm và số dư. [EDA sự cố](../01_eda/pilot/EDA_RAW.md) và [đối chiếu](../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) đo chuyển kênh, phục hồi và Silent Churn. |
| 3. Làm sạch dữ liệu | Đã kiểm chứng trên hồ sơ và bản mẫu | [Báo cáo chất lượng](../data/clean/QUALITY.md) ghi kiểm tra khóa, danh mục, tuổi và số dư cho 10.000 hồ sơ Kaggle. Hai bảng sạch có 120.000 dòng mỗi bảng sau khi loại 120 bản sao và giữ 502 ô login thiếu có cờ. |
| 4. Tạo đặc trưng | Đã kiểm chứng sâu | Bảng 10.000 khách tại 31/12/2024. Đã kiểm tra độ đầy đủ, tương quan và ablation trên train. [Từ điển đặc trưng](../03_feature_engineering/output/FEATURE_DICTIONARY.md) · [Báo cáo kiểm chứng](../04_model_development/output/audit/features/FEATURE_AUDIT.md) |
| 5. Phát triển mô hình | Đã kiểm chứng trên v2 | Có baseline, khoảng bootstrap test, phân tích nhóm khách, kiểm tra seed, độ bền cụm và 27 kịch bản giữ chân. [Chỉ mục kết quả](../04_model_development/output/audit/README.md) |
| 6. Triển khai | Đã xác minh AWS, OOD và CI/CD | Caddy phục vụ HTTPS (kèm security headers và giới hạn kích thước request) trên EC2 ở Ohio. API bổ sung endpoint `POST /score` có cơ chế sàng lọc OOD 4 mức và cache mô phỏng chiến dịch; container chạy non-root và `deploy.sh` tự dọn release/image cũ. [Dashboard](https://churn.recruitai.io.vn/) · [API](https://churn.recruitai.io.vn/api/docs) · [Hướng dẫn](../05_model_deployment/README.md) |
| 7. Giám sát | Đã tái tạo Q2 và chạy lưu notebook | So sánh phân phối train với ba nhóm tháng 6, hiệu năng từ điểm chốt 31/03, phân loại data shift và cảnh báo dựa trên 20 lần chạy bình thường. Đã chạy và lưu sẵn đầu ra trong [Notebook](../06_model_monitoring/monitoring_report.ipynb). [Phương pháp và đầu ra](../06_model_monitoring/README.md) |
| 8. Báo cáo và thuyết trình | Hoàn tất PDF báo cáo và slide PPTX/PDF | [PDF báo cáo](report/main.pdf) gồm bìa, Executive Summary, mục lục, 8 chương (bổ sung vòng đời mô hình, xử lý OOD, mở rộng đặc trưng, bảng phân công nhóm) và 2 phụ lục. Slide thuyết trình theo mẫu HUST nằm tại [slides.pptx](presentation/slides.pptx) và [slides_v2.pdf](presentation/slides_v2.pdf). |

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

## Module 4–5

- **Đặc trưng.** Ba cặp có Spearman trên 0,90 trên cùng 7.000 khách train. Sau khi bỏ các biến trùng lặp trong cả hai thiết kế đối chiếu, nhóm tài chính làm AP tăng 0,0293 cho B (15/15 fold) và giảm 0,0019 cho A. Theo tiêu chí validation của ablation, A chọn 26 trường và B chọn 28. [So sánh ghép cặp](../04_model_development/output/audit/features/paired_comparisons.csv)
- **Phân loại.** Random Forest A đạt AP 0,661 (baseline 0,203), ROC-AUC 0,843 và Lift@10% 3,87. Logistic Regression B đạt AP 0,177 (baseline 0,129), ROC-AUC 0,545 và Lift@10% 1,71. Với B, khoảng bootstrap 95% của chênh lệch AP là +0,0197 đến +0,0963, còn chênh lệch Brier và Recall@10% đều có khoảng chứa 0. Qua chín tổ hợp seed, AP của B nằm trong 0,165–0,206. [Bootstrap](../04_model_development/output/audit/classification/bootstrap.csv) · [Kịch bản seed](../04_model_development/output/audit/classification/sensitivity_B.csv)
- **Phân cụm.** ARI trung vị qua 50 lần bootstrap train là 0,952 trên cùng 1.500 khách validation. Khi sinh lại lịch sử, 54,4% và 52,9% khách test đổi cụm ở seed 43 và 44. Thêm nhãn K=5 vào mô hình B làm AP trung bình giảm khoảng 0,0001 qua các fold ghép cặp. Nhóm gián đoạn nhận lương chiếm 105/1.500 khách test và 102/150 liên hệ theo rủi ro. [Báo cáo phân cụm](../04_model_development/output/audit/segments/SEGMENT_AUDIT.md)
- **Giữ chân.** Với chi phí €6, uplift giả định 20% và biên quý 0,25%, ưu tiên theo lợi ích ròng đạt €1.139,84 kỳ vọng so với €505,54 khi ưu tiên theo rủi ro. Hai danh sách chứa lần lượt 24 và 33 ca churn mô phỏng. Chính sách kinh tế được chọn trong 24/27 kịch bản, với ba kịch bản chọn không liên hệ. [Báo cáo mô phỏng](../04_model_development/output/audit/retention/REPORT.md)

B và phân cụm dùng lịch sử cùng kỳ được tạo lại trong v2. Kết quả giữ chân phụ thuộc vào hiệu quả liên hệ giả định. Chưa có kết quả churn quý tiếp theo hay thử nghiệm can thiệp từ ngân hàng để xác nhận hai phần này.

## Module 6–7

- **Demo local.** API tái tạo kết quả Module 5 trên 1.500 khách test. Theo giả định cơ sở, Planner cho €505,54 và 33 ca quan sát khi ưu tiên theo rủi ro, so với €1.139,84 và 24 ca khi ưu tiên theo lợi ích ròng. [Ảnh Campaign Planner](report/assets/module67/campaign.png)
- **Theo dõi Q2.** 1.307 khách test còn đủ điều kiện tại 31/03. Vận hành bình thường và lỗi log cùng có 170 ca churn mô phỏng, AP 0,172. Kịch bản tài chính có 174 ca, AP 0,176. Tỷ lệ thiếu log tháng 4 đạt 21,2% trong kịch bản lỗi dù số giao dịch app khớp mốc bình thường. Trong kịch bản tài chính, 71 khách chuyển vào cụm gián đoạn lương từ nhóm khác, so với hai khách ở mốc bình thường. [Chỉ số theo kỳ](../06_model_monitoring/output/metrics.csv) · [Ma trận chuyển cụm](../06_model_monitoring/output/transitions.csv)

## Module 8

- **Báo cáo tiếng Anh.** Đã build PDF đầy đủ (gồm trang bìa, Executive Summary, mục lục, Chương 1–8 có bổ sung phân công nhóm, mở rộng đặc trưng, xử lý OOD, vòng đời mô hình và hai phụ lục). Các số liệu chính được đối chiếu với EDA, ablation, các bảng phân cụm, kết quả chiến dịch và monitoring Q2. [Kế hoạch và bằng chứng](project-management/plans/2026-12-09-module-8-final-report.md)
- **Slide thuyết trình.** Đã xây dựng bộ slide 16:9 theo chuẩn HUST (định dạng PowerPoint có thể chỉnh sửa [docs/presentation/slides.pptx](presentation/slides.pptx) và bản PDF [docs/presentation/slides_v2.pdf](presentation/slides_v2.pdf)).
- **Khuyến nghị giữ chân.** Chương 8 nối tín hiệu từng phân khúc với hành động và KPI, trình bày cách chia ngân sách và đề xuất thử nghiệm ngẫu nhiên ba nhóm để đo hiệu quả thực tế. [Nguồn Chương 8](report/chapters/08-final-report-and-presentation.tex)
