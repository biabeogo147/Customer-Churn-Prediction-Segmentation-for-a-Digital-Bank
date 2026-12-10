# Báo cáo Capstone · Sơ đồ, bảng và thuật ngữ

- Mã backlog · [DOC-04](../BACKLOG.md)
- Đầu ra · Quy tắc viết báo cáo, danh mục thuật ngữ tiếng Anh, năm sơ đồ Draw.io có nguồn chỉnh sửa, hai bảng LaTeX và bản PDF đã qua review hình ảnh.
- Phạm vi · Bảy mục đã được chọn trong bản PDF 46 trang, từ §1.4 đến §8.4 theo danh sách dưới đây. Trang PDF hiện tại chỉ dùng để định vị trước khi cập nhật. Báo cáo vẫn đọc độc lập, với dẫn chiếu giữa các mục, bảng và hình trong cùng PDF.

## 1. Quy tắc viết báo cáo

- [x] Bổ sung mục quy tắc báo cáo vào `AGENTS.md`, dẫn đến `docs/report/TERMINOLOGY.md`. Ưu tiên sơ đồ cho quy trình, timeline, nhánh và quan hệ giữa các thành phần. Ưu tiên bảng cho điều kiện, so sánh, mẫu số và hành động. Dùng văn xuôi để giải thích kết quả, giới hạn hoặc giả định cần sắc thái. Hình và bảng thay cho đoạn giải thích tương ứng, mỗi hình và bảng có tiêu đề, nhãn và dẫn chiếu nội bộ.
- [x] Tạo `docs/report/TERMINOLOGY.md` làm danh mục thuật ngữ được phép dùng. Kiểm kê thuật ngữ chuyên môn trong báo cáo hiện hành và các nhãn sẽ dùng ở bảy mục. Ghi cách viết tiếng Anh chuẩn, nghĩa trong dự án và tên viết tắt hoặc biến thể được phép. Ghi cả tên công nghệ và tên trường chuyên môn xuất hiện trong PDF. Ghi rõ `Silent Churn` là tên của chỉ báo đã định nghĩa trong dự án.
- [x] Quy định báo cáo chỉ dùng thuật ngữ chuyên môn trong danh mục, kể cả tiêu đề, caption, nhãn trong sơ đồ, bảng và phụ lục. Từ tiếng Anh thông thường dùng để viết câu nằm ngoài phạm vi từ điển. Khi cần thuật ngữ mới trong tương lai, xác minh đó là cách gọi tự nhiên, phổ biến trong ngành, ghi vào danh mục trước rồi mới dùng. Rà toàn văn để kiểm tra độ bao phủ của danh mục. Ghi riêng bất kỳ điểm nào cần quyết định nếu chuẩn hóa sẽ đòi hỏi sửa văn xuôi ngoài bảy mục được giao.

## 2. Thay đúng bảy đoạn hoặc nhóm đoạn đã chọn

| Mục | Hình hoặc bảng thay thế | Thông tin cần giữ |
|---|---|---|
| §1.4, trang PDF 7 | Sơ đồ `incident-timeline` với tháng 6–8 làm nền, sự cố tháng 9 và theo dõi tháng 10–12. Hiển thị 55% khách được chọn ngẫu nhiên, xác suất lỗi 45% so với mức thường 3% và nhánh thử lại qua ATM hoặc chi nhánh. | Seed 42, phần mô phỏng mùa vụ, phương trình sổ cái, khả năng tồn hỗ trợ hoặc gián đoạn nhận lương và việc chèn lỗi dữ liệu sau khi sinh hành vi. |
| §2.4, trang PDF 10–11 | Bảng ba hàng cho chuyển kênh, chưa phục hồi giao dịch và Silent Churn. Cột gồm nhóm đủ điều kiện, quy tắc và cửa sổ đo, kết quả `n/N (%)`. | Đối chiếu mọi ngưỡng và mẫu số với bản gốc. Giữ diễn biến lỗi app 44,8% xuống 2,9%, Hình 2.3–2.4 và giới hạn của chỉ báo mô phỏng. |
| §5.1, trang PDF 18 | Sơ đồ `model-evaluation` với hai nhánh nhãn A/B và phép chia chung theo khách. Thể hiện train 7.000 để fit, tinh chỉnh và hiệu chỉnh ngoài fold, validation 1.500 để chọn mô hình và ngưỡng, test 1.500 để đánh giá mô hình đã cố định. | Trình tự chọn mô hình → hiệu chỉnh trên train → chọn ngưỡng trên validation → đánh giá test. Giữ điều kiện cách AP tốt nhất không quá 0,01 khi chọn mô hình, công thức sinh nhãn B và phần giải thích các thành phần của công thức. |
| §6.4, trang PDF 26 | Sơ đồ `aws-deployment` hai luồng. Luồng truy cập đi từ trình duyệt qua Caddy trên EC2 tới Streamlit và FastAPI. Luồng phát hành đi từ push `main` qua GitHub Actions, OIDC, SSM, build, readiness và kiểm tra HTTPS. | Luồng gọi nội bộ Streamlit → FastAPI, nhánh quay về bản khỏe khi readiness lỗi, hai link công khai và đoạn nghiệm thu có ngày. |
| §7.1, trang PDF 27 | Sơ đồ `monitoring-cohorts` tách 7.000 khách train làm mốc drift khỏi 1.500 khách test Q1. Từ test loại 193 ca Q1 để còn 1.307 khách được chấm điểm cuối tháng 3. Ba nhánh tháng 6 lần lượt có 1.137, 1.137 và 1.133 khách còn theo dõi được. | Mẫu số của đánh giá Q2 theo điểm đã chốt cuối tháng 3, mẫu số dùng cho phân phối tháng 6, nhóm được chọn ở mỗi can thiệp và các giả định mô phỏng cần thiết. Ghi rõ chiều thời gian của điểm số và kết quả. |
| §7.4 và §8.2, trang PDF 29 và 32 | Bảng quyết định duy nhất ở §7.4 với các cột tín hiệu, điều kiện và hành động. Tách lỗi đối soát, thiếu log, gián đoạn lương hoặc giảm dòng tiền và suy giảm mô hình. §8.2 tham chiếu bảng ngay trong PDF. | Điều kiện hiệu năng đồng thời gồm dữ liệu login đạt kiểm tra, ít nhất 20 kết quả mỗi lớp, AP không cao hơn tỷ lệ churn và Recall@10% không cao hơn 10%. Giữ quy tắc đề xuất sau hai quý liên tiếp đủ nhãn, so sánh trên kỳ kiểm thử sau và các kết quả dùng để giải thích hành động ở §8.2. |
| §8.4, trang PDF 33 | Sơ đồ `retention-pilot` từ kiểm tra holdout thực tế có ngày → phân nhóm ngẫu nhiên → ba nhánh ưu tiên rủi ro, ưu tiên lợi ích ròng và phục vụ thông thường → đo cuối quý. | Cùng giới hạn và kênh liên hệ ở hai nhánh can thiệp, hỗ trợ thông thường ở cả ba nhánh, đo churn và đóng góp ròng trên mỗi khách được phân bổ so với nhóm phục vụ thông thường, kèm bất định. |

- [x] Tạo năm tệp chỉnh sửa được trong `docs/report/diagrams/` với phần mở rộng `.drawio`. Xuất đúng năm PDF vector tương ứng vào `docs/report/assets/diagrams/` bằng Draw.io Desktop với `--export --format pdf --crop`. Tệp PDF vector được LaTeX nhúng vào bản build thường. Nếu máy chưa có Draw.io Desktop trên PATH, dùng bản portable chính thức để export tại workspace. Canh hình theo khổ A4 và giữ cỡ chữ nhãn ít nhất 9 pt ở kích thước chèn thực tế. [Tài liệu xuất PDF bằng Draw.io](https://github.com/jgraph/drawio/wiki/Desktop-App)
- [x] Viết hai bảng trong LaTeX bằng kiểu bảng hiện có. Thay đúng phần văn xuôi đã chọn. Giữ các số, giả định, đồ thị, bảng bằng chứng và phần diễn giải có giá trị. Các đề xuất tùy chọn về Executive Summary, §3, §4, §5.4–5.5 và Phụ lục B để ngoài phạm vi sửa nội dung của đợt này.

## 3. Build và review screenshot độc lập

- [x] Build bằng `latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build main.tex` tại `docs/report`. Kiểm tra số liệu, ký hiệu, thuật ngữ, hyperlink, dẫn chiếu và sự khớp nhau giữa bản `.drawio` với PDF vector. Kiểm tra diff nội dung để xác nhận phạm vi bảy mục và các dẫn chiếu liên quan.
- [x] Render PNG bằng `pdftoppm` ở 150 DPI cho mọi trang có năm sơ đồ và hai bảng mới. Chụp toàn trang A4 để kiểm tra khả năng đọc, ngắt trang và caption. Thêm ảnh cắt sơ đồ hoặc bảng nếu cần kiểm tra chính xác điểm đầu và cuối của mũi tên, nhãn hay mẫu số.
- [x] Gọi một subagent độc lập **sau khi có ảnh từ PDF đã build**. Giao ảnh toàn trang, ảnh cắt cần thiết và tiêu chí. Reviewer đọc từ góc nhìn người nhận báo cáo, chỉ ra chỗ chữ quá nhỏ, nhãn thiếu đơn vị hoặc mẫu số, mũi tên mơ hồ, lỗi tương phản, vỡ dòng, hình bảng tràn lề hoặc thông tin phải suy đoán. Yêu cầu báo theo từng hình và bảng, dẫn rõ trang và vùng ảnh.
- [x] Xử lý các phát hiện, xuất lại từ Draw.io, build lại PDF và render lại các trang thay đổi. Cùng reviewer xác nhận bản sửa trước khi chốt. Ghi kết quả review vào plan và cập nhật backlog `DOC-04` cùng `PROGRESS.md`.

## Kết quả

Build thành công PDF 48 trang. Năm sơ đồ được xuất trực tiếp từ Draw.io Desktop và nhúng dưới dạng PDF vector. Hai bảng được dàn trang trong LaTeX. Báo cáo có liên kết ngoài đến nguồn Kaggle, dashboard và tài liệu API công khai. Các dẫn chiếu đến hình, bảng, chương và phụ lục nằm trong PDF.

Một subagent độc lập xem ảnh 150 DPI của cả bảy hình và bảng cùng các trang liền kề. Sau review, bản sửa làm rõ mẫu số trong sơ đồ sự cố và bảng EDA, cách dùng lại tập train và validation, nhóm khách còn được quan sát vào tháng 6, điều kiện recall và nhóm so sánh của pilot. Các nhãn chạm viền, trang chỉ chứa hình AWS, ngắt đoạn ở bảng cảnh báo và các dòng tràn trang đã được xử lý. Reviewer kiểm tra lại ảnh sửa và xác nhận các phát hiện đã được xử lý. Sau đó bỏ thêm ngắt trang cứng ở mục 5.6.1 để đoạn nối đứng cùng mục kế tiếp. Việc này dời các trang phía sau đi một trang. Các số trang dưới đây theo PDF cuối cùng.

| Thành phần | Trang PDF |
|---|---:|
| Sơ đồ sự cố app | 7 |
| Bảng quy tắc EDA | 11 |
| Sơ đồ thiết kế đánh giá | 18 |
| Sơ đồ triển khai AWS | 27 |
| Sơ đồ nhóm khách monitoring | 28 |
| Bảng điều kiện cảnh báo và hành động | 31 |
| Sơ đồ thiết kế pilot | 35 |
