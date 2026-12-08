# Rủi ro churn theo phân khúc

Hai bảng dưới đây dùng cùng khách test. A dùng nhãn Kaggle và B dùng nhãn mô phỏng quý I/2025.
Cột ưu tiên đếm số khách nằm trong 10% có điểm cao nhất của từng thí nghiệm. Hành động là gợi ý từ hồ sơ cụm.

| Thí nghiệm | Cụm | Phân khúc | Khách test | Tỷ lệ churn | Điểm trung bình | Ưu tiên | Hành động khi ưu tiên |
|---|---:|---|---:|---:|---:|---:|---|
| A | 0 | Payroll interruption | 105 | 19.0% | 15.9% | 5 | Check whether payroll routing changed and offer help restoring direct deposit. |
| A | 1 | Established active customers | 767 | 19.3% | 18.3% | 61 | Maintain service quality and offer card or savings features aligned to observed use. |
| A | 2 | Regular account use | 218 | 16.1% | 13.7% | 13 | Continue standard service and monitor changes in account usage. |
| A | 3 | Low recent engagement | 358 | 25.7% | 26.3% | 66 | Ask about recent usage barriers and offer a short guided reactivation. |
| A | 4 | Support backlog | 52 | 19.2% | 18.6% | 5 | Assign open cases for follow-up and contact customers after resolution. |
| B | 0 | Payroll interruption | 105 | 25.7% | 19.6% | 102 | Check whether payroll routing changed and offer help restoring direct deposit. |
| B | 1 | Established active customers | 767 | 11.2% | 12.2% | 5 | Maintain service quality and offer card or savings features aligned to observed use. |
| B | 2 | Regular account use | 218 | 12.8% | 12.1% | 5 | Continue standard service and monitor changes in account usage. |
| B | 3 | Low recent engagement | 358 | 13.4% | 12.5% | 29 | Ask about recent usage barriers and offer a short guided reactivation. |
| B | 4 | Support backlog | 52 | 7.7% | 14.7% | 9 | Assign open cases for follow-up and contact customers after resolution. |

[Tổng hợp theo cụm](segment_risk.csv) · [Hành động theo khách](customer_actions.csv)

![Điểm churn theo cụm](segment_risk.png)
