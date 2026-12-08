# Hai thí nghiệm phân loại churn

- A sử dụng nhãn Kaggle với tỷ lệ dương 20.37%. Hồ sơ Kaggle là đầu vào cho mô hình chính.
- B sử dụng nhãn mô phỏng quý I/2025 với tỷ lệ dương 12.86%.
- Hai mô hình dùng chung phân hoạch 70/15/15. Tập test mô phỏng tổng quát hóa sang khách chưa thấy tại cùng mốc quan sát.
- Ngưỡng theo ngân sách được chọn trên validation. Các chỉ số @10% xếp hạng riêng đúng 10% khách test.

## Kết quả trên test

| Thí nghiệm | Mô hình | AP | ROC-AUC | Brier | Precision | Recall | F1 | Recall@10% | Lift@10% |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | Random Forest | 0.661 | 0.843 | 0.110 | 0.826 | 0.357 | 0.499 | 0.387 | 3.87 |
| B | Logistic Regression | 0.177 | 0.545 | 0.111 | 0.218 | 0.176 | 0.195 | 0.171 | 1.71 |

## Ablation với Logistic Regression

| Thí nghiệm | Bộ đặc trưng | AP CV trung bình | Độ lệch chuẩn |
|---|---|---:|---:|
| A | E1 | 0.439 | 0.034 |
| A | E5 | 0.430 | 0.030 |
| B | E1 | 0.136 | 0.014 |
| B | E2 | 0.142 | 0.013 |
| B | E3 | 0.148 | 0.016 |
| B | E4 | 0.145 | 0.011 |
| B | E5 | 0.173 | 0.016 |
| B | E6 | 0.170 | 0.015 |

E6 thử một cấu hình K-Means bốn cụm được học riêng trong từng fold, với quy trình tiền xử lý của ablation.
Điểm của B phản ánh các giả định sinh nhãn và nhiễu của mô phỏng.

[So sánh mô hình](comparison.csv) · [Metrics](metrics.csv) · [Ablation](ablation.csv) · [Calibration](calibration.png)

- A: [SHAP tổng thể](shap_A_global.png) · [Khách 15589017](shap_A_customer.png). Thang raw class probability.
- B: [SHAP tổng thể](shap_B_global.png) · [Khách 15619343](shap_B_customer.png). Thang raw log-odds.
