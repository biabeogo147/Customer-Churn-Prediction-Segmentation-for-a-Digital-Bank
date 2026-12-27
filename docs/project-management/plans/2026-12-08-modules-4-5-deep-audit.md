# Module 4–5 — Kiểm chứng sâu và mô phỏng chính sách giữ chân

- Mã backlog · FE-02, MOD-03, MOD-04, MOD-05
- Người phụ trách · Lê Nguyễn Phước Thành, Trần Quang Hưng, Đỗ Hoàng Nam Khánh, Nguyễn Hải Dương
- Phụ thuộc · Silent Churn v2, bảng đặc trưng, mô hình A/B và phân hoạch đã lưu

## Mục tiêu và đầu ra

Đối chiếu tác động của đặc trưng tài chính, độ bền của phân loại và phân khúc, cùng lợi ích ròng kỳ vọng theo các giả định giữ chân. Giữ riêng bằng chứng của nhãn Kaggle, nhãn quý I mô phỏng và lựa chọn chính sách.

## Các bước

- [x] Kiểm kê 29 đặc trưng trên train, báo cặp Spearman cao và chạy ablation ghép cặp 5 fold × 3 seed.
- [x] Đánh giá baseline, bootstrap theo khách, calibration, nhóm quốc gia/giới tính và 9 tổ hợp lịch sử/nhãn quý I.
- [x] Đo ổn định cụm với 50 lần lấy lại mẫu train, theo dõi đổi cụm giữa lịch sử và kiểm tra E6 ở K=4/5 trong fold.
- [x] So sánh bốn chính sách giữ chân qua 27 kịch bản chi phí, hiệu quả và biên lợi nhuận.
- [x] Cập nhật Chương 4–5, phụ lục, lệnh tái chạy, tiến độ và bằng chứng.

## Tiêu chí hoàn thành

- Các kết quả so sánh dùng cùng tập khách cố định. Mỗi lần fit tiền xử lý và mô hình ablation chỉ thấy phần train tương ứng.
- Có tệp cấp fold, lần lấy mẫu, lịch sử, nhóm và kịch bản đủ để truy lại các số trong báo cáo.
- Chính sách kinh tế tuân thủ ngân sách tối đa 150 khách và tách ca churn quan sát khỏi lợi ích kỳ vọng.

## Bằng chứng

- Đã chạy lại lịch sử thay thế qua generator, cleaning và tạo đặc trưng. Seed 42 / 202501 khớp nhãn, tháng sự kiện và các chỉ số tham chiếu. [Chỉ mục kết quả](../../../04_model_development/output/audit/README.md)
- Đã kiểm tra 29 trường, 210 dòng điểm fold, 2.000 mẫu bootstrap mỗi thí nghiệm, 50 lần fit cụm và 108 kết quả chính sách. Chạy toàn bộ bộ kiểm thử đạt 45/45.
- Đã build PDF 29 trang và kiểm tra bố cục Chương 4–5 và Phụ lục A. [Hướng dẫn tái tạo PDF](../../report/README.md) · [Tiến độ](../../PROGRESS.md)
