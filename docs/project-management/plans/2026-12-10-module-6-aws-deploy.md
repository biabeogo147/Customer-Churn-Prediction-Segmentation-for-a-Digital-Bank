# Module 6 · Triển khai AWS

- Mã backlog · [DEP-02](../BACKLOG.md)
- Kết quả · [Dashboard HTTPS](https://churn.recruitai.io.vn/) và [API docs](https://churn.recruitai.io.vn/api/docs).

## Các bước đã hoàn thành

- [x] Kiểm tra Free Plan qua AWS profile `default`. Dựng một EC2 `t3.small` và Elastic IP tại Ohio bằng Terraform. Dùng VPC mặc định, security group mở 80/443 và SSM để quản trị.
- [x] Bàn giao Elastic IP `18.220.42.23`. Người dùng đặt DNS A tại VinaHost. Kiểm tra DNS công khai, chuyển hướng HTTP và chứng chỉ HTTPS do Caddy quản lý.
- [x] Cấu hình GitHub OIDC giới hạn đúng repo và nhánh `main`. Workflow chạy test, deploy đúng commit qua Systems Manager và kiểm tra hai endpoint HTTPS.
- [x] Mở Overview, Customer 360, Campaign Planner và Monitoring trên trình duyệt. Kiểm tra API docs, tra cứu hồ sơ, bốn chính sách chiến dịch và kịch bản monitoring tài chính qua endpoint công khai.
- [x] Cập nhật Chương 6 và build PDF. Ghi vận hành vào [hướng dẫn triển khai](../../../05_model_deployment/README.md).

## Bằng chứng

Lần push đầu tiên triển khai `fbdaf665dee2937f21b653d3779154e6510fec5a`. Header `X-Capstone-Commit` trên HTTPS trùng với SHA đó. Cả 87 kiểm thử Python và kiểm thử shell đều qua. Kiểm thử shell dùng một repo tạm và mô phỏng container lỗi readiness để xác minh gọi lại bản khỏe, báo thất bại và bỏ qua commit đã bị thay thế. [Lượt GitHub Actions đầu tiên](https://github.com/biabeogo147/Customer-Churn-Prediction-Segmentation-for-a-Digital-Bank/actions/runs/48454111817)
