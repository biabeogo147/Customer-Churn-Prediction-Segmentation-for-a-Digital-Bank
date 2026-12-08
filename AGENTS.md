# Hướng dẫn làm việc với Capstone Project

## Chạy bản thử

Chạy từ thư mục `Capstone_Project`. Cần Python 3, NumPy, pandas và Matplotlib. Bộ kiểm thử dùng pytest.

```bash
python 00_data_generation/generate_synthetic.py --seed 42
python 01_eda/analyze_raw_pilot.py
python 02_data_cleaning/clean_data.py
python 01_eda/analyze_raw_pilot.py --compare-with data/clean --output-dir 02_data_cleaning/eda
python -m pytest -q
```

- Dữ liệu Kaggle nằm tại `data/Bank Customer Churn Prediction.csv`. Script ghi hai CSV giả lập vào `data/raw/`. Dùng `--output-dir` để thử seed khác ở thư mục riêng.
- EDA đọc từ `data/raw/` và ghi báo cáo cùng biểu đồ vào `01_eda/pilot/`. Dùng `--input-dir` và `--output-dir` để phân tích một lần sinh riêng.
- Script làm sạch xuất hai CSV và `QUALITY.md` vào `data/clean/`. Khi chạy một lần sinh riêng, truyền `--input-dir`, `--output-dir` và `--injection-log` tương ứng.
- EDA với `--compare-with data/clean` chạy cả hai bản và ghi báo cáo đối chiếu cùng biểu đồ vào `02_data_cleaning/eda/`.
- Hai bảng dùng khóa `customer_id` + `month`. Từ điển cột nằm ở `data/data_dictionary.md`.

## Quy ước dữ liệu và tiến độ

- Giữ hai CSV thô làm mốc. Lưu số liệu đối chiếu vào báo cáo chất lượng và báo cáo EDA trước–sau.
- Giữ `app_logins` thiếu dưới dạng NA trong bản sạch và đọc cột này với kiểu `Int64` khi cần số nguyên cho phép thiếu. `app_logins_missing` đánh dấu đúng các ô thiếu. Dùng `data/reference/injection_log.csv` để đối chiếu khóa sau khi tạo cờ.
- Dùng nhãn `churn` Kaggle cho phân tích và đánh giá sau khi sinh dữ liệu. Khi thay đổi quy tắc mô phỏng, ghi lại giả định, tham số và seed trong từ điển dữ liệu.
- Kiểm tra khóa duy nhất, tổng giao dịch theo kênh, số lượt thử app và cân đối yêu cầu hỗ trợ khi thay đổi generator. Báo cáo EDA ghi mẫu số, mốc so sánh và giới hạn của dữ liệu mô phỏng.
- Cập nhật [PROGRESS.md](PROGRESS.md) theo module khi có kết quả đã xác minh. Ghi đường dẫn đầu ra, trạng thái và phần việc còn lại.
