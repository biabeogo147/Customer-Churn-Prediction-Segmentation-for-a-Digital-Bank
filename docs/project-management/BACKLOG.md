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
| FE-01 | 4 | Bảng đặc trưng hành vi và RFM có quy tắc kiểm tra | Chưa phân công | Chưa làm | [Khung chương đặc trưng](../report/chapters/04-feature-engineering.tex) |
| MOD-01 | 5 | Mô hình phân loại churn và kết quả đánh giá | Chưa phân công | Chưa làm | [Khung chương mô hình](../report/chapters/05-model-development.tex) |
| MOD-02 | 5 | Mô hình phân cụm và hồ sơ các phân khúc | Chưa phân công | Chưa làm | [Khung chương mô hình](../report/chapters/05-model-development.tex) |
| DEP-01 | 6 | API, ứng dụng Streamlit và link demo | Chưa phân công | Chưa làm | [Khung chương triển khai](../report/chapters/06-model-deployment.tex) |
| MON-01 | 7 | Báo cáo drift, hiệu năng và điều kiện huấn luyện lại | Chưa phân công | Chưa làm | [Khung chương giám sát](../report/chapters/07-model-monitoring.tex) |
| DOC-01 | 8 | Mã LaTeX, bìa, mục lục, tám chương và PDF xem trước | Chưa phân công | Hoàn thành | [Plan khởi tạo](plans/2026-12-08-initial-report.md) · [Hướng dẫn build](../report/README.md) |
| DOC-02 | 8 | Nội dung báo cáo, khuyến nghị giữ chân và PDF nộp | Chưa phân công | Đang làm | [Báo cáo](../report/README.md) đã có bản nháp Chương 1–3. |
| DOC-03 | 8 | Slide PPTX và demo thuyết trình | Chưa phân công | Chưa làm | [Tiến độ](../PROGRESS.md) |
