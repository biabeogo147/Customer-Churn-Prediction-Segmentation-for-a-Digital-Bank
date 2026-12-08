# Backlog Capstone Project

Nhận việc bằng cách điền tên người phụ trách và cập nhật trạng thái. Với việc nhiều bước, gắn plan tương ứng. Khi hoàn thành, gắn tệp hoặc kết quả kiểm tra làm bằng chứng. [Tiến độ theo module](../PROGRESS.md) · [Hướng dẫn viết plan](plans/README.md)

Trạng thái gồm **Chưa làm**, **Đang làm**, **Bị chặn** và **Hoàn thành**. Chỉ ghi **Bị chặn** khi hàng liên quan mô tả phần phụ thuộc còn thiếu.

| Mã | Module | Đầu ra | Người phụ trách | Trạng thái | Plan hoặc bằng chứng |
|---|---|---|---|---|---|
| DATA-01 | 1 | Dữ liệu Silent Churn v2 và từ điển dữ liệu | Chưa phân công | Hoàn thành | [Dữ liệu thô](../../data/raw/) · [Từ điển](../../data/data_dictionary.md) |
| BA-01 | 1 | Bộ KPI nghiệp vụ đã thống nhất | Chưa phân công | Chưa làm | [Tiến độ](../PROGRESS.md) |
| EDA-01 | 2 | Báo cáo về chuyển kênh, phục hồi và Silent Churn | Chưa phân công | Hoàn thành | [EDA](../../01_eda/pilot/EDA_RAW.md) |
| EDA-02 | 2 | Phân tích tỷ lệ churn theo nhóm khách hàng Kaggle | Chưa phân công | Chưa làm | [Khung chương EDA](../report/chapters/02-exploratory-data-analysis.tex) |
| CLN-01 | 3 | Dữ liệu sạch và báo cáo đối chiếu trước–sau | Chưa phân công | Hoàn thành | [Chất lượng](../../data/clean/QUALITY.md) · [Đối chiếu](../../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) |
| FE-01 | 4 | Bảng đặc trưng hành vi và RFM có quy tắc kiểm tra | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5.md) · [Từ điển đặc trưng](../../03_feature_engineering/output/FEATURE_DICTIONARY.md) |
| FE-02 | 4 | Kiểm kê 29 đặc trưng và ablation ghép cặp trên train | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Báo cáo đặc trưng](../../04_model_development/output/audit/features/FEATURE_AUDIT.md) |
| MOD-01 | 5 | Mô hình phân loại churn và kết quả đánh giá | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5.md) · [Kết quả đánh giá](../../04_model_development/output/classification/REPORT.md) |
| MOD-02 | 5 | Mô hình phân cụm và hồ sơ các phân khúc | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5.md) · [Phân cụm](../../04_model_development/output/segmentation/SEGMENTATION_REPORT.md) · [Ma trận giữ chân](../../04_model_development/output/retention/REPORT.md) |
| MOD-03 | 5 | Baseline, calibration, bootstrap, nhóm khách và chín kịch bản B | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Kết quả phân loại](../../04_model_development/output/audit/README.md) |
| MOD-04 | 5 | Bootstrap phân cụm, đổi cụm theo seed và ablation E6 | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Báo cáo phân cụm](../../04_model_development/output/audit/segments/SEGMENT_AUDIT.md) |
| MOD-05 | 5 | Mô phỏng bốn chính sách giữ chân qua 27 kịch bản | Codex | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Báo cáo giữ chân](../../04_model_development/output/audit/retention/REPORT.md) |
| DEP-01 | 6 | API và ứng dụng Streamlit chạy bằng Docker local | Codex | Hoàn thành | [Kế hoạch](plans/2026-12-08-modules-6-7.md) · [Demo](../../05_model_deployment/README.md) |
| DEP-02 | 6 | Triển khai cloud và xác minh link cho bài nộp | Chưa phân công | Chưa làm | [Yêu cầu và cách chạy local](../../05_model_deployment/README.md) |
| MON-01 | 7 | Báo cáo drift, hiệu năng và điều kiện huấn luyện lại | Codex | Hoàn thành | [Kế hoạch](plans/2026-12-08-modules-6-7.md) · [Kết quả Q2](../../06_model_monitoring/README.md) |
| DOC-01 | 8 | Mã LaTeX, bìa, mục lục, tám chương và PDF xem trước | Chưa phân công | Hoàn thành | [Plan khởi tạo](plans/2026-12-08-initial-report.md) · [Hướng dẫn build](../report/README.md) |
| DOC-02 | 8 | Nội dung báo cáo, khuyến nghị giữ chân và PDF nộp | Chưa phân công | Đang làm | [Báo cáo và hướng dẫn build](../report/README.md) có Chương 1–7 và phụ lục kiểm chứng Module 4–5. |
| DOC-03 | 8 | Slide PPTX và demo thuyết trình | Chưa phân công | Chưa làm | [Tiến độ](../PROGRESS.md) |
