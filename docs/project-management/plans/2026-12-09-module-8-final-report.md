# Module 8 · Hoàn thiện báo cáo Silent Churn

- Mã backlog · [DOC-02](../BACKLOG.md)
- Người phụ trách · Lê Nguyễn Phước Thành
- Phụ thuộc · Báo cáo LaTeX Chương 1–7 và các đầu ra kiểm chứng của Silent Churn v2, seed 42.

## Mục tiêu và đầu ra

Hoàn thiện PDF tiếng Anh với Executive Summary, khuyến nghị giữ chân cho năm phân khúc, giới hạn và đề xuất kiểm chứng thực tế. Bản build nằm tại `docs/report/build/main.pdf`. Slide và demo thuyết trình theo dõi tại DOC-03. Link cloud theo dõi tại DEP-02.

## Các bước

- [x] Đối chiếu số liệu với EDA, ablation, hồ sơ cụm, mô phỏng giữ chân và báo cáo monitoring.
- [x] Thêm Executive Summary sau bìa và trước mục lục.
- [x] Viết Chương 8 và thêm dẫn chiếu tới bảng, hình và bằng chứng nguồn.
- [x] Build PDF, xác minh số liệu và kiểm tra các trang mới. Cập nhật DOC-02 và tiến độ.

## Tiêu chí hoàn thành

- Executive Summary dài một trang. Nội dung chính khoảng 20–30 trang, chưa tính bìa, mục lục và phụ lục.
- Năm phân khúc có tín hiệu, hành động và KPI tương ứng. Báo cáo làm rõ mẫu số Q1/Q2 và phân biệt ca churn mô phỏng với lợi ích kỳ vọng.
- PDF build thành công. Mục lục, dẫn chiếu, bảng, hình và dấu tiếng Việt hiển thị đúng.

## Bằng chứng

- PDF A4 36 trang. Executive Summary ở trang PDF 2. Chương 1–8 chiếm 25 trang, từ trang PDF 5 đến 29. Bản build nằm ở `docs/report/build/main.pdf`. [Hướng dẫn build](../../report/README.md)
- Đã đối chiếu nhóm EDA, mức thay đổi AP, số lượt liên hệ, ca churn trong danh sách, 27 kịch bản kinh tế và mẫu số Q2 với dữ liệu nguồn. [EDA](../../../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) · [Module 4–5](../../../04_model_development/output/audit/README.md) · [Monitoring](../../../06_model_monitoring/README.md)
- Đã kiểm tra các trang PDF đã render, bìa tiếng Việt, bookmark và dẫn chiếu. [Executive Summary](../../report/chapters/executive-summary.tex) · [Chương 8](../../report/chapters/08-final-report-and-presentation.tex)
