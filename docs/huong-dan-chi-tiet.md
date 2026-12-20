# Hướng dẫn chi tiết

[Về trang giới thiệu](../README.md) · [Mục lục tài liệu](README.md)

Các lệnh và đường dẫn trong tài liệu này tính từ thư mục gốc repo.

Ứng dụng web hiển thị thời tiết và chất lượng môi trường theo địa điểm được chọn tại Hà Nội và các thành phố khác ở Việt Nam.
Backend Flask gọi Open-Meteo và NoiseCapture, lưu vào SQL Server; frontend (HTML/JS) đọc dữ liệu từ backend và hiển thị. Hai mô hình Random Forest phân loại tham khảo chất lượng không khí và tiếng ồn từ dữ liệu mới nhất.

## Dữ liệu và kiến thức Xanh Non

Đã bổ sung bộ hội thoại tiếng Việt có lọc và mẫu hỏi đáp môi trường tại `data/xanhnon/`. Chatbot tra cứu 26 mục có nguồn qua `chat_knowledge.py`, gồm 6 mục hướng dẫn biện pháp thực hành. Số đo hiện tại vẫn đọc từ bảng giám sát. Hai bộ hội thoại gốc dùng cho fine-tune, không làm nguồn khẳng định về AQI. Chuẩn bị dữ liệu không tự thay trọng số mô hình. Xem [hướng dẫn dữ liệu và LoRA](../data/xanhnon/README.md).

[Manifest mô hình](../models/xanhnon-active.json) ghi bản **XanhNon-Style-v2**, kích hoạt ngày 19/10/2026: 60 bước học hỗn hợp và 21 bước tập trung cách diễn đạt. Kết quả 11/11 tình huống hồi quy qua luồng ứng dụng và 8/11 ở phần sinh tự do thuộc lần đánh giá trước; các câu so sánh bụi, tiếp nối về phổi và phân loại AQI giả định sử dụng kiến thức/quy tắc đã kiểm chứng. Các kết quả này không xác nhận model đang được nạp trên máy hiện tại; cần kiểm tra file và cấu hình runtime bên dưới.

`chat_scope.py` nhận diện chủ đề trước khi sinh câu trả lời. Câu hỏi ngoài chuyên môn đi qua luồng hội thoại của mô hình, không bị ép trả câu giới thiệu cố định. Luồng này giữ ngữ cảnh liên quan và không đưa số liệu bảng giám sát vào câu hỏi ngoài môi trường. Các câu hỏi môi trường tiếp tục ưu tiên dữ liệu và kiến thức có nguồn; câu nối tiếp ngắn được xét theo các lượt hỏi trước. Bộ lọc đầu ra loại câu giới thiệu cũ nếu mô hình sinh lại.

Bộ nhận ý định hỗ trợ câu hỏi giới thiệu trợ lý, chức năng, cách dùng ứng dụng và gợi ý hoạt động qua nhiều cách diễn đạt thông thường, gồm một số từ viết tắt. Câu như “hôm nay nên làm gì?” hoặc “đi dạo ổn không?” dùng US AQI của địa điểm đang chọn; gợi ý được giới hạn theo chất lượng không khí. Thiếu AQI sẽ được báo rõ. Câu hỏi về thời điểm khác, địa điểm khác, bệnh lý hay cách tập luyện không nhận kết luận đơn giản từ AQI hiện tại.

Câu trả lời chỉ sử dụng các chỉ số liên quan đến câu hỏi. Câu hỏi thời tiết hiện tại thông thường được trả lời trực tiếp bằng nhiệt độ, độ ẩm; hỏi riêng một chỉ số chỉ nhận chỉ số đó. Thông báo thiếu dữ liệu chỉ áp dụng khi dữ liệu đó cần để trả lời. Các câu nhận xét về thông tin không được nêu trong câu hỏi được lọc khỏi phản hồi, kể cả khi hiển thị trực tiếp.

## Giao diện

- Dashboard sử dụng CSS **Volt Free**, được lưu tại `static/vendor/volt/` cùng giấy phép và thông tin nguồn.
- Menu dọc theo phong cách **Tabler**, mặc định thu gọn; nút **☰** bên trái mở menu trên cả máy tính và điện thoại và ẩn khi menu đang mở. Đóng bằng nút X hoặc Esc để hiện lại nút ☰; trên điện thoại có thêm vùng nền để bấm đóng menu.
- Thanh vào nhanh **Không khí / Bản đồ / Báo cáo / Xanh Non** trên nội dung. Đổi mục vẫn giữ địa điểm; dùng Tab và Enter để chọn. Mở chat thì focus ô nhập, Esc đóng và trả focus về nút vừa bấm. Trên màn hình nhỏ các nút chia hai cột, cao tối thiểu 44 px; thanh này được ẩn khi in báo cáo.
- **Tổng quan** chỉ hiển thị khu vực đang giám sát, các chỉ số và bản đồ. Menu mở từng màn hình chức năng riêng; đường dẫn như `#trends`, `#insights`, `#reports` hỗ trợ tải lại và nút Quay lại/Tiến của trình duyệt. Địa điểm đang chọn được dùng chung giữa các màn hình.
- Thanh tìm kiếm trên đầu trang hỗ trợ tên địa điểm có hoặc không dấu và các mục chức năng; có thể chọn bằng chuột hoặc phím mũi tên/Enter.
- Nút **Lấy vị trí hiện tại** cạnh danh sách xin quyền vị trí của trình duyệt, tìm địa điểm có tọa độ tham chiếu gần nhất trong danh sách và tự chọn để cập nhật dashboard. Hiển thị khoảng cách ước tính theo đường thẳng; tọa độ thiết bị chỉ được đối chiếu trong trình duyệt, không gửi lên máy chủ hay lưu lại. Cần HTTPS hoặc localhost; nếu từ chối quyền hoặc định vị lỗi vẫn có thể chọn thủ công.
- Chuông trên đầu trang mở **lịch sử cảnh báo của địa điểm đang chọn**. Số trên chuông là số cảnh báo gần nhất đã tải; các trạng thái đang tải, chưa có cảnh báo và lỗi được hiển thị trong bảng thông báo.
- **Xanh Non** xuất hiện dưới dạng bong bóng chat góc phải. Thu gọn vẫn giữ hội thoại và tiếp tục nhận câu trả lời; dấu báo hiện khi có phản hồi mới.
- Các điều chỉnh giao diện nằm trong `static/dashboard.css` và `static/dashboard.js`. Khi in báo cáo, menu và bong bóng chat được ẩn.

## Cấu trúc

```
demoth1/
├── app.py                  Backend Flask (API + phục vụ giao diện)
├── environment_predictor.py  Nạp mô hình và dự đoán
├── environment_reports.py    Phân tích, lưu và mở báo cáo
├── report_schema.sql         Tạo bảng lưu báo cáo (có thể chạy lại)
├── location_catalog.py       Danh mục và lưu thông tin địa điểm
├── locations.json            86 địa điểm tham chiếu từ tài nguyên hiện có
├── location_schema.sql       Bảng địa điểm, liên kết và snapshot dữ liệu
├── air_quality_map.py         Lấy mẫu AQI theo vùng và lưu/cache SQL
├── air_map_schema.sql         Bảng dữ liệu mẫu bản đồ AQI
├── noise_data.py             Bộ dữ liệu tiếng ồn chung, lọc theo địa điểm
├── environment_rf.joblib    Hai mô hình Random Forest đã huấn luyện
├── train_environment_rf.py  Mã tái huấn luyện (tùy chọn)
├── chatbot.py               Chạy chatbot Xanh Non trên máy
├── native_chatbot.py        Quản lý tiến trình llama.cpp cho CPU
├── models/
│   ├── xanhnon-qwen2.5-0.5b-vietnamese/  Trọng số và tokenizer từ ZIP
│   └── xanhnon-f16.gguf      Bản chuyển đổi từ trọng số gốc
├── .runtime/llama-bin/      llama.cpp b11471, Windows CPU
├── requirements.txt        Thư viện Python
├── requirements-dev.txt    Thư viện kiểm thử trình duyệt (tùy chọn)
├── tests/                  Kiểm thử Python, JavaScript và trình duyệt
├── README.md
└── static/
    ├── index.html     Giao diện
    ├── locations.js   Chọn, tìm và nhớ địa điểm
    ├── map.js         Bản đồ theo địa điểm đang chọn
    ├── air-overlay.js Lớp màu AQI theo tọa độ và nội suy
    ├── vendor/leaflet/  Thư viện bản đồ và giấy phép
    ├── script.js      Gọi API, đổ dữ liệu, vẽ biểu đồ
    ├── chat.js        Gửi câu hỏi và hiển thị hội thoại
    ├── reports.js     Tạo, mở, xuất báo cáo
    ├── style.css      Các thành phần hiển thị dữ liệu
    ├── dashboard.css  Giao diện Volt, menu dọc và khung chat nổi
    └── dashboard.js   Điều hướng menu và thao tác giao diện
```

## Yêu cầu

- Python tương thích với `scikit-learn==1.8.0` (đã kiểm tra với Python 3.13)
- SQL Server đang chạy trên máy, đã tạo database `GiamsatMT` (chạy `Demodatabase.sql` trong SSMS)
- ODBC Driver 17 for SQL Server
- Kết nối Internet (gọi Open-Meteo và tải dữ liệu tiếng ồn)

## Kiểm tra trước khi chạy

Kiểm tra Python, thư viện và driver mà không kết nối database hoặc khởi động chatbot:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -c "import pyodbc; print(pyodbc.drivers())"
```

`pip check` cần báo `No broken requirements found.`; nó không kiểm tra SQL Server, file model hay khả năng chạy binary. Cài gói `pyodbc` không tự cài ODBC Driver. Tên trong `pyodbc.drivers()` phải khớp `DB_DRIVER`; nếu dùng driver khác, đặt biến này trước khi chạy ứng dụng.

Với bản clone đầy đủ, kiểm tra `environment_rf.joblib`, thư mục `models/` và `.runtime/llama-bin/`. `git lfs pull` chỉ tải đối tượng LFS, không khôi phục các thư mục bị sparse checkout loại ra. Bản checkout chỉ có mã nguồn có thể chạy các bài mock trong [phần kiểm thử](#kiểm-thử); thiếu trọng số/binary không chứng minh chức năng suy luận bị lỗi.

Khi chọn chatbot, biến `CHATBOT_MODEL_DIR` và `CHATBOT_GGUF_PATH` được ưu tiên. Nếu không đặt, `chatbot.py` dùng kết quả đọc `models/xanhnon-active.json`; manifest vắng hoặc không hợp lệ thì dùng đường dẫn mô hình gốc. `model_release.py` kiểm tra GGUF, trọng số nền và adapter; trường hợp thiếu adapter chỉ chấp nhận GGUF khớp hash đã ghi. Xem tên trong manifest chưa đủ để kết luận model nào đang chạy.

## Cách chạy

Tạo `.venv` bằng Python 3.13 và cài thư viện theo [README](../README.md#2-cài-thư-viện). Nếu đã có môi trường, kiểm tra phiên bản và thư viện của interpreter sẽ dùng trước khi chạy.

```powershell
.\.venv\Scripts\python.exe app.py
```

`requirements.txt` ghim `scikit-learn==1.8.0` để khớp với file mô hình. Với môi trường Python nằm ngoài repo, đổi đường dẫn `python.exe` trong lệnh và chạy từ gốc repo.

Đặt cấu hình bằng `$env:TEN_BIEN = 'gia_tri'` trong cùng cửa sổ PowerShell trước khi chạy. Các module đọc cấu hình SQL/model khi import; repo không có bước nạp `.env` trước đó. `DB_USER` có giá trị thì dùng SQL Authentication, còn để trống thì dùng Windows Authentication. Khi dùng Windows Authentication, tài khoản Windows chạy Python cần quyền vào database.

Hai cách chạy có cấu hình khác nhau:

| Lệnh | Cách chọn chatbot |
|---|---|
| `.\.venv\Scripts\python.exe app.py` | Giữ biến môi trường đã đặt; nếu không có thì đọc manifest rồi dùng đường dẫn dự phòng |
| `.\run_project.cmd` | Dùng `.venv\Scripts\python.exe` trong repo, đặt `CHATBOT_BACKEND=llama_cpp`, `CHATBOT_GGUF_PATH` tới `models/xanhnon-style-v2-f16.gguf` và `CHATBOT_MAX_NEW_TOKENS=256` cho câu trả lời thường |

Hai lệnh đều dò ứng dụng đang chạy trước khi khởi động. Mã hiện dùng cố định `127.0.0.1:5000`, không đọc biến `PORT`.

Mặc định `CHATBOT_PRELOAD=1` nạp model ở nền. Đặt `0` chỉ hoãn nạp tới câu hỏi cần model đầu tiên. Khi chỉ kiểm tra mã bằng mock, dùng lệnh unittest, không cần chạy `app.py`.

Mở trình duyệt tại **http://localhost:5000**

Lần đầu tiên backend phải tải file dữ liệu tiếng ồn `Vietnam.zip` nên có thể chậm hơn bình thường.
Sau đó file được giữ ở `.runtime/noise-vietnam.zip`, dùng chung cho các địa điểm và làm mới sau 24 giờ; khi tải lại thất bại, ứng dụng tiếp tục dùng file đã có.
Xem [cách đọc tiếng ồn và cache NoiseCapture](tieng-on-noisecapture.md) để phân biệt tuổi file với giờ đo, ô ngoài phạm vi và dữ liệu rỗng hợp lệ. Việc làm mới được thử khi có yêu cầu, không có worker tự tải mỗi ngày.
Mô hình được nạp từ `environment_rf.joblib` trong thư mục dự án ở lần dự đoán đầu tiên; chỉ dùng file mô hình từ nguồn tin cậy.

### Khi cổng 5000 đã có ứng dụng

`run_project.cmd` thử gọi `/api/chat/status` trong tối đa 2 giây. Nếu curl thành công thì script mở trình duyệt và kết thúc, không đọc JSON. `app.py` cũng gọi endpoint đó với `timeout=2`; nó chỉ kết thúc sớm khi phản hồi HTTP thành công và JSON có `state` là `cold`, `loading`, `ready`, `training` hoặc `error`.

Khi hai lệnh nhận ra tiến trình cũ, các biến vừa đặt không được áp dụng. Phản hồi `state: error` vẫn có thể khiến lệnh dùng lại tiến trình đó. `/api/chat/status` chỉ đọc trạng thái chatbot, không gọi SQL hoặc nạp model.

Trên Windows, hai lệnh sau giúp xem địa chỉ đang lắng nghe, PID và phản hồi nếu có ở cổng đó:

```powershell
Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess
curl.exe -i --max-time 2 http://127.0.0.1:5000/api/chat/status
```

Nếu tiến trình đó là bản Xanh Non do bạn khởi động và cần áp dụng cấu hình mới, dừng nó trong cửa sổ đã chạy rồi mở lại với biến đã đặt. Nếu cổng thuộc ứng dụng khác, xác định tiến trình qua `OwningProcess` trước khi xử lý lỗi cổng. Dùng `/api/health` bên dưới để kiểm tra riêng Flask và SQL sau khi khởi động.

## Kiểm tra Flask và SQL

Trên môi trường ứng dụng đã được khởi động, kiểm tra backend bằng:

```powershell
curl.exe -i --connect-timeout 2 --max-time 15 http://127.0.0.1:5000/api/health
```

Lệnh hiện cả HTTP status và JSON. Không dùng riêng mã thoát của `curl.exe` để kết luận health qua: khi không có `--fail`, nhận được HTTP 503 vẫn có thể kết thúc với mã 0.

| Kết quả | Cách hiểu và kiểm tra tiếp |
|---|---|
| HTTP 200, `{"Flask":"ok","Database":"ok"}` | Flask xử lý được request, SQL trả đúng `SELECT 1` và kết nối đóng thành công |
| HTTP 503, `{"Flask":"ok","Database":"unavailable"}` | Route vẫn trả lời; kết nối, truy vấn, đóng kết nối gặp lỗi ODBC hoặc kết quả `SELECT 1` thiếu/khác 1. Kiểm tra instance, database, driver và cách xác thực |
| Không nhận được HTTP, kết nối bị từ chối hoặc `curl` hết thời gian | Client chưa xác nhận được kết quả health; không suy ra đó là phản hồi 503 của SQL |

Thông báo 503 cố định, không chứa server, mật khẩu hay chi tiết exception. `Flask: ok` trong phản hồi 503 không xác nhận các route nghiệp vụ hoạt động. Endpoint chỉ đọc `SELECT 1`, không tạo snapshot, chuẩn bị schema hoặc gọi Open-Meteo/NoiseCapture. Health qua chưa kiểm tra quyền tạo bảng, quyền ghi dữ liệu, độ mới của nguồn hoặc model RF/chatbot.

### HEAD, POST và thời hạn

`HEAD /api/health` chạy cùng kiểm tra SQL rồi bỏ body. Ví dụ `curl.exe -I --max-time 15 http://127.0.0.1:5000/api/health` chỉ lấy header/status; không thể đọc JSON từ HEAD và không coi HEAD là phép kiểm tra không truy vấn database. `POST /api/health` trả 405 trước khi mở kết nối SQL.

`DB_CONNECT_TIMEOUT` mặc định 5 giây, được dùng riêng cho đăng nhập SQL và query health. Đây không phải tổng thời hạn của cả HTTP request. Biến được đọc lúc import; chuỗi không phải số nguyên như `abc` hoặc `2.5` làm import lỗi, còn `0` hoặc số âm được nâng lên 1 giây. Đổi biến trong cửa sổ khác không cập nhật cấu hình của tiến trình đang chạy.

`--connect-timeout 2` giới hạn bước kết nối từ curl đến Flask; `--max-time 15` giới hạn toàn bộ lượt chờ của client. Các giá trị này không đổi timeout ODBC. Client ngừng chờ không chứng minh query phía server đã bị hủy; không cần gọi API cập nhật số đo để chẩn đoán health.

### Kiểm tra hợp đồng health bằng mock

Chạy từ gốc repo với Python đã cài `requirements.txt`, không cần khởi động Flask hoặc SQL Server:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_health.py -v
```

[Tám test health](../tests/test_health.py) kiểm tra 200/503, kết quả truy vấn bất thường, lỗi kết nối/query/đóng kết nối, timeout được truyền vào ODBC, HEAD không có body và POST bị chặn trước kết nối. Cần `Ran 8 tests`, `OK`, không lỗi/skip. Kết nối/cursor đều là giả lập; bài không chờ timeout SQL thật hoặc chạy curl, không xác nhận driver, quyền hay khả năng kết nối database triển khai. Nếu Python ở ngoài checkout, xem [cách chọn interpreter](kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục).

## Cấu hình

Đặt bằng biến môi trường, không cần sửa code:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `DB_SERVER` | `LAPTOP-2HSL339M` | Tên server SQL Server (xem trong SSMS, ví dụ `.\SQLEXPRESS`) |
| `DB_NAME` | `GiamsatMT` | Tên database |
| `DB_USER` / `DB_PASSWORD` | để trống | `DB_USER` trống dùng Windows Authentication. Khi có `DB_USER`, ứng dụng gửi cả tên và mật khẩu để đăng nhập SQL. [Cách kiểm tra chế độ trong PowerShell](chan-doan-moi-truong.md#kiểm-tra-cách-xác-thực-sql). |
| `DB_DRIVER` | `ODBC Driver 17 for SQL Server` | Tên ODBC driver |
| `DB_CONNECT_TIMEOUT` | `5` | Giới hạn đăng nhập SQL theo giây, tối thiểu 1; health API dùng cùng giá trị cho query timeout |
| `NOISE_RADIUS_KM` | `2` | Bán kính lấy dữ liệu tiếng ồn quanh tọa độ tiếng ồn của địa điểm đang chọn |
| `CHATBOT_MODEL_DIR` | `base_model` trong manifest hợp lệ; nếu thiếu thì `models/xanhnon-qwen2.5-0.5b-vietnamese` | Biến môi trường ghi đè thư mục mô hình nền |
| `CHATBOT_CPU_THREADS` | `4` | Số luồng CPU chạy chatbot (giới hạn 1–8) |
| `CHATBOT_MAX_NEW_TOKENS` | `256` | Giới hạn sinh mặc định cho câu hỏi ngắn (32–4096); đặt `-1` để sinh đến EOS |
| `CHATBOT_DETAIL_MAX_NEW_TOKENS` | `768` | Ngân sách cho câu hỏi yêu cầu chi tiết (32–4096), luôn ít nhất bằng ngân sách mặc định |
| `CHATBOT_BACKEND` | `auto` | Ưu tiên llama.cpp khi có binary và GGUF; dùng `transformers` để chọn cách chạy PyTorch |
| `CHATBOT_LLAMA_SERVER` | `.runtime/llama-bin/llama-server.exe` trên Windows | Đường dẫn binary llama.cpp |
| `CHATBOT_GGUF_PATH` | `gguf` trong manifest hợp lệ; nếu thiếu thì `models/xanhnon-f16.gguf` | Biến môi trường ghi đè file GGUF; `run_project.cmd` đặt đường dẫn Style-v2 |
| `CHATBOT_PRELOAD` | `1` | Nạp mô hình ở nền khi khởi động; đặt `0` để nạp khi hỏi lần đầu |

Ví dụ (PowerShell): `$env:DB_SERVER = ".\SQLEXPRESS"; python app.py`

## Cách các phần nối với nhau

| Trên giao diện | Endpoint |
|---|---|
| Kiểm tra Flask và SQL | `GET /api/health` |
| Danh sách địa điểm | `GET /api/diadiem` |
| Thẻ AQI, PM2.5, PM10, nhiệt độ, độ ẩm, tiếng ồn, tư vấn và dự đoán Random Forest | `GET /api/capnhat` |
| Biểu đồ xu hướng PM2.5 | `GET /api/dulieu/lichsu?limit=12` |
| Lịch sử cảnh báo | `GET /api/canhbao?limit=8` |
| Lớp màu AQI theo vùng bản đồ | `GET /api/bando/khongkhi?location=hanoi` |
| Trò chuyện với Xanh Non | `POST /api/chat` |
| Tạo và lưu báo cáo | `POST /api/baocao` |
| Lịch sử báo cáo | `GET /api/baocao?limit=10&offset=0` |
| Mở báo cáo đã lưu | `GET /api/baocao/<id>` |

Cách đọc [biểu đồ PM2.5](xu-huong-pm25.md) và [lịch sử cảnh báo](canh-bao.md) giải thích phạm vi bản ghi, nhãn tăng/giảm và số trên chuông. Các phần này dùng dữ liệu đã lưu; cần xem giờ của từng bản ghi trước khi coi đó là tình trạng hiện tại.

Ngoài ra backend còn có `GET /api/dulieu/moinhat` và `GET /api/phantich` (giao diện hiện chưa dùng).

[Tra cứu API hiện có](api-hien-co.md) ghi rõ kiểu phản hồi, giới hạn phân trang, kỳ báo cáo và những GET có thể chuẩn bị schema hoặc lưu dữ liệu.

Các API đọc dữ liệu/báo cáo nhận `?location=<MaDiaDiem>`, ví dụ `/api/capnhat?location=tphcm`. API chat và tạo báo cáo nhận trường `"location"` trong JSON. Bỏ trường này thì dùng Hà Nội để giữ tương thích; mã không thuộc danh sách trả HTTP 400.

- `/api/capnhat` ưu tiên snapshot hợp lệ của đúng địa điểm còn dưới 600 giây, từ bộ nhớ hoặc bản lưu SQL. Dùng lại snapshot giữ nguyên `Manguon` và `ThoiGian`. Khi không có snapshot dùng được, backend gọi nguồn và lưu kết quả vào `NguonDL`, `CanhBao` và `PhanTichAI`. Các yêu cầu đồng thời cho cùng địa điểm trong một tiến trình dùng chung khóa cập nhật.
  Snapshot hỏng, sai địa điểm hoặc hết hạn được bỏ qua để cập nhật lại. Phản hồi nguồn sai JSON/cấu trúc, chỉ số sai kiểu, không hữu hạn hoặc âm (trừ nhiệt độ) trả HTTP 502 trước khi dự đoán và lưu số đo. Giá trị thiếu vẫn là `null`; thiếu US AQI thì phân tích trả `Chưa có dữ liệu`, không suy AQI từ PM2.5. Số đo và giờ nguồn hợp lệ được giữ nguyên.
- Trường `DuDoanRF` trong phản hồi `/api/capnhat` chứa `ChatLuongKhongKhi` và `MucTiengOn` khi `TrangThai` là `ok`. Nếu thiếu một trong 5 chỉ số (`PM25`, `PM10`, `NhietDo`, `DoAm`, `TiengOn`), `TrangThai` là `thieu_du_lieu`; nếu không nạp/chạy được mô hình thì là `loi_mo_hinh`. Khi đó API vẫn trả dữ liệu và phân tích US AQI. Toàn bộ phản hồi, gồm dự đoán RF, AQI, các khí, thời gian nguồn và metadata tiếng ồn, được lưu vào `NguonDL.ChiTiet` dạng JSON Unicode.
- Dashboard đặt lịch gọi lại mỗi 10 phút 5 giây. `ThoiGian` là giờ snapshot hiển thị ở **Cập nhật gần nhất**. Trong JSON, `DuLieu.ThoiGianNguonThoiTiet` và `DuLieu.ThoiGianNguonKhongKhi` giữ giờ nguồn Open-Meteo nếu hợp lệ. `DuLieu.TiengOn_ChiTiet.DoGanNhat` là giờ đo NoiseCapture gần nhất khi có và có thể thuộc dữ liệu lịch sử. Xem [chu kỳ cập nhật và dữ liệu cache](dashboard-khi-tai-loi.md#chu-kỳ-cập-nhật-và-dữ-liệu-cache) để biết khi nào nút cập nhật trả lại cùng snapshot.

## Lưu ý

- Chỉ số AQI là **US AQI** (theo Open-Meteo).
- Tiếng ồn là tổng hợp theo năng lượng từ các ô NoiseCapture quanh địa điểm đang chọn, có trọng số theo số lần đo; không phải số đo trực tiếp theo thời gian thực. Giao diện hiển thị thời gian đo gần nhất của dữ liệu nguồn khi có.
- Thời tiết và không khí lấy theo tọa độ tham chiếu trong danh mục. Hà Nội mặc định giữ tọa độ cũ (21.0285, 105.8542) và vùng tiếng ồn Cầu Giấy.
- Mở thẳng file `index.html` vẫn gọi được backend (tại `127.0.0.1:5000`), nhưng nên truy cập qua `http://localhost:5000`.

## Chọn địa điểm và lưu database

Bộ chọn có **86 lựa chọn**: 9 thành phố tham chiếu (Hà Nội, TP.HCM, Đà Nẵng, Hải Phòng, Cần Thơ, Huế, Nha Trang, Đà Lạt, Vũng Tàu) và 77 khu vực trong [NoiseCapture Vietnam](https://data.noise-planet.org/dump/Vietnam.zip), gồm 16 khu vực thuộc nhóm Hà Nội của bộ dữ liệu. Tọa độ các thành phố bổ sung lấy từ [Open-Meteo Geocoding / GeoNames](https://open-meteo.com/en/docs/geocoding-api). Tọa độ các khu vực lấy từ tâm ô có nhiều lần đo nhất trong file nguồn, nhằm chọn một vị trí có dữ liệu thực tế; không đại diện cho toàn bộ địa giới.

Ô tìm kiếm hỗ trợ tiếng Việt có dấu hoặc không dấu. Địa điểm được nhớ trong `localStorage`; biểu đồ, cảnh báo và báo cáo chỉ đọc các bản ghi có cùng `MaDiaDiem`. Hội thoại trong trang được tách theo địa điểm; bộ chọn tạm khóa khi chatbot đang trả lời để giữ ngữ cảnh của câu đang chạy.

Tên khu vực NoiseCapture giữ nguyên theo bộ dữ liệu, có thể là tên hành chính cũ. Không khí ở Việt Nam sử dụng mô hình CAMS Global theo ô lưới khoảng 45 km; các nơi gần nhau có thể nhận cùng chỉ số, theo [tài liệu chất lượng không khí Open-Meteo](https://open-meteo.com/en/docs/air-quality-api). Một địa điểm không có ô tiếng ồn trong bán kính được trả `TiengOn: null`; không lấy tiếng ồn Hà Nội hay địa điểm khác để điền vào, và RF báo thiếu dữ liệu khi cần.

`location_schema.sql` chuẩn bị bảng `dbo.DiaDiem` và thêm `MaDiaDiem`, `ChiTiet` vào `NguonDL`. Bản ghi cũ có nguồn chính xác `Open-Meteo Hà Nội` được gắn `hanoi`. Các nguồn khác giữ nguyên. Báo cáo được lưu cùng mã địa điểm. Báo cáo tạo trước bộ chọn được giữ và gắn Hà Nội.

### Chuẩn bị schema bổ sung trong SSMS

Sau khi có các bảng gốc, nếu schema bổ sung còn thiếu bảng, cột hoặc chỉ mục và tài khoản chạy ứng dụng thiếu quyền tạo hoặc sửa chúng, người quản trị SQL cần chạy ba file dưới đây trước lần đầu dùng các API liên quan. Trong SSMS, chọn database khớp `DB_NAME` vì cả ba file đều chạy trên database đang chọn.

| Thứ tự | File | Thành phần |
|---|---|---|
| 1 | [`location_schema.sql`](../location_schema.sql) | Danh mục địa điểm và trường snapshot trong `NguonDL` |
| 2 | [`report_schema.sql`](../report_schema.sql) | Báo cáo đã lưu theo địa điểm |
| 3 | [`air_map_schema.sql`](../air_map_schema.sql) | Mẫu AQI của bản đồ |

Ứng dụng vẫn chạy các script ở lần đầu dùng từng nhóm API trong mỗi tiến trình. Tài khoản chạy ứng dụng cần quyền đọc và ghi để cập nhật danh mục, gắn địa điểm cho bản ghi cũ và lưu số liệu, mẫu AQI hoặc báo cáo. Kết quả 200 từ `/api/health` chỉ xác nhận truy vấn `SELECT 1`.

## Bản đồ theo địa điểm

Bản đồ phía dưới bộ chọn tự cập nhật khi đổi địa điểm và khi tải lại trang với địa điểm đã nhớ. Mặc định bật lớp màu chất lượng không khí theo vùng, thang US AQI 6 mức, có thời gian nguồn và độ phân giải. Có thể bật/tắt lớp màu, chỉnh độ đậm, xem toàn màn hình và bấm nền bản đồ để xem AQI ước tính tại vị trí đó.

Dấu xanh là tọa độ tham chiếu thời tiết/không khí. Khi tắt lớp màu, nếu tọa độ tiếng ồn khác tọa độ này thì bản đồ có thêm dấu cam và chú thích riêng; Hà Nội có thêm vị trí tham chiếu Cầu Giấy. Những dấu này không biểu thị toàn bộ địa giới hoặc phạm vi ô nhiễm.

Có thể kéo, phóng to/thu nhỏ, bấm dấu để xem tên/tọa độ, trở về địa điểm đã chọn hoặc mở OpenStreetMap ở tab mới. Tọa độ dùng danh mục `locations.json` và metadata đã lưu trong SQL Server; thao tác kéo/zoom không đổi địa điểm giám sát.

Thư viện [Leaflet 1.9.4](https://leafletjs.com/download.html) được lưu trong `static/vendor/leaflet/` cùng giấy phép BSD 2-Clause. Nền bản đồ tải từ OpenStreetMap bằng trình duyệt, có ghi nguồn và dùng cache trình duyệt theo [chính sách tile OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/). Nền bản đồ cần Internet; nếu tải lỗi, tên/tọa độ và dấu vị trí vẫn hiển thị, kèm nút thử tải lại. Không cần khóa API.

Lớp màu dùng dữ liệu **Open-Meteo / CAMS Global**, không phải AccuWeather. API nhiều tọa độ và lưới mô hình 0,4° (~45 km) được mô tả trong [tài liệu Open-Meteo](https://open-meteo.com/en/docs/air-quality-api). Backend lấy mẫu theo vùng đang xem, chọn ô gần nhất, tối đa 196 điểm mỗi lượt; khi xem vùng rộng thì tăng bước lấy mẫu và ghi rõ trên giao diện. Màu được nội suy song tuyến tính giữa các mẫu AQI; góc thiếu dữ liệu không được thay bằng 0 hay nội suy bù. Các màu chuyển liên tục theo thang AQI, không mô tả từng đường phố hoặc trạm đo trực tiếp.

`GET /api/bando/khongkhi?location=hanoi&south=20&west=103&north=22&east=109` trả lưới AQI, PM2.5, tọa độ và thời gian nguồn. Bỏ phạm vi thì dùng vùng quanh địa điểm đã chọn. Phạm vi hỗ trợ Việt Nam và vùng lân cận; vùng ngoài phạm vi trả lưới rỗng. Giao diện tải lại khi kéo/zoom, đổi nơi và mỗi 10 phút ở tab đang mở; phản hồi cũ bị bỏ qua nếu đã đổi vùng.

`air_map_schema.sql` tự tạo `dbo.MauBanDoKhongKhi` để lưu mã/tọa độ điểm mẫu, AQI, PM2.5, thời gian nguồn, thời gian lấy và JSON nguồn đầy đủ. Điểm mẫu được dùng lại trong cùng giờ Việt Nam, kể cả sau khởi động lại; giờ mới lấy mẫu mới. Các mẫu này lưu riêng với dữ liệu giám sát `NguonDL` và báo cáo. Nếu nguồn hoặc SQL lỗi, giao diện hiển thị lỗi và nút thử lại; không tô màu giả cho vùng thiếu.

## Giới hạn của mô hình Random Forest

Để đọc ba trạng thái trong `DuDoanRF`, phân biệt nhãn với US AQI và thử nhánh thiếu dữ liệu mà không nạp file, xem [hướng dẫn trạng thái Random Forest](phan-loai-random-forest.md). HTTP 200 của cập nhật hoặc health không xác nhận RF đã chạy được.

`train_environment_rf.py` tạo nhãn không khí từ ngưỡng PM2.5 (`≤12`, `≤35.4`, `≤150`, `>150` µg/m³) và nhãn tiếng ồn từ ngưỡng (`<55`, `<70`, `≥70` dBA). Đây là nhãn minh họa, không phải dữ liệu được chuyên gia gán nhãn. Mô hình học từ dữ liệu cảm biến iSCAPE ở châu Âu, còn ứng dụng dự đoán bằng dữ liệu Open-Meteo và NoiseCapture ở Việt Nam. Các nguồn và vị trí đo khác nhau nên kết quả chỉ mang tính tham khảo; không dùng như AQI chính thức hoặc tư vấn sức khỏe. File metadata đánh giá chưa được cung cấp cùng mô hình gốc.

Để tái huấn luyện, chạy `python train_environment_rf.py`. Script sẽ tải các CSV iSCAPE về `iscape_data/` và ghi đè `environment_rf.joblib`, đồng thời tạo `environment_rf_metadata.json` chứa thông tin tập dữ liệu và báo cáo thử nghiệm. Cần kết nối Internet và nên sao lưu mô hình trước khi chạy.

## Chatbot Xanh Non

Ưu tiên hiện tại là giao tiếp tự nhiên, ngữ cảnh nhiều lượt và biết hỏi lại khi tư vấn; cá nhân hóa để giai đoạn có đăng nhập. Xem [tiêu chí và cơ chế huấn luyện tự động](tieu-chi-xanhnon.md). Câu hỏi về ngày mai sử dụng dự báo không khí theo giờ Open-Meteo/CAMS; câu hỏi hiện tại có thể đọc lại SQL khi bộ nhớ tạm trống. Những lần đọc bổ sung cho chatbot không tạo bản ghi giám sát mới.

Mô hình nền nằm ở `models/xanhnon-qwen2.5-0.5b-vietnamese/`, gồm `model.safetensors`, cấu hình, tokenizer và giấy phép đi kèm. Các tệp phải nằm cùng thư mục. Trọng số nền và các GGUF gốc/Style-v2 dùng Git LFS theo `.gitattributes`. Sau khi clone đầy đủ, cài Git LFS và chạy `git lfs pull`; với sparse checkout, xem [kiểm tra trước khi chạy](#kiểm-tra-trước-khi-chạy).

Chatbot ưu tiên llama.cpp trên CPU và sử dụng mẫu hội thoại của tokenizer trong gói ZIP. Câu hỏi và trọng số được xử lý trên máy; không gọi dịch vụ chatbot bên ngoài và không tải thêm mô hình. Internet vẫn cần cho các API môi trường hiện có. Khi thiếu bản GGUF hoặc binary, chế độ `auto` dùng PyTorch/Transformers với trọng số safetensors gốc.

Mô hình được nạp trước ở nền khi chạy `app.py`; giao diện hiển thị trạng thái khởi động/sẵn sàng. File safetensors gốc được chuyển sang GGUF F16 bằng bộ chuyển đổi chính thức của llama.cpp; không thay bằng mô hình khác. Binary CPU Windows b11471 và giấy phép đi kèm nằm trong `.runtime/llama-bin/`. Flask tự mở một tiến trình llama.cpp ẩn, chỉ lắng nghe ở `127.0.0.1` trên cổng trống; tiến trình được đóng khi dừng ứng dụng. Log nằm tại `.runtime/xanhnon-server.log`.

Phản hồi được hiển thị từng đoạn ngay khi mô hình sinh chữ. Phép thử cũ ghi nhận llama.cpp khoảng 10 token/giây, so với khoảng 2 token/giây của PyTorch float32; hai câu ngắn có chữ đầu tiên sau khoảng 1,5–4,7 giây và hoàn tất sau 6–18 giây. Đây là số đo lịch sử, không phải tốc độ đã kiểm tra trên máy hiện tại; câu hỏi dài và lịch sử dài vẫn cần thêm thời gian. PyTorch vẫn dùng float32 trên CPU hoặc float16 trên CUDA khi chọn backend `transformers`; các cách INT8 từng làm mô hình trả lời lệch chủ đề đã được bỏ khỏi cấu hình.

Xanh Non mặc định trả lời thẳng, khoảng 2–3 câu ngắn: kết luận, lý do và tối đa một lưu ý. Các câu hỏi ngắn về việc ra ngoài hoặc AQI hiện tại được trả lời trực tiếp từ **US AQI hợp lệ của địa điểm đang chọn**, theo [thang AQI của AirNow/EPA](https://www.airnow.gov/aqi/aqi-basics/) và [hướng dẫn hoạt động](https://www.airnow.gov/sites/default/files/2023-03/air-quality-guide-for-particle-pollution_0.pdf). AQI thiếu, âm, không hữu hạn hoặc không phải số không được coi là 0; nhãn phân tích cũ không được dùng để suy đoán. Các câu hỏi định nghĩa ngắn “AQI/PM2.5/PM10 là gì?” dùng nội dung tham chiếu cố định; giải thích về bụi mịn có thêm [kiến thức EPA](https://www.epa.gov/pm-pollution/particulate-matter-pm-basics) trong ngữ cảnh. Những câu hỏi khác vẫn dùng mô hình tại máy, được nhắc bám số liệu và tránh thêm lời khuyên không liên quan. Câu hỏi giả định, thời gian khác, địa điểm khác được nêu rõ hoặc tình trạng sức khỏe riêng không dùng đường trả lời ngắn chỉ dựa vào AQI hiện có.

Mặc định `CHATBOT_MAX_NEW_TOKENS=256`. Khi người dùng yêu cầu “chi tiết”, “từng bước”, “so sánh” hoặc “liệt kê”, mô hình dùng ngân sách `CHATBOT_DETAIL_MAX_NEW_TOKENS=768`; yêu cầu trả lời ngắn được ưu tiên. **Viết tiếp** giữ chế độ của câu hỏi trước. Nếu phản hồi chạm giới hạn token, giao diện hiện nút **Viết tiếp**; câu trả lời trực tiếp theo AQI luôn hoàn chỉnh. Token không tương đương số từ, nên mô hình vẫn có thể viết quá số câu đề nghị.

`chat_output.py` lọc lời chào/kết kiểu diễn văn và các đoạn chép chỉ dẫn nội bộ trước khi trả JSON hoặc phát sự kiện `delta`. Luồng trực tiếp chờ từng câu hoặc dòng được kiểm tra rồi mới hiển thị; tổng các đoạn hiển thị bằng nội dung `done.reply`. Các lưu ý sức khỏe có nội dung thực tế vẫn được giữ. Phản hồi cũ gửi trong lịch sử cũng được làm sạch để tránh lặp lại chỉ dẫn bị chép; cờ `truncated` vẫn phản ánh việc mô hình chạm giới hạn sinh.

Có thể đặt `CHATBOT_MAX_NEW_TOKENS=-1` để mô hình tiếp tục đến tín hiệu kết thúc (EOS). llama.cpp bật `--context-shift`; PyTorch nối các khối sinh văn bản và giữ ngữ cảnh trong giới hạn của mô hình. Cách chạy này dựa trên [tài liệu server llama.cpp b11471](https://github.com/ggml-org/llama.cpp/blob/b11471/tools/server/README.md). Khởi động lại `app.py` sau khi đổi cấu hình hoặc mã chatbot.

Ngữ cảnh đầu vào tối đa 8192 token; ứng dụng bỏ các lượt cũ nhất khi cần. Với phản hồi rất dài, giao diện giữ toàn bộ nội dung hiển thị và gửi tối đa 32768 ký tự cuối trong lịch sử mỗi phản hồi. Giao diện và kết nối sinh văn bản với llama.cpp không tự cắt phản hồi theo thời gian. Nút **Dừng trả lời** chỉ dừng khi người dùng bấm, giữ phần đã nhận và cho phép viết tiếp. PyTorch không còn cắt phản hồi sau 60 giây.

Khi chuyển dự án sang máy Windows khác, chạy `git lfs pull` để lấy `models/xanhnon-f16.gguf`; binary trong `.runtime/llama-bin/` đã có trong Git để dùng chế độ CPU nhanh. Chỉ log, dữ liệu tải về và kết quả kiểm thử trong `.runtime/` được bỏ qua. Máy khác nền tảng cần binary llama.cpp phù hợp, đặt bằng `CHATBOT_LLAMA_SERVER`, hoặc dùng backend `transformers`.

Để tạo lại GGUF từ đúng trọng số gốc (bộ chuyển đổi b11471 đã có trong `.runtime/llama-converter/`):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-convert.txt
$env:USE_TF = '0'
.\.venv\Scripts\python.exe .runtime\llama-converter\convert_hf_to_gguf.py models\xanhnon-qwen2.5-0.5b-vietnamese --outfile models\xanhnon-f16.gguf --outtype f16 --model-name XanhNon
```

`POST /api/chat` nhận JSON:

```json
{
  "message": "PM2.5 là gì?",
  "location": "hanoi",
  "history": [
    {"role": "user", "content": "Chào bạn"},
    {"role": "assistant", "content": "Chào bạn!"}
  ]
}
```

Phản hồi JSON có `reply` và `truncated` (phản hồi chưa kết thúc tự nhiên). Thêm `"stream": true` để nhận `text/event-stream`: các sự kiện `status`, `delta` chứa đoạn chữ, `done` chứa toàn bộ phản hồi, hoặc `error`. `GET /api/chat/status` trả trạng thái runtime và có thể báo `training`. Nếu mất kết nối trong lúc trả lời, ứng dụng dừng phần sinh văn bản còn lại. Câu hỏi tối đa 8000 ký tự; lịch sử tối đa 8 lượt hỏi đáp (16 mục), với vai trò `user` và `assistant` xen kẽ, mỗi mục tối đa 32768 ký tự. Yêu cầu JSON tối đa 2 MiB. Hội thoại theo địa điểm lưu trong bộ nhớ trang; tải lại trang hoặc chọn **Cuộc trò chuyện mới** xóa phần lịch sử tương ứng trên giao diện. Không lưu hội thoại vào SQL Server; câu hỏi tích lũy và góp ý có kho SQLite riêng. Xem [hợp đồng JSON/SSE và lưu trữ](giao-tiep-chat.md) để xử lý lỗi giữa luồng và phân biệt các kho này.

Ngữ cảnh chatbot lấy từ kết quả `/api/capnhat` gần nhất của server cho địa điểm đang chọn, gồm thời gian và số đo. Phân loại AQI trong ngữ cảnh được tính từ giá trị US AQI hiện có; không suy ra AQI từ PM2.5 hoặc dùng nhãn phân tích đã lưu. Nếu chưa cập nhật dữ liệu, chatbot nhận thông tin rằng chưa có số đo. Mô hình có thể trả lời sai ở các câu hỏi mở; cần đối chiếu số liệu thực tế khi dùng câu trả lời. Khi một câu hỏi đang được xử lý, yêu cầu khác nhận HTTP 429; dữ liệu đầu vào sai nhận 400 và thiếu mô hình/thư viện nhận 503.

Snapshot giữ riêng thời gian từng nguồn với giờ cập nhật dashboard:

| Trường trong snapshot | Ý nghĩa |
|---|---|
| `ThoiGian` | Giờ cập nhật snapshot, không thay cho giờ của từng nguồn |
| `DuLieu.ThoiGianNguonKhongKhi` | Giờ nguồn của số liệu không khí |
| `DuLieu.ThoiGianNguonThoiTiet` | Giờ nguồn của nhiệt độ và độ ẩm |
| `DuLieu.TiengOn_ChiTiet.DoGanNhat` | Lần đo gần nhất trong nguồn NoiseCapture, có thể là dữ liệu lịch sử |

Thời gian chỉ đi kèm chỉ số có dữ liệu hợp lệ và liên quan câu hỏi. Giữ giờ và offset của nguồn; timestamp thiếu hoặc sai định dạng được bỏ qua, không lấy giờ refresh điền vào. Thêm metadata này không tự làm dữ liệu cũ thành số đo hiện tại.

Kiểm tra phản hồi JSON/SSE, xử lý bận và hủy khi mất kết nối bằng `test_chat_stream.py` theo [các nhóm offline](kiem-thu-offline.md#chọn-nhóm-theo-phần-sửa). Bài này dùng hàm sinh hoặc model/tokenizer giả, không đánh giá câu trả lời của trọng số thật.

Cách chạy dựa trên tài liệu Qwen về [llama.cpp và chuyển đổi GGUF](https://qwen.readthedocs.io/en/v2.5/run_locally/llama.cpp.html), [Transformers](https://qwen.readthedocs.io/en/v2.5/inference/chat.html), và [binary chính thức llama.cpp b11471](https://github.com/ggml-org/llama.cpp/releases/tag/b11471).

Các câu nối tiếp chỉ đổi thời gian như **“mai thế nào”**, **“tư vấn cho mình mai thế nào”**, **“còn ngày kia?”** giữ chủ đề, chỉ số và địa điểm của câu hỏi trước. Bộ xử lý dùng cùng câu hỏi đã khôi phục ngữ cảnh cho việc chọn dữ liệu và tạo phản hồi JSON/stream. Thời gian mới thay thời gian cũ; lời cảm ơn không làm mất chủ đề. Một câu hỏi mới có chủ đề rõ ràng được ưu tiên, và yêu cầu ngoài phạm vi chặn việc kế thừa ngữ cảnh môi trường cũ. Câu trả lời hoặc số liệu cũ của chatbot không được dùng làm số đo mới.

Nếu câu nối tiếp chưa có chủ đề hoặc lượt trước đề cập cả thời tiết và không khí, Xanh Non hỏi một câu làm rõ, ví dụ: **“Bạn muốn xem thời tiết hay chất lượng không khí ngày mai?”**. Lựa chọn ngắn như “thời tiết”, “không khí” hoặc “cả hai” giữ thời gian và địa điểm của yêu cầu đang chờ; câu hỏi mới có chủ đề rõ ràng được ưu tiên. Việc hỏi làm rõ không gọi mô hình hay truy vấn dữ liệu quan trắc.

Xanh Non có nút **Hữu ích / Góp ý** dưới câu trả lời. Chỉ nội dung được người dùng chủ động gửi mới lưu tại máy. Bản sửa đã kiểm tra được nối vào tác vụ huấn luyện tự động, có lọc trùng và giữ riêng dữ liệu đánh giá; mô hình thử vẫn cần đạt kiểm tra chất lượng trước khi áp dụng. Xem [cơ chế học từ góp ý và cách duyệt](hoc-tu-gop-y.md).

Theo yêu cầu tự học, khung chat tự ghi nhận câu hỏi mới phù hợp. Cách hỏi có đáp án rõ từ kho kiến thức đã kiểm tra được ghi nhớ và tự đưa vào dữ liệu train theo giờ; câu thiếu nguồn chờ bổ sung. Không lấy câu trả lời tự sinh hoặc số đo hiện tại làm sự thật để học lại. Xem [tự học từ câu hỏi mới](tu-hoc-tu-cau-hoi.md).

## Kiểm thử

Nếu chỉ kiểm tra mã trong môi trường riêng hoặc sparse checkout, dùng [các nhóm offline đã phân loại](kiem-thu-offline.md). Hướng dẫn đó tách SQL/API/model giả lập khỏi các bài cần dịch vụ thật, không yêu cầu khởi động ứng dụng.

Trong lúc train nền, chatbot vẫn dùng bản GGUF đang được áp dụng khi đủ RAM (tối thiểu 3 GiB để nạp, 2 GiB khi đã nạp), với tối đa 2 luồng CPU. Các câu có kiến thức và số liệu đã kiểm tra được trả lời trực tiếp. Đặt `CHATBOT_CHAT_DURING_TRAINING=0` để chỉ phục vụ các câu này khi train; mô hình Transformers không được nạp thêm cùng lượt train. Thay đổi này không tự thay trọng số đang dùng bằng adapter thử nghiệm.

Chạy nhóm JSON/SSE bằng mock và kiểm tra phép nội suy/thang màu JavaScript:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_chat_stream.py -v
node tests/test_air_overlay.cjs
```

Có thể chạy riêng phần health và thời gian nguồn:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_health.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_chat_source_times.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_chat_forecast_scope.py -v
```

Các bài này dùng kết nối SQL hoặc nguồn dự báo giả lập theo tình huống cần kiểm tra; test dự báo cố định giờ để không phụ thuộc ngày chạy. Chúng chưa kiểm tra SQL Server thật hoặc chất lượng câu trả lời từ model thật.

Không bỏ bộ lọc `-p` chỉ để chạy nhiều bài hơn: thư mục `tests/` còn có bài đọc model, sinh câu trả lời và chuẩn bị dữ liệu huấn luyện. Xem [yêu cầu từng nhóm và cách dùng interpreter ngoài checkout](kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục) trước khi mở rộng phạm vi.

Các kịch bản trình duyệt nằm trong `tests/browser/`, dữ liệu mẫu cố định nằm trong `tests/fixtures/`. Cần Microsoft Edge và thư viện tùy chọn:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Chọn script theo [bảng server, mạng và lưu trữ](kiem-thu-trinh-duyet.md). Bốn bài map, air_map, locations và geolocation dùng server tại `TEST_BASE_URL` (mặc định cổng 5000); bài định vị mock mọi API nên có thể dùng server tĩnh HTTP riêng. Ba bài shortcuts, góp ý và tích lũy tự mở server ở cổng trống, không cần ứng dụng đang chạy.

Kết quả ảnh được ghi vào `.runtime/test-results/`; import các kịch bản không tự mở trình duyệt. Hai kiểm thử bản đồ dùng nền và API AQI thật, chặn một số phản hồi chỉ số/báo cáo nhưng danh mục và cache bản đồ vẫn có thể ghi SQL. Kiểm thử địa điểm có phần đầu gọi API thật, có thể tạo số đo khi mở trang/đổi nơi và cần báo cáo TP.HCM đã lưu cho kiểm tra CSV; phần sau mới giả lập phản hồi đến muộn và hội thoại. Các bài này chỉ dành cho môi trường tích hợp riêng.

Riêng bài kiểm tra thanh vào nhanh tự mở server tĩnh và giả lập API, không cần Flask, SQL hay model đang chạy:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_shortcuts.py
```

Bài này dùng Microsoft Edge để kiểm tra ở 1280 px, 390 px và 320 px: đổi mục, giữ địa điểm, bàn phím, đóng/mở chat, Quay lại/Tiến, tải lại và chế độ in. Kết quả nằm ở `.runtime/test-results/shortcuts-check.json`; đây không phải kiểm tra dữ liệu live.

Kết quả kiểm thử lịch sử được lưu trong [báo cáo 07/10/2026](archive/TEST_REPORT.md); chúng không thay cho việc chạy lại kiểm thử trên phiên bản hiện tại.

## Báo cáo phục vụ quy hoạch và xử lý sự cố

Ở mục **Báo cáo**, chọn 24 giờ, 7 ngày hoặc 30 ngày rồi bấm **Tạo & lưu báo cáo**. Chức năng đọc `NguonDL` và `CanhBao` trong kỳ của địa điểm đang chọn, tính thống kê 5 chỉ số, tỷ lệ bản ghi có cảnh báo, diễn biến PM2.5 theo giờ/ngày và đề xuất dựa trên ngưỡng vận hành đang dùng. Các giá trị thiếu không được thay bằng 0; không lấy trung bình số học tiếng ồn dBA. Đây là phân tích theo các bản ghi đã lưu, không phải chuỗi đo liên tục hoặc đánh giá vi phạm quy chuẩn.

Bảng `dbo.BaoCaoMT` được tạo tự động khi sử dụng API báo cáo lần đầu bằng `report_schema.sql`; dữ liệu trong các bảng hiện có được giữ nguyên. Có thể chạy file SQL này trực tiếp trong database `GiamsatMT` nếu tài khoản ứng dụng không có quyền tạo bảng. Bảng chứa mã báo cáo, mã địa điểm, kỳ báo cáo, thời điểm tạo, số bản ghi, số cảnh báo và nội dung JSON Unicode (`NVARCHAR(MAX)`). Nội dung lưu cả dữ liệu nguồn trong kỳ, cảnh báo, thống kê, diễn biến, đề xuất và ghi chú để mở lại đúng phiên bản đã tạo.

`POST /api/baocao` nhận `{"days": 1}`, `{"days": 7}` hoặc `{"days": 30}` và trả báo cáo đã lưu với HTTP 201. `GET /api/baocao?limit=10&offset=0` trả danh sách mới nhất; `limit` tối đa 50, `offset` dùng để phân trang. `GET /api/baocao/<id>` đọc nguyên nội dung đã lưu, không tính lại từ số liệu mới. Tải lại trang tự mở báo cáo gần nhất; chỉ thao tác **Tạo & lưu báo cáo** mới tạo bản báo cáo mới.

**Tải dữ liệu CSV** xuất đúng các bản ghi trong báo cáo đang mở, kèm mã báo cáo, mã/tên địa điểm, tọa độ tham chiếu, thời gian kỳ và số cảnh báo gắn với mỗi bản ghi. File có UTF-8 BOM để mở tiếng Việt trong Excel. **In / Lưu PDF** mở hộp thoại in của trình duyệt; chọn lưu PDF để xuất bản báo cáo đầy đủ. Chế độ in chỉ hiển thị báo cáo đang mở. Lịch sử có nút **Mở** và **Xem thêm báo cáo**; chức năng tạo báo cáo không gọi hoặc gián đoạn quá trình sinh câu trả lời của chatbot.
