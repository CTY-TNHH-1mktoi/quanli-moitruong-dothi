# Kiểm tra mã bằng dữ liệu giả lập

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Các nhóm dưới đây chạy trực tiếp từ thư mục gốc repo. Cài `requirements.txt` cho các bài kiểm tra Flask và các bài dùng thư viện bên thứ ba của ứng dụng. Các bài dùng dữ liệu hoặc thành phần giả lập khi cần đến SQL Server, API môi trường hay mô hình Xanh Non. Bài stream dùng tensor PyTorch với model giả.

## Chuẩn bị đúng môi trường và thư mục

| Nhóm kiểm tra | Yêu cầu để chạy |
|---|---|
| Python/Flask với SQL và nguồn giả | Python đã cài `requirements.txt`; không cần SQL Server hoạt động hoặc file trọng số |
| Kiểm tra giờ nguồn (`test_source_time.py`) | Python 3.13 với thư viện chuẩn |
| JavaScript thuần (`test_air_overlay.cjs`, `test_air_grid.cjs`, `test_frontend_time.cjs`) | Node.js; không cần môi trường Python hoặc Microsoft Edge |
| Giao diện trên server tĩnh với API mock | Python có `requirements-dev.txt` và Microsoft Edge; chọn script trong [bảng trình duyệt](kiem-thu-trinh-duyet.md#server-mạng-và-lưu-trữ) |

`requirements-dev.txt` chỉ bổ sung Playwright, không cài các thư viện ứng dụng. Nếu chạy cả nhóm Flask và nhóm trình duyệt, cài cả hai file vào cùng interpreter. Các file `requirements-train.txt` và `requirements-convert.txt` dành cho tác vụ khác; không cần chúng để chạy các nhóm trên. Không phải mọi script trình duyệt đều dùng server tĩnh: bài góp ý/tích lũy còn import Flask và ghi SQLite tạm.

Để chỉ kiểm tra cách đọc giờ nguồn, chạy trực tiếp bằng Python 3.13 từ thư mục gốc repo.

```powershell
py -3.13 -B -m unittest discover -s tests -p test_source_time.py -v
```

Ví dụ tạo môi trường mới để kiểm tra cả backend và giao diện:

```powershell
py -3.13 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt -r requirements-dev.txt
& $python -m pip check
```

Nếu đã có môi trường ngoài checkout, chỉ đổi `$python` thành đường dẫn đầy đủ đến `python.exe` đó; vẫn đứng tại **gốc checkout đang kiểm tra**. Không chuyển sang repo chứa môi trường Python để chạy test, vì unittest discovery và các đường dẫn `tests/` sẽ đọc mã của thư mục hiện tại. Dùng `& $python --version` để xác nhận interpreter; không cần activate hoặc tạo lại môi trường đã có.

Chọn từng file bằng `-p` như bên dưới. `unittest discover -s tests` không có bộ lọc còn tìm các bài model, chuẩn bị dữ liệu và huấn luyện; chẳng hạn `test_cpu_nf4_training.py` dựng model nhỏ, đọc/ghi trọng số tạm và cập nhật adapter bằng bước học thật. Không dùng lệnh toàn bộ đó làm kiểm tra mặc định cho sparse checkout. `CHATBOT_PRELOAD=0` chỉ hoãn nạp model khi chạy ứng dụng, không biến các bài tích hợp thành mock.

## Chọn nhóm theo phần sửa

| File test | Nội dung kiểm tra | Phần được giả lập |
|---|---|---|
| `test_health.py` | HTTP 200/503, kết quả `SELECT 1`, timeout, đóng kết nối, HEAD và từ chối POST | Kết nối và kết quả SQL |
| `test_database_connections.py` | Đóng kết nối khi truy vấn/thoát giao dịch lỗi, thử lại schema và chỉ đưa kết quả đã commit vào cache | Kết nối, cursor, commit và lỗi SQL; nguồn/RF giả lập khi lưu số đo |
| `test_locations.py` | Lọc theo địa điểm, cache riêng, cập nhật đồng thời, báo cáo và ngữ cảnh chat không lẫn nơi khác | Schema, truy vấn, cập nhật số đo và sinh phản hồi |
| `test_monitoring_api.py` | Bốn API đọc số liệu/cảnh báo/phân tích từ chối địa điểm rỗng hoặc không tồn tại trước schema/truy vấn | Schema và truy vấn SQL |
| `test_environment_reports.py` | Thống kê bản ghi, dữ liệu thiếu, tiếng ồn, kỳ hợp lệ, lưu/mở báo cáo và lỗi SQL/JSON đã lưu | Repository/kết nối SQL giả; dữ liệu phân tích cố định |
| `test_environment_source.py` | Số/giờ nguồn hợp lệ, dữ liệu thiếu, JSON sai và chặn lưu lô nguồn lỗi | HTTP thời tiết/không khí, NoiseCapture, SQL và dự đoán RF |
| `test_source_time.py` | Từ chối chuỗi thiếu giờ hoặc ngày/offset sai, giữ đúng thời điểm của mốc lịch sử | Chuỗi giờ cố định, không cần thư viện ứng dụng hay SQL/HTTP/model |
| `test_monitoring_snapshots.py` | Khôi phục snapshot đúng nơi, JSON hỏng/quá sâu, số không hữu hạn, hết hạn/giờ tương lai và lỗi SQL | Hàng SQL, đồng hồ, cache và hàm cập nhật |
| `test_air_quality_map.py` | Giới hạn lưới, tọa độ, giờ nguồn, dữ liệu thiếu, lỗi nguồn và gộp yêu cầu đồng thời | Kết nối SQL và phản hồi HTTP nguồn |
| `test_noise_data.py` | GeoJSON sai cấu trúc, ô không hợp lệ, số 0, giờ đo lịch sử và giữ cache cũ khi tải lỗi | ZIP trong bộ nhớ, HTTP giả và cache trong thư mục tạm |
| `test_chat_source_times.py` | Tách giờ nguồn không khí/thời tiết/NoiseCapture khỏi giờ cập nhật, giữ offset, bỏ timestamp sai | Snapshot đầu vào cố định; không sinh câu trả lời |
| `test_chat_snapshot_freshness.py`, `test_chat_partial_air.py` | Cache thiếu giờ, tuổi snapshot theo múi giờ Việt Nam, thiếu từng chỉ số PM/AQI, giữ trạng thái thời tiết cũ | Cache, đồng hồ và nguồn không khí; chặn SQL/model |
| `test_chat_forecast_isolation.py`, `test_chat_pm_forecast.py` | Dự báo bỏ qua SQL/schema và số hiện tại; nồng độ PM đúng đơn vị, tách khỏi US AQI; JSON/SSE khớp nhau | Dự báo và đồng hồ cố định; chặn SQL/schema, nguồn không khí hiện tại và model |
| `test_chat_forecast_scope.py` | Chủ đề và thời gian câu nối tiếp, thiếu dự báo, đúng địa điểm, JSON/SSE khớp nhau | Nguồn dự báo, đồng hồ và luồng hội thoại cần sinh chữ |
| `test_chat_stream.py` | JSON/SSE, tiếng Việt, cờ viết tiếp, lỗi sinh, yêu cầu bận và hủy khi ngắt kết nối | Hàm sinh chữ hoặc model/tokenizer giả |

Ví dụ chạy từng nhóm để thấy rõ lỗi thuộc phần nào:

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B -m unittest discover -s tests -p test_health.py -v
& $python -B -m unittest discover -s tests -p test_locations.py -v
& $python -B -m unittest discover -s tests -p test_environment_reports.py -v
& $python -B -m unittest discover -s tests -p test_air_quality_map.py -v
& $python -B -m unittest discover -s tests -p test_noise_data.py -v
& $python -B -m unittest discover -s tests -p test_chat_source_times.py -v
& $python -B -m unittest discover -s tests -p test_chat_forecast_scope.py -v
& $python -B -m unittest discover -s tests -p test_chat_stream.py -v
```

Đọc cả dòng `Ran N tests` và kết quả cuối lệnh. Nếu thấy `Ran 0 tests`, kiểm tra lại thư mục đang đứng, `-s tests` và tên file sau `-p`. Trong PowerShell, đọc `$LASTEXITCODE` ngay sau lệnh nếu cần ghi mã thoát. Với `OK (skipped=…)`, ghi riêng số bài đã qua và số bị bỏ qua. Ghi rõ lỗi import hoặc thiếu thư viện để phân biệt với lỗi assertion.

Các nhóm này chạy trực tiếp, không cần mở `app.py`, `run_project.cmd`, chạy migration SQL hay huấn luyện. Các timestamp trong fixture là dữ liệu kiểm thử cố định, không phải số đo mới.

Khi dùng API đọc giám sát, đối chiếu [hàng SQL đã lưu với snapshot cập nhật](api-hien-co.md#đọc-dữ-liệu-giám-sát-đã-lưu): `ChiTiet` của hàng mới nhất còn là chuỗi, lịch sử dùng thứ tự cũ → mới, còn cảnh báo/phân tích là mới → cũ. Chạy thêm `-p test_monitoring_api.py` khi sửa bước kiểm tra địa điểm; bài này không thử thứ tự trên SQL Server thật.

Để kiểm tra phần lấy số đo và khôi phục cache, dùng [các nhóm dữ liệu nguồn](kiem-thu-du-lieu-nguon.md#chạy-đúng-nhóm-kiểm-tra). Hướng dẫn đối chiếu điều kiện dùng lại snapshot, cache ô bản đồ và file NoiseCapture; tách lỗi nguồn khỏi lỗi SQL và dữ liệu thiếu.

Khi sửa đường truy vấn hoặc lưu dữ liệu, chạy thêm [kiểm tra kết nối và giao dịch SQL](kiem-thu-ket-noi-sql.md). Nhóm này kiểm tra đóng kết nối và cache sau lỗi commit bằng mock; không xác nhận rollback hoặc quyền SQL trên database thật.

Kiểm tra phép nội suy và màu US AQI bằng Node.js:

```powershell
node tests/test_air_overlay.cjs
```

Bài này đọc `static/air-overlay.js` và dữ liệu ngay trong file test, không gọi mạng hay backend. Kết quả mong đợi là 13 assertion qua; giá trị thiếu vẫn trong suốt, số 0 hợp lệ vẫn được giữ.

Khi sửa cách đọc hoặc hiển thị giờ, chạy thêm `node tests/test_frontend_time.cjs`. Bài này kiểm tra timestamp có/không offset, năm nhuận, ngày/giờ không tồn tại, kiểu dữ liệu sai và ngày đơn khi được cho phép. Nó không cần Python hoặc trình duyệt. Dùng [bài giờ dashboard](dashboard-khi-tai-loi.md#kiểm-tra-giờ-bằng-nodejs-và-edge) và [bài giờ báo cáo/CSV](lich-su-bao-cao.md#kiểm-tra-giờ-bằng-edge) để kiểm tra nơi hiển thị bằng Edge với API mock.

Khi sửa cấu trúc lưới AQI, chạy thêm `node tests/test_air_grid.cjs`: kiểm tra hai trục, bước lưới, kích thước ma trận, số điểm, ô thiếu và số 0. Bài màu/nội suy ở trên không thay thế phần kiểm tra cấu trúc này. Dùng [bài lớp màu với API mock](ban-do-khong-khi.md#kiểm-tra-bằng-dữ-liệu-giả-lập) để xác nhận lưới lỗi giữ lớp cũ, còn lưới rỗng hợp lệ xóa lớp cũ; không cần chạy bài bản đồ có nguồn thật.

## Kiểm tra thanh vào nhanh bằng Edge

Sau khi cài `requirements-dev.txt` và có Microsoft Edge:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_shortcuts.py
```

Script tự mở server tĩnh trên cổng trống (`127.0.0.1:0` để hệ điều hành chọn cổng), giả lập `/api/**` và chặn yêu cầu HTTPS ra ngoài. Không dùng `TEST_BASE_URL`, không cần chiếm cổng ứng dụng đang chạy. Script đóng server/trình duyệt khi xong và ghi `.runtime/test-results/shortcuts-check.json`.

Bài này kiểm tra ở 1280, 390 và 320 px: đổi mục, giữ địa điểm, focus và Escape của chat, bàn phím, Quay lại/Tiến, tải lại, chế độ in và tràn ngang. Phản hồi API là dữ liệu giả; mở khung chat không kiểm tra chất lượng trả lời từ model.

Các script trình duyệt khác có cách chạy khác. `check_map.py` và `check_air_map.py` dùng server tại `TEST_BASE_URL` (mặc định cổng 5000), có nền bản đồ và API AQI thật; không xếp chúng vào nhóm offline trên. Danh mục/bản đồ vẫn có thể ghi SQL dù bài test đã chặn cập nhật số đo. Xem [bảng server, mạng và lưu trữ](kiem-thu-trinh-duyet.md#server-mạng-và-lưu-trữ) để chọn đúng script; các bài góp ý/tích lũy dùng SQLite thật trong thư mục tạm, khác SQL Server mock.

## Kết luận được gì sau khi test qua

| Đã kiểm tra bằng mock | Cần kiểm tra riêng trên môi trường triển khai |
|---|---|
| API chọn đúng nhánh xử lý và trả đúng HTTP/JSON | Kết nối SQL thật, quyền truy cập và schema đang có |
| Lọc địa điểm, xử lý thiếu dữ liệu và giữ giờ nguồn trong fixture | Nguồn bên ngoài còn hoạt động, độ mới và phạm vi dữ liệu thực tế |
| Luồng chat gửi đủ nội dung, dừng và báo bận đúng | Nạp model/binary thật, chất lượng câu trả lời và tốc độ suy luận |
| Điều hướng và focus hoạt động trên Edge với API giả | Trải nghiệm với dữ liệu thật và các trình duyệt/công cụ hỗ trợ khác |

`GET /api/health` chỉ dùng `SELECT 1` và đóng kết nối. HTTP 200 không xác nhận quyền migration, dữ liệu nghiệp vụ, model hoặc nguồn bên ngoài. Các GET khác như `/api/capnhat` có thể thu thập và lưu số đo; danh mục/bản đồ/báo cáo có thể chuẩn bị schema khi được dùng. Vì vậy không gọi thử các API nghiệp vụ lên database đang sử dụng để thay cho bài mock.

Khi ghi kết quả vào PR, nêu HEAD đã kiểm tra, nhóm/lệnh đã chạy, số qua/lỗi/skip và phần dùng mock. Kết quả trong [báo cáo lịch sử](archive/TEST_REPORT.md) thuộc lần chạy được ghi ở đó; không dùng làm kết quả của HEAD hiện tại. Chạy toàn bộ `unittest discover -s tests` chỉ khi đã xem yêu cầu của các nhóm còn lại, trong đó có các bài liên quan model và huấn luyện.
