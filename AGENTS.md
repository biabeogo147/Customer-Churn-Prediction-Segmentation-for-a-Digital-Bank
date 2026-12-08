# Hướng dẫn làm việc với Capstone Project

## Chạy Silent Churn v2

Chạy từ thư mục `Capstone_Project`. Cần Python 3, NumPy, pandas và Matplotlib. Bộ kiểm thử dùng pytest.

```bash
python 00_data_generation/generate_synthetic.py --seed 42
python 01_eda/analyze_raw_pilot.py
python 02_data_cleaning/clean_data.py
python 01_eda/analyze_raw_pilot.py --compare-with data/clean --output-dir 02_data_cleaning/eda
python -m pytest -q
```

- Dữ liệu Kaggle nằm tại `data/Bank Customer Churn Prediction.csv`. Script ghi hai CSV giả lập vào `data/raw/`. Dùng `--output-dir` để thử seed khác ở thư mục riêng.
- EDA đọc từ `data/raw/` và ghi báo cáo cùng biểu đồ vào `01_eda/pilot/`. Báo mức đội giao dịch trên bản thô trước khi dùng bản đọc một dòng mỗi khóa cho phân tích hành vi. Dùng `--input-dir` và `--output-dir` để phân tích một lần sinh riêng.
- Script làm sạch xuất hai CSV và `QUALITY.md` vào `data/clean/`. Khi chạy một lần sinh riêng, truyền `--input-dir`, `--output-dir` và `--injection-log` tương ứng.
- EDA với `--compare-with data/clean` chạy cả hai bản và ghi báo cáo đối chiếu cùng biểu đồ vào `02_data_cleaning/eda/`.
- Hai bảng dùng khóa `customer_id` + `month`. Từ điển cột nằm ở `data/data_dictionary.md`.
- Seed 42 là dữ liệu chính. Chạy seed 43 và 44 ở thư mục riêng khi kiểm tra độ nhạy. Commit `36e5dd5` lưu bản v1.

## Quy ước dữ liệu và tiến độ

- Giữ hai CSV thô làm mốc. Lưu số liệu đối chiếu vào báo cáo chất lượng và báo cáo EDA trước–sau.
- Loại các bản sao hoàn toàn trong bảng giao dịch và báo lỗi khi khóa trùng có xung đột. Giữ `app_logins` thiếu dưới dạng NA và cờ `app_logins_missing`. Dùng `data/reference/injection_log.csv` để đối chiếu số bản sao và các khóa thiếu.
- Dùng nhãn `churn` Kaggle cho phân tích và đánh giá sau khi sinh dữ liệu. Khi thay đổi quy tắc mô phỏng, ghi lại giả định, tham số và seed trong từ điển dữ liệu.
- Kiểm tra khóa duy nhất trước khi cài lỗi, tổng giao dịch theo kênh, số lượt thử app, cân đối yêu cầu hỗ trợ và cân đối dòng tiền đến cent khi thay đổi generator. Báo cáo EDA ghi mẫu số, mốc so sánh và giới hạn của dữ liệu mô phỏng.

## Báo cáo và phối hợp công việc

- Theo dõi từng việc trong [backlog](docs/project-management/BACKLOG.md). Khi nhận việc, điền tên người phụ trách và đổi trạng thái. Khi hoàn thành, gắn kết quả hoặc tệp kiểm chứng.
- Ghi việc nhiều bước trong [thư mục plan](docs/project-management/plans/README.md) theo mẫu `YYYY-MM-DD-<task>.md`. Gắn mã backlog và cập nhật các bước sau mỗi thay đổi có ảnh hưởng đến kế hoạch.
- Cập nhật [PROGRESS.md](docs/PROGRESS.md) theo module khi có kết quả đã xác minh. Ghi đường dẫn đầu ra, trạng thái và phần việc còn lại.
- Mã báo cáo tiếng Anh nằm trong [docs/report](docs/report/README.md). Chạy các lệnh sau từ gốc repo để tạo `docs/report/build/main.pdf`.

```bash
cd docs/report
latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build main.tex
```
