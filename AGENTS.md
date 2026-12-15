# Hướng dẫn làm việc với Capstone Project

Các thư mục pipeline đánh số liên tục từ `00_` theo thứ tự xử lý.

## Chạy Silent Churn v2

Chạy từ thư mục `Capstone_Project`. Cần Python 3, NumPy, pandas và Matplotlib. Bộ kiểm thử dùng pytest.

```bash
python 00_data_generation/generate_synthetic.py --seed 42
python 01_eda/analyze_raw_pilot.py
python 01_eda/analyze_kaggle_profiles.py
python 02_data_cleaning/clean_data.py
python 01_eda/analyze_raw_pilot.py --compare-with data/clean --output-dir 02_data_cleaning/eda
python -m pytest -q
```

- Dữ liệu Kaggle nằm tại `data/Bank Customer Churn Prediction.csv`. Script ghi hai CSV giả lập vào `data/raw/`. Dùng `--output-dir` để thử seed khác ở thư mục riêng.
- EDA đọc từ `data/raw/` và ghi báo cáo cùng biểu đồ vào `01_eda/pilot/`. Báo mức đội giao dịch trên bản thô trước khi dùng bản đọc một dòng mỗi khóa cho phân tích hành vi. Dùng `--input-dir` và `--output-dir` để phân tích một lần sinh riêng.
- EDA hồ sơ Kaggle dùng một dòng mỗi khách và nhãn gốc. Kết quả theo nhóm, thống kê phân phối và hình nằm trong `01_eda/kaggle/`.
- Script làm sạch xuất hai CSV và `QUALITY.md` vào `data/clean/`. Khi chạy một lần sinh riêng, truyền `--input-dir`, `--output-dir` và `--injection-log` tương ứng.
- EDA với `--compare-with data/clean` chạy cả hai bản và ghi báo cáo đối chiếu cùng biểu đồ vào `02_data_cleaning/eda/`.
- Hai bảng dùng khóa `customer_id` + `month`. Từ điển cột nằm ở `data/data_dictionary.md`.
- Seed 42 là dữ liệu chính. Chạy seed 43 và 44 ở thư mục riêng khi kiểm tra độ nhạy. Commit `36e5dd5` lưu bản v1.

## Chạy Module 4–5

Tạo môi trường Python 3.12 riêng, rồi chạy từ gốc Capstone:

```bash
python -m pip install -r 04_model_development/requirements.txt
python 03_feature_engineering/build_features.py
python 04_model_development/train_classifiers.py
python 04_model_development/segment.py
python 04_model_development/build_retention.py
```

- Bảng đặc trưng và từ điển nằm trong `03_feature_engineering/output/`. Nhãn Q1 mô phỏng và split theo khách nằm riêng trong `04_model_development/output/`.
- Giữ benchmark A trên nhãn Kaggle và thí nghiệm B trên nhãn mô phỏng thành hai kết quả riêng. Không học tham số làm sạch đặc trưng, hiệu chỉnh hoặc phân cụm trên tập test.
- Giữ bảng điểm, mô hình, hồ sơ cụm và ma trận giữ chân trong thư mục đầu ra Module 5. Khi chạy pipeline trên bộ dữ liệu khác, dùng các tùy chọn đường dẫn của script để tránh ghi đè kết quả chính.

### Kiểm chứng sâu Module 4–5

Chạy từ gốc `Capstone_Project` sau khi có mô hình A/B, phân cụm và ma trận giữ chân chính.

```bash
python 04_model_development/audit_features.py
python 04_model_development/audit_classification.py
python 04_model_development/audit_segments.py --history-43 04_model_development/output/audit/history/seed_43/customer_features.csv --history-44 04_model_development/output/audit/history/seed_44/customer_features.csv
python 04_model_development/audit_retention.py
python docs/report/build_audit_evidence.py
python -m pytest -q
```

- `audit_classification.py` chạy lại bước sinh, làm sạch và tạo đặc trưng của lịch sử seed 43 và 44. Bước tạo dữ liệu trung gian dùng thư mục tạm. Bảng đặc trưng theo seed nằm ở `output/audit/history`. Dùng `--reuse-histories` khi các lịch sử thay thế đã có sẵn.
- Giữ phân hoạch 7.000/1.500/1.500 cố định và dùng đúng mô hình đã lưu trong đánh giá test. Dùng cùng fold cho các biến thể ablation, học tiền xử lý trong mỗi fold. Bảng theo nhóm giữ mẫu số của từng nhóm và danh sách ưu tiên chung.
- Ghi rõ tham số giả định khi trình bày kinh tế giữ chân. Báo riêng số ca quan sát trong danh sách và lợi ích ròng kỳ vọng. [Chỉ mục kết quả](04_model_development/output/audit/README.md)

## Chạy demo và monitoring Module 6–7

Chạy từ gốc `Capstone_Project`, với Docker Desktop đang chạy.

```bash
docker compose up --build -d --wait
docker compose run --rm monitor
```

- Dashboard ở [localhost:8501](http://localhost:8501), đặc tả API ở [localhost:8000/docs](http://localhost:8000/docs). Demo dùng điểm B và K-means đã lưu. Compose đọc dữ liệu sạch 2024 qua mount chỉ đọc.
- Giữ chung snapshot chốt 31/03 và tập khách còn đủ điều kiện cho cả ba kịch bản Q2. Chỉ tính AP và Recall khi có nhãn quý. Giữ `NA` cho login thiếu và phân biệt cảnh báo dữ liệu với cảnh báo mô hình.
- Job `monitor` ghi kết quả vào `06_model_monitoring/output/`. Thư mục `histories/` chứa nối tiếp mô phỏng có thể tái tạo. [Hướng dẫn demo](05_model_deployment/README.md) · [Phương pháp monitoring](06_model_monitoring/README.md)

## Quy ước dữ liệu và tiến độ

- Giữ hai CSV thô làm mốc. Lưu số liệu đối chiếu vào báo cáo chất lượng và báo cáo EDA trước–sau.
- Loại các bản sao hoàn toàn trong bảng giao dịch và báo lỗi khi khóa trùng có xung đột. Giữ `app_logins` thiếu dưới dạng NA và cờ `app_logins_missing`. Dùng `data/reference/injection_log.csv` để đối chiếu số bản sao và các khóa thiếu.
- Dùng nhãn `churn` Kaggle cho phân tích và đánh giá sau khi sinh dữ liệu. Khi thay đổi quy tắc mô phỏng, ghi lại giả định, tham số và seed trong từ điển dữ liệu.
- Kiểm tra khóa duy nhất trước khi cài lỗi, tổng giao dịch theo kênh, số lượt thử app, cân đối yêu cầu hỗ trợ và cân đối dòng tiền đến cent khi thay đổi generator. Báo cáo EDA ghi mẫu số, mốc so sánh và giới hạn của dữ liệu mô phỏng.

## Báo cáo và phối hợp công việc

- Theo dõi từng việc trong [backlog](docs/project-management/BACKLOG.md). Khi nhận việc, điền tên người phụ trách và đổi trạng thái. Khi hoàn thành, gắn kết quả hoặc tệp kiểm chứng.
- Ghi việc nhiều bước trong [thư mục plan](docs/project-management/plans/README.md) theo mẫu `YYYY-MM-DD-<task>.md`. Gắn mã backlog và cập nhật các bước sau mỗi thay đổi có ảnh hưởng đến kế hoạch.
- Cập nhật [PROGRESS.md](docs/PROGRESS.md) theo module khi có kết quả đã xác minh. Ghi đường dẫn đầu ra, trạng thái và phần việc còn lại.
- Mã báo cáo tiếng Anh nằm trong [docs/report](docs/report/README.md). Chạy các lệnh sau từ gốc repo để tạo [docs/report/main.pdf](docs/report/main.pdf). Cấu hình latexmk lưu tệp trung gian trong `docs/report/build/`.
- Ưu tiên sơ đồ Draw.io cho quy trình, mốc thời gian và nhánh quyết định. Ưu tiên bảng cho điều kiện, so sánh, mẫu số và hành động. Dùng văn xuôi cho diễn giải, giả định và giới hạn cần giải thích. Khi đã đưa thông tin vào sơ đồ hoặc bảng, dùng dẫn chiếu nội bộ để tránh lặp lại đoạn mô tả.
- Lưu nguồn `.drawio` cùng bản PDF vector dùng để build. Mỗi hình và bảng có chú thích, đơn vị và mẫu số khi cần. Kiểm tra ảnh trang A4 sau khi build để bảo đảm chữ đọc được và hướng mũi tên rõ ràng.
- Chỉ dùng thuật ngữ chuyên môn đã có trong [TERMINOLOGY.md](docs/report/TERMINOLOGY.md), kể cả nhãn sơ đồ, tiêu đề, bảng, chú thích và phụ lục. Dùng cách gọi tiếng Anh tự nhiên, phổ biến trong ngành. Bổ sung và định nghĩa thuật ngữ trước khi đưa vào báo cáo. Báo cáo PDF chứa đủ nội dung để đọc độc lập và dùng dẫn chiếu nội bộ cho bằng chứng.

```bash
cd docs/report
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```
