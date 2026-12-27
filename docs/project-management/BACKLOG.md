# Backlog Capstone Project

Theo dõi phân công và tiến độ theo từng hạng mục bàn giao. Khi hoàn thành, gắn tệp hoặc kết quả kiểm tra làm bằng chứng. [Tiến độ theo module](../PROGRESS.md) · [Hướng dẫn viết plan](plans/README.md)

Trạng thái gồm **Chưa làm**, **Đang làm**, **Bị chặn** và **Hoàn thành**.

[Kế hoạch hoàn thiện rubric và báo cáo độc lập](plans/2026-12-09-rubric-closure-and-standalone-report.md) liên kết BA-01, DATA-01, EDA-02, CLN-01, MON-01 và DOC-02.

| Mã | Module | Đầu ra | Người phụ trách | Trạng thái | Plan hoặc bằng chứng |
|---|---|---|---|---|---|
| DATA-01 | 1 | Dữ liệu Silent Churn v2 và từ điển dữ liệu (Markdown & Excel) | Trương Minh Phúc | Hoàn thành | [Dữ liệu thô](../../data/raw/) · [Từ điển MD](../../data/data_dictionary.md) · [Từ điển Excel](../../data/data_dictionary.xlsx) |
| BA-01 | 1 | Bộ KPI nghiệp vụ, phạm vi và mẫu số | Trương Minh Phúc | Hoàn thành | [KPI trong từ điển](../../data/data_dictionary.md#kpi-nghiệp-vụ) |
| EDA-01 | 2 | Báo cáo về chuyển kênh, phục hồi và Silent Churn | Nguyễn Hải Dương | Hoàn thành | [EDA](../../01_eda/pilot/EDA_RAW.md) |
| EDA-02 | 2 | Phân phối, tương quan và churn theo nhóm hồ sơ Kaggle | Nguyễn Hải Dương | Hoàn thành | [EDA hồ sơ](../../01_eda/kaggle/EDA_KAGGLE.md) |
| CLN-01 | 3 | Dữ liệu sạch và báo cáo đối chiếu trước–sau | Trương Minh Phúc | Hoàn thành | [Chất lượng](../../data/clean/QUALITY.md) · [Đối chiếu](../../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) |
| FE-01 | 4 | Bảng đặc trưng hành vi và RFM có quy tắc kiểm tra | Trần Quang Hưng | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5.md) · [Từ điển đặc trưng](../../03_feature_engineering/output/FEATURE_DICTIONARY.md) |
| FE-02 | 4 | Kiểm kê 29 đặc trưng và ablation ghép cặp trên train | Trần Quang Hưng | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Báo cáo đặc trưng](../../04_model_development/output/audit/features/FEATURE_AUDIT.md) |
| MOD-01 | 5 | Mô hình phân loại churn và kết quả đánh giá | Lê Nguyễn Phước Thành | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5.md) · [Kết quả đánh giá](../../04_model_development/output/classification/REPORT.md) |
| MOD-02 | 5 | Mô hình phân cụm và hồ sơ các phân khúc | Đỗ Hoàng Nam Khánh | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5.md) · [Phân cụm](../../04_model_development/output/segmentation/SEGMENTATION_REPORT.md) · [Ma trận giữ chân](../../04_model_development/output/retention/REPORT.md) |
| MOD-03 | 5 | Baseline, calibration, bootstrap, nhóm khách và chín kịch bản B | Lê Nguyễn Phước Thành | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Kết quả phân loại](../../04_model_development/output/audit/README.md) |
| MOD-04 | 5 | Bootstrap phân cụm, đổi cụm theo seed và ablation E6 | Đỗ Hoàng Nam Khánh | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Báo cáo phân cụm](../../04_model_development/output/audit/segments/SEGMENT_AUDIT.md) |
| MOD-05 | 5 | Mô phỏng bốn chính sách giữ chân qua 27 kịch bản | Nguyễn Hải Dương | Hoàn thành | [Plan](plans/2026-12-08-modules-4-5-deep-audit.md) · [Báo cáo giữ chân](../../04_model_development/output/audit/retention/REPORT.md) |
| DEP-01 | 6 | API (kèm cơ chế OOD), ứng dụng Streamlit và Docker local | Lê Nguyễn Phước Thành | Hoàn thành | [Kế hoạch](plans/2026-12-08-modules-6-7.md) · [Demo](../../05_model_deployment/README.md) |
| DEP-02 | 6 | Link HTTPS công khai, bảo mật vận hành và CI/CD từ `main` trên AWS | Lê Nguyễn Phước Thành | Hoàn thành | [Dashboard](https://churn.recruitai.io.vn/) · [API](https://churn.recruitai.io.vn/api/docs) · [Kiểm chứng](plans/2026-12-10-module-6-aws-deploy.md) |
| MON-01 | 7 | Phân phối drift, hiệu năng, vòng đời mô hình, điều kiện huấn luyện lại và notebook | Trần Quang Hưng | Hoàn thành | [Notebook](../../06_model_monitoring/monitoring_report.ipynb) · [Kết quả Q2](../../06_model_monitoring/README.md) |
| DOC-01 | 8 | Mã LaTeX, bìa, mục lục, tám chương và PDF xem trước | Đỗ Hoàng Nam Khánh | Hoàn thành | [Plan khởi tạo](plans/2026-12-08-initial-report.md) · [Hướng dẫn build](../report/README.md) |
| DOC-02 | 8 | Báo cáo PDF đọc độc lập, khuyến nghị giữ chân, vòng đời/OOD và phụ lục | Lê Nguyễn Phước Thành | Hoàn thành | [PDF báo cáo](../report/main.pdf) · [Kế hoạch hai pha](plans/2026-12-09-rubric-closure-and-standalone-report.md) · [Hướng dẫn build](../report/README.md) |
| DOC-03 | 8 | Slide thuyết trình PPTX và HUST Beamer | Trần Quang Hưng | Hoàn thành | [Slide PPTX](../presentation/slides.pptx) · [Slide PDF](../presentation/slides_v2.pdf) · [Mã nguồn](../presentation/slides_v2.tex) |
| DOC-04 | 8 | Quy tắc viết báo cáo, danh mục thuật ngữ và trực quan hóa bảy mục | Nguyễn Hải Dương | Hoàn thành | [Kế hoạch và kết quả](plans/2026-12-10-report-diagrams-and-terminology.md) |
