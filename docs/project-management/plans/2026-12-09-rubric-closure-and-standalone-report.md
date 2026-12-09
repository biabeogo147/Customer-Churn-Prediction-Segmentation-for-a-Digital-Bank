# Hoàn thiện rubric và PDF tự chứa

- Mã backlog · [BA-01, DATA-01, EDA-02, CLN-01, MON-01, DOC-02](../BACKLOG.md)
- Đầu ra · Bằng chứng có thể tái tạo cho Module 1–3 và 7, notebook monitoring và PDF tiếng Anh có đủ phương pháp, kết quả và giới hạn để đọc độc lập.
- Thứ tự · Codex triển khai Pha 1, một subagent review Pha 1, xử lý phát hiện và xác nhận đạt, sau đó mới triển khai Pha 2. Một subagent khác review Pha 2 trên PDF đã build.

## Phạm vi

- Dùng bộ dữ liệu seed 42, pipeline hiện tại, mô hình đã lưu và kết quả Q2 chuẩn với seed 202504 cùng 20 lần mô phỏng bình thường. Pha 1 bổ sung kiểm tra, thống kê và tài liệu Markdown. Pha 2 đưa bằng chứng đã kiểm tra vào LaTeX và PDF.
- PDF không chứa tham chiếu tới bất kỳ tệp nào trong repo, gồm tên tệp dùng làm nguồn dẫn, đường dẫn, liên kết GitHub, README, notebook hoặc yêu cầu chạy mã để hiểu kết quả. Dùng tham chiếu nội bộ tới chương, bảng, hình và phụ lục. Tên biến, mô tả thuật toán và trích dẫn dữ liệu nguồn công khai được dùng khi cần. Các đường dẫn nội bộ để LaTeX nhúng hình và bảng thuộc quy trình build.
- Cloud, slide PPTX và demo thuyết trình tiếp tục theo dõi tại DEP-02 và DOC-03.

## Pha 1 · Code và Markdown

### 1. Kiểm tra hồ sơ Kaggle

- [x] Mở rộng bước đọc hồ sơ trong `02_data_cleaning/clean_data.py` để kiểm tra khóa trống hoặc trùng, `country`, `gender`, tuổi và số dư trước khi ghi đầu ra. Dùng tập giá trị hiện hành cho quốc gia và giới tính, tuổi nguyên từ 18 theo giả định hồ sơ khách trưởng thành, số dư hữu hạn và không âm. Báo số bản ghi không hợp lệ theo quy tắc. Dừng và nêu lý do nếu phát hiện dữ liệu không hợp lệ, theo cách xử lý lỗi đang dùng. Giữ số dư 0 hợp lệ.
- [x] Thêm vào `data/clean/QUALITY.md` bảng số hồ sơ, số lỗi theo quy tắc, số dòng được sửa hoặc loại và phạm vi tuổi, số dư quan sát. Giữ bảng trước–sau của lớp giao dịch và hành vi, gồm 120 bản sao và 502 ô login thiếu của seed 42.
- [x] Kiểm chứng trên CSV gốc và trường hợp có khóa trùng, danh mục sai, tuổi không hợp lệ hoặc số dư âm. Dùng thư mục tạm cho dữ liệu lỗi. Xác nhận cleaner từ chối đầu vào và giữ bộ đầu ra hợp lệ đã xuất. Xác nhận hồ sơ hợp lệ được dùng để đối soát số dư đầu kỳ với hai bảng sạch.

### 2. EDA hồ sơ khách Kaggle

- [x] Thêm `01_eda/analyze_kaggle_profiles.py` với `--customers` và `--output-dir`, mặc định ghi `01_eda/kaggle/`. Dùng một dòng mỗi khách và nhãn churn gốc. Xuất `EDA_KAGGLE.md`, các bảng máy đọc được và hình cho phân phối tuổi, phân phối số dư dương và tương quan Spearman. Báo riêng số dư bằng 0, tóm tắt giá trị biên và giữ các cực trị hợp lệ.
- [x] Dùng nhóm tuổi 18–29, 30–39, 40–49, 50–59, 60 trở lên. Trình bày riêng từng số sản phẩm quan sát được. Chia số dư thành nhóm bằng 0 và các khoảng theo tứ phân vị của số dư dương, ghi ngưỡng và cách xử lý giá trị đúng ngưỡng. Mỗi hàng có số khách, số ca churn và tỷ lệ. Lưu cách chọn biến cho heatmap. Kiểm tra thêm theo trạng thái hoạt động nếu cần diễn giải một chênh lệch đáng kể.
- [x] Xác minh từng cách chia nhóm bao phủ đủ 10.000 khách và 2.037 ca churn. Kiểm tra các mốc tuổi, số dư bằng 0 và nhóm ít khách. Chạy lại EDA sự cố app và đối chiếu trước–sau bằng mục hướng dẫn trong `AGENTS.md`.

### 3. KPI và từ điển dữ liệu

- [x] Bổ sung bảng KPI trong `data/data_dictionary.md` hoặc tài liệu nghiệp vụ cùng thư mục. Ghi công thức, đơn vị, phạm vi, kỳ đo và mẫu số cho churn Kaggle, churn mô phỏng Q1 và Q2, Silent Churn, CLV và retention cost. Đối chiếu số liệu churn với đúng tập mẫu. Ghi riêng đóng góp giữ chân theo quý `12 EUR + biên quý × số dư bình quân`, chi phí `6 EUR × số lượt liên hệ` và ngân sách 900 EUR nếu dùng đủ 150 lượt. Nêu dữ liệu còn cần để định lượng CLV.
- [x] Dùng `data/data_dictionary.md` làm bản hiện hành. Thêm đặc tả tiếp nối tới tháng 6/2025, lịch dừng bản ghi sau tháng sự kiện, điều kiện có nhãn Q1 và Q2, `churn_next_quarter_simulated`, `event_month` và `app_logins_missing`. Kiểm tra tên trường, kiểu, đơn vị, miền giá trị và quy tắc sinh theo output thực tế. Gắn ghi chú phiên bản cũ cạnh bộ Markdown/Excel trong `00_data_generation`, tôn trọng nội dung lưu trữ lịch sử.
- [x] Đối chiếu định nghĩa với bộ tạo nhãn Q1/Q2, dữ liệu sạch và logic chiến dịch. Phân biệt khách chưa đủ điều kiện với khách đủ điều kiện có nhãn 0 và tháng sự kiện trống.

### 4. Phân phối drift và notebook monitoring

- [x] Mở rộng `06_model_monitoring/run_monitoring.py` để xuất `feature_distributions.csv` cho `login_change`, `transaction_change`, `inflow_change`, dùng các snapshot đã có trong cùng lần chạy. Tập tham chiếu là train ngày 31/12/2024. Các tập tháng 6 gồm khách từ tập chấm điểm cuối tháng 3 còn đủ điều kiện ở mốc 30/06 theo từng kịch bản. Dùng chung biên histogram được xác định từ dữ liệu train cho từng biến, có khoảng đầu và cuối bao phủ giá trị ngoài miền train. Ghi số quan sát hợp lệ, số thiếu và tổng mẫu mỗi nhóm. Trường hợp ít giá trị khác nhau hoặc toàn bộ thiếu cần cho kết quả đọc được và có mẫu số rõ ràng.
- [x] Tạo `06_model_monitoring/monitoring_report.ipynb` và ghi cách tái tạo trong `06_model_monitoring/README.md`. Notebook đọc phân phối, drift, hiệu năng, cảnh báo và chuyển cụm từ các kết quả có sẵn. Hiển thị chung trục, cỡ mẫu, tỷ lệ thiếu, quy tắc cảnh báo và điều kiện xem xét huấn luyện lại. Phân biệt cohort đánh giá Q2 dùng điểm chốt tháng 3 với cohort còn quan sát được tháng 6. Giữ trạng thái API, dashboard và cách tính cảnh báo hiện hành.
- [x] Chạy `docker compose run --rm monitor` hoặc lệnh Python đã tài liệu hóa. Chạy notebook bằng kernel sạch từ đầu đến cuối và đối chiếu các bảng với cùng lượt chạy. Kiểm chứng tổng các khoảng bằng số quan sát hợp lệ, hợp lệ cộng thiếu bằng cỡ mẫu, và biên khoảng nhất quán giữa các tập. Kiểm tra mất log và gián đoạn nhận lương còn được diễn giải theo đúng kịch bản và ngưỡng hiện hành.

### Review Pha 1

- [x] Chạy `python -m pytest -q`, xác nhận các lệnh cleaning, EDA, monitoring và notebook hoàn thành, ghi lệnh, kết quả và vị trí đầu ra đã kiểm tra vào plan. Dùng kiểm thử hiện có và bổ sung kiểm tra hồi quy nhắm vào quy tắc mới khi cần.
- [x] Gọi **một subagent độc lập**, chỉ review. Cung cấp plan, phạm vi diff của Pha 1, lệnh đã chạy và các đầu ra. Reviewer đối chiếu các mục rubric với dữ liệu thực tế, kiểm tra mẫu số, xử lý thiếu, khả năng chạy lại notebook và hồi quy của pipeline.
- [x] Xử lý phát hiện ảnh hưởng đến yêu cầu, tính đúng hoặc khả năng chạy lại. Chạy lại phần bị ảnh hưởng và yêu cầu chính reviewer xác nhận các điểm đã sửa. Ghi kết luận trong plan, backlog và `docs/PROGRESS.md`. Chỉ sau khi Pha 1 đạt mới chỉnh nội dung hoặc build PDF của Pha 2.

**Bằng chứng chạy trước review.** Cleaner xuất 120.000 dòng mỗi bảng, loại 120 bản sao và giữ 502 giá trị login thiếu. EDA hồ sơ cho 10.000 khách và 2.037 nhãn churn. EDA sự cố trước và sau cleaning khớp mẫu hành vi. Monitoring dùng seed 202504 và 20 normal runs, cho 170, 170 và 174 sự kiện trong ba kịch bản trên cùng 1.307 khách chấm điểm. Đã chạy cả notebook bằng kernel mới và kiểm tra bốn cell code sinh đúng một hình. `pytest` dùng thư mục tạm trong workspace do quyền truy cập thư mục pytest của Windows, với 87 kiểm thử qua trước lượt review.

**Kết luận Pha 1.** Reviewer độc lập xác nhận đạt sau khi từ điển được bổ sung quy tắc tiếp nối 2025 theo từng trường, điều kiện can thiệp, mô phỏng nhãn, định nghĩa Silent Churn và mẫu số thực tế. Đã sinh lại từ điển từ seed 42 và đối chiếu nội dung với template. Reviewer cũng chạy độc lập bốn cell notebook và xác nhận số khách có mặt ở hai mốc là 1.137, 1.137 và 1.133 theo kịch bản.

## Pha 2 · PDF tiếng Anh đọc độc lập

- [x] Chương 1 · Thêm bảng nguồn dữ liệu, khóa nối, mốc quan sát và KPI. Phân biệt ba khái niệm churn, giải thích CLV và giả định chiến dịch theo quý. Thay chỉ dẫn tới tệp từ điển bằng dẫn chiếu phụ lục trong PDF.
- [x] Chương 2 · Nhúng biểu đồ tuổi, số dư, heatmap và bảng churn theo nhóm. Nêu cỡ mẫu, số ca, cách chia nhóm và kết quả nổi bật. Giữ phần EDA sự cố, mẫu số chuyển kênh, ngưỡng phục hồi và định nghĩa Silent Churn ngay trong chương.
- [x] Chương 3 · Trình bày quy tắc kiểm tra hồ sơ và bảng trước–sau cho cả ba nguồn. Giải thích 120 bản sao làm đội 1.098 giao dịch ở nhóm chịu sự cố tháng 10. Giải thích 502 lượt login thiếu có cờ, lượt login bằng 0 và ngày trống hợp lệ. Dùng số xác minh ở Pha 1.
- [x] Chương 7 · Nhúng hình phân phối, đối chiếu train với Q2 và đối chiếu giữa các kịch bản Q2. Ghi rõ các tập khách, công thức ngưỡng cảnh báo, bảng hiệu năng và logic xem xét huấn luyện lại. Nêu hành động cho từng loại cảnh báo và phạm vi kết luận từ dữ liệu mô phỏng.
- [x] Thêm phụ lục `docs/report/chapters/data-and-monitoring-evidence.tex`, đưa vào `main.tex`. Nhúng từ điển các cột mô phỏng, quy tắc nhãn Q1/Q2, ý nghĩa ô trống, mốc chia nhóm EDA và bảng kiểm tra/monitoring chi tiết. Tái sử dụng `docs/report/build_figures.py` khi chuẩn bị hình, dùng số liệu Pha 1 để đối soát. Cập nhật Executive Summary và Chương 8 nếu kết quả mới ảnh hưởng trực tiếp tới thông điệp hoặc khuyến nghị.
- [x] Rà toàn văn, gồm Chương 6, Executive Summary và phụ lục Module 4–5 cũ. Thay hướng dẫn xem tệp, notebook hoặc build guide bằng mô tả phương pháp, số liệu và tham chiếu nội bộ. Trình bày workflow triển khai và trạng thái local ngay trong PDF. Những hình và bảng tạo từ kết quả chạy phải hiển thị trong PDF với tên, đơn vị và mẫu số đủ để đọc.

### Review Pha 2

- [x] Chạy `latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build main.tex` tại `docs/report`. Rà log dẫn chiếu, trích toàn văn PDF và kiểm tra link trong tài liệu để phát hiện đường dẫn hoặc tên tệp nguồn bị lộ. Kiểm tra bản render, đặc biệt caption, đơn vị, tính nhất quán của mẫu số, chữ tiếng Việt và bảng phụ lục qua nhiều trang.
- [x] Gọi **một subagent độc lập khác**. Gửi đề bài và PDF đã build để reviewer đọc độc lập với repo. Yêu cầu trích số trang cho từng mục rubric, kiểm tra có đủ thông tin để hiểu phương pháp và đọc kết quả, và chỉ ra mọi câu dẫn người đọc ra tệp trong repo. Codex đối chiếu số liệu PDF với bằng chứng Pha 1 trong một lượt kiểm tra riêng.
- [x] Xử lý phát hiện, build lại, xác minh lại các trang bị ảnh hưởng và lấy xác nhận của cùng reviewer trước khi chốt. Cập nhật plan, backlog và `docs/PROGRESS.md` với phiên bản PDF, vị trí kết quả đã xác minh và kết luận của hai lượt review.

**Kết luận Pha 2.** Reviewer PDF đối chiếu trực tiếp với đề gốc. Đã bổ sung điều kiện huấn luyện lại đề xuất cho vận hành thực tế, thành phần từng tập giám sát, tử số và mẫu số cảnh báo, hai ma trận chuyển cụm đầy đủ và mean score theo nhóm. Đã sửa cách mô tả EDA và đưa hình giám sát theo tháng cạnh các ma trận. Reviewer xác nhận bản cuối 46 trang đạt và Chương 7 kết thúc gọn ở trang PDF 29. Bản dựng có 105 liên kết nội bộ hợp lệ, một liên kết nguồn Kaggle, không có tham chiếu tệp trong repo. Chapter 1–8 chiếm 29 trang. Đã render tất cả các trang và đối chiếu bảng EDA với dữ liệu xuất. Bộ kiểm thử sau lượt sửa Pha 1 cho 87 kết quả đạt.
