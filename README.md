# Giám sát môi trường đô thị

Ứng dụng web theo dõi chất lượng không khí, thời tiết và tiếng ồn theo địa điểm tại Việt Nam. Backend Flask lưu dữ liệu vào SQL Server; giao diện hiển thị chỉ số, bản đồ, cảnh báo và báo cáo. Xanh Non hỗ trợ hỏi đáp về môi trường bằng mô hình chạy trên máy.

## Chức năng

- Chọn và tìm địa điểm, xem AQI, bụi mịn, thời tiết và dữ liệu tiếng ồn.
- Xem bản đồ chất lượng không khí và lịch sử theo địa điểm.
- Tạo, lưu và xuất báo cáo theo kỳ 24 giờ, 7 ngày hoặc 30 ngày.
- Trò chuyện với Xanh Non, giữ ngữ cảnh và thời gian của từng nguồn dữ liệu.
- Kiểm tra kết nối Flask và SQL Server qua `GET /api/health`.

## Cài đặt và chạy

Nếu đã có checkout và chỉ cần sửa mã, tài liệu hoặc chạy mock, vào thẳng [phần kiểm tra offline](docs/kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục). Có thể dùng checkout thiếu model và runtime, bỏ qua bước lấy trọng số, tạo database và khởi động Flask. Node.js và Microsoft Edge chỉ cần cho các bài kiểm tra JavaScript/trình duyệt tương ứng.

Cách cài ứng dụng đầy đủ bên dưới dùng **Python 3.13**, **SQL Server**, **ODBC Driver 17 for SQL Server** và **Git LFS** để lấy trọng số. Cần Internet để lấy dữ liệu môi trường.

### 1. Lấy mã nguồn và mô hình

```powershell
git lfs install
git clone --branch main https://github.com/CTY-TNHH-1mktoi/quanli-moitruong-dothi.git
cd quanli-moitruong-dothi
git lfs pull
```

### 2. Cài thư viện

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu máy không có lệnh `py`, gọi trực tiếp `python.exe` của Python 3.13 với `-m venv .venv`. Nếu đã có `.venv`, kiểm tra phiên bản của Python trong đó trước khi cài gói.

`pyodbc` là thư viện Python; ODBC Driver cần cài riêng trên Windows. Có thể kiểm tra môi trường mà chưa mở kết nối SQL hoặc nạp model:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -c "import pyodbc; print(pyodbc.drivers())"
```

Danh sách driver cần có tên khớp `DB_DRIVER`. Nếu chỉ sửa mã hoặc tài liệu trong sparse checkout, xem [cách kiểm tra khi thiếu model/runtime](docs/huong-dan-chi-tiet.md#kiểm-tra-trước-khi-chạy).

Nếu thiếu file hoặc gặp lỗi cài đặt, dùng [hướng dẫn chẩn đoán môi trường](docs/chan-doan-moi-truong.md) để phân biệt thiếu thư viện, driver, đối tượng LFS và cấu hình lúc import.

### 3. Chuẩn bị database

Mở [Demodatabase.sql](Demodatabase.sql) bằng SQL Server Management Studio để tạo database `GiamsatMT` và các bảng ban đầu. Chỉ chạy bước này khi cài mới. Xem [các bảng bổ sung và quyền SQL](docs/huong-dan-chi-tiet.md#chuẩn-bị-schema-bổ-sung-trong-ssms) cho danh mục, báo cáo và bản đồ.

### 4. Khởi động

Đổi `DB_SERVER` theo instance SQL Server trên máy. Ví dụ dùng Windows Authentication với SQL Express:

```powershell
Remove-Item Env:DB_USER, Env:DB_PASSWORD -ErrorAction SilentlyContinue
$env:DB_SERVER = '.\SQLEXPRESS'
$env:DB_NAME = 'GiamsatMT'
.\.venv\Scripts\python.exe app.py
```

Lệnh đầu xóa cấu hình đăng nhập SQL của cửa sổ PowerShell hiện tại để dùng tài khoản Windows chạy Python. Nếu dùng tài khoản SQL Server hoặc cần kiểm tra biến còn sót, xem [cách chọn xác thực SQL](docs/chan-doan-moi-truong.md#kiểm-tra-cách-xác-thực-sql).

Mở **http://127.0.0.1:5000**. Cấu hình SQL/model được đọc khi import module; đặt biến môi trường trước khi chạy, không dựa vào file `.env` vì repo không nạp file này trước bước đọc cấu hình. Mặc định ứng dụng nạp chatbot ở nền. Đặt `CHATBOT_PRELOAD=0` để hoãn đến câu hỏi cần model đầu tiên; đây không phải chế độ tắt chatbot.

Trên Windows, `run_project.cmd` dùng `.venv\Scripts\python.exe` trong repo và chọn llama.cpp với `models/xanhnon-style-v2-f16.gguf`. Nếu Python nằm ngoài repo hoặc cần giữ cấu hình backend/model tự chọn, gọi `app.py` bằng interpreter đã chuẩn bị. Xem [khác biệt giữa hai cách chạy](docs/huong-dan-chi-tiet.md#cách-chạy).

Nếu mở lại trang cũ hoặc biến vừa đặt chưa có tác dụng, [kiểm tra ứng dụng đang giữ cổng 5000](docs/huong-dan-chi-tiet.md#khi-cổng-5000-đã-có-ứng-dụng).

```powershell
curl.exe -i http://127.0.0.1:5000/api/health
```

HTTP 200 cho biết Flask và truy vấn kiểm tra SQL hoạt động; HTTP 503 cho biết SQL chưa sẵn sàng. Endpoint này không kiểm tra mô hình chatbot hoặc nguồn dữ liệu bên ngoài.

Xem [cách đọc health, HEAD và timeout](docs/huong-dan-chi-tiet.md#kiểm-tra-flask-và-sql) để phân biệt lỗi HTTP với lỗi kết nối từ client. Mã thoát 0 của curl chưa đủ xác nhận HTTP 200; HEAD vẫn chạy kiểm tra SQL.

Các biến môi trường cho SQL, nguồn dữ liệu và chatbot nằm trong [bảng cấu hình](docs/huong-dan-chi-tiet.md#cấu-hình).

## Cấu trúc chính

| Thành phần | Vị trí |
|---|---|
| Ứng dụng Flask và API | `app.py`, `air_quality_map.py`, `environment_reports.py` |
| Danh mục địa điểm và schema SQL | `location_catalog.py`, `locations.json`, các file `*.sql` ở thư mục gốc |
| Giao diện web | `static/` |
| Xanh Non và dữ liệu tham chiếu | `chatbot.py`, các module `chat_*.py`, `data/xanhnon/` |
| Mô hình và runtime đi kèm | `models/`, `.runtime/llama-bin/`, `.runtime/llama-converter/` |
| Kiểm thử | `tests/` |
| Hướng dẫn và tài liệu hệ thống | `docs/` |

## Kiểm tra nhanh

Chạy từ thư mục gốc repo:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_health.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_locations.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_environment_reports.py -v
node tests/test_air_overlay.cjs
```

Các bài Python trên dùng SQL giả lập. Xem [chọn nhóm kiểm tra offline](docs/kiem-thu-offline.md) để kiểm tra bản đồ, giờ nguồn và JSON/SSE của chat khi không có SQL/model. Cách chạy kiểm thử tích hợp có trong [hướng dẫn chi tiết](docs/huong-dan-chi-tiet.md#kiểm-thử).

Nếu Python nằm ngoài checkout hoặc chỉ kiểm tra JavaScript/giao diện, xem [yêu cầu từng nhóm và thư mục chạy](docs/kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục). Giữ bộ lọc `-p` khi chạy unittest; cả thư mục `tests/` còn có các bài đọc trọng số và huấn luyện.

Khi sửa truy vấn hoặc lưu dữ liệu, dùng [kiểm tra kết nối và giao dịch SQL](docs/kiem-thu-ket-noi-sql.md) để kiểm tra đóng kết nối khi lỗi và cache sau commit. Health qua không xác nhận quyền schema hoặc khả năng lưu dữ liệu nghiệp vụ.

Với lỗi nguồn, snapshot SQL hỏng hoặc cache có giờ tương lai, xem [cách kiểm tra dữ liệu nguồn và cache](docs/kiem-thu-du-lieu-nguon.md). Hướng dẫn chỉ rõ phần được giả lập và phân biệt dữ liệu thiếu với lỗi trả 502/503.

## Tài liệu

- [Mục lục tài liệu](docs/README.md): hướng dẫn sử dụng, dữ liệu, mô hình và báo cáo hệ thống.
- [Hướng dẫn chi tiết](docs/huong-dan-chi-tiet.md): cấu hình, API, cách vận hành và giới hạn dữ liệu.
- [Menu điều hướng](docs/dieu-huong-menu.md): bàn phím trên di động, Quay lại/Tiến và kiểm tra focus bằng API giả lập.
- [Tìm địa điểm và thử lại danh mục](docs/tim-dia-diem.md): chọn bằng bàn phím, giữ địa điểm khi tải lại và xử lý danh mục quá hạn.
- [Dashboard khi tải lỗi](docs/dashboard-khi-tai-loi.md): thử lại, phân biệt JSON sai với thiếu tư vấn và kiểm tra bằng API giả lập.
- [Chu kỳ cập nhật dashboard](docs/dashboard-khi-tai-loi.md#chu-kỳ-cập-nhật-và-dữ-liệu-cache): lịch 10 phút 5 giây, cache 10 phút và ý nghĩa của nút cập nhật.
- [Lớp màu bản đồ AQI](docs/ban-do-khong-khi.md): phân biệt lưới lỗi, lớp cũ và vùng thiếu dữ liệu; kiểm tra canvas bằng API giả lập.
- [Trạng thái Random Forest](docs/phan-loai-random-forest.md): năm đầu vào, lỗi model/thiếu dữ liệu và cách kiểm tra không nạp trọng số.
- [Tiếng ồn NoiseCapture](docs/tieng-on-noisecapture.md): phạm vi ô, giờ đo lịch sử, tổng hợp năng lượng và cách dùng cache khi tải lỗi.
- [Xu hướng PM2.5](docs/xu-huong-pm25.md): khoảng cách giữa bản ghi, nhãn tăng/giảm và kiểm tra giờ lịch sử bằng API giả lập.
- [Cảnh báo và lịch sử](docs/canh-bao.md): ý nghĩa số trên chuông, ngưỡng đang dùng và cách kiểm tra với dữ liệu giả định.
- [Lịch sử báo cáo](docs/lich-su-bao-cao.md): tải thêm bằng bàn phím, giờ Việt Nam/CSV và kiểm tra sau lỗi lưu.
- [Xuất CSV và in báo cáo](docs/xuat-bao-cao.md): nội dung 17 cột, định dạng file và cách xác định bản đang xuất.
- [Hướng dẫn đóng góp](CONTRIBUTING.md): nhánh thành viên, commit và pull request.
- [Tài liệu lịch sử](docs/archive/README.md): các lần phục hồi, kiểm thử và kế hoạch cũ.

## Nguồn dữ liệu và giới hạn

Không khí và thời tiết lấy từ Open-Meteo, còn tiếng ồn lấy từ NoiseCapture. AQI hiển thị là **US AQI**. Dữ liệu mô hình và dữ liệu tiếng ồn lịch sử không thay thế số đo trực tiếp tại vị trí người dùng. Dữ liệu thiếu được giữ là thiếu.

**Cập nhật gần nhất** là giờ của snapshot. Giờ nguồn Open-Meteo có trong phản hồi API. Dashboard hiển thị riêng giờ đo NoiseCapture gần nhất khi có. Xem [chu kỳ tải và cách đọc giờ cập nhật](docs/dashboard-khi-tai-loi.md#chu-kỳ-cập-nhật-và-dữ-liệu-cache).

Thư viện, runtime và mô hình đi kèm giữ giấy phép của nguồn trong thư mục tương ứng. Chi tiết nguồn, độ phân giải và giới hạn của từng phần nằm trong [hướng dẫn chi tiết](docs/huong-dan-chi-tiet.md).
