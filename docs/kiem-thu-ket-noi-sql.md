# Kiểm tra kết nối và giao dịch SQL bằng mock

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Health trả 200 chỉ xác nhận truy vấn `SELECT 1`. Khi sửa truy vấn, lưu số đo, báo cáo hoặc cache bản đồ, cần kiểm tra thêm đường thoát khi SQL lỗi: kết nối có được đóng và kết quả chưa lưu có bị đưa vào cache hay không.

## Yêu cầu và cách chạy

Chạy từ thư mục gốc repo, bằng Python đã cài `requirements.txt`. Hai nhóm dưới đây dùng Flask test client và kết nối SQL giả; không cần SQL Server, driver ODBC trên hệ điều hành, API môi trường, trọng số RF hay chatbot. Thư viện Python `pyodbc` vẫn phải import được. Nếu import lỗi, xem [chẩn đoán môi trường](chan-doan-moi-truong.md).

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B -m unittest discover -s tests -p test_health.py -v
& $python -B -m unittest discover -s tests -p test_database_connections.py -v
```

Mỗi lệnh cần mã thoát 0 và `OK`; ghi riêng test bị skip hoặc lỗi môi trường. Không chạy `app.py`, migration, worker thu thập hay script huấn luyện trước các bài này. Các số đo trong bài lưu dữ liệu là fixture, không phải dữ liệu mới lấy từ nguồn.

## Health kiểm tra đến đâu

[test_health.py](../tests/test_health.py) kiểm tra các hành vi sau:

| Tình huống giả lập | Kết quả mong đợi |
|---|---|
| `SELECT 1` trả đúng 1 | HTTP 200, `{"Flask":"ok","Database":"ok"}`; đóng kết nối |
| Không có hàng, hàng rỗng hoặc giá trị khác 1 | HTTP 503, `Database: unavailable`; đóng kết nối |
| Lỗi kết nối, truy vấn hoặc đóng kết nối | HTTP 503 với thông báo cố định; không đưa chi tiết kết nối ra JSON |
| Gửi HEAD | Vẫn truy vấn SQL, trả cùng trạng thái nhưng không có body |
| Gửi POST | HTTP 405, không mở kết nối SQL |

`DB_CONNECT_TIMEOUT` mặc định 5 giây, thấp nhất 1 giây. `get_conn()` truyền giá trị này cho bước kết nối; riêng health còn đặt timeout cho truy vấn. Không coi đây là thời hạn chung cho mọi truy vấn nghiệp vụ hoặc toàn bộ request. Health không gọi nguồn môi trường, chuẩn bị schema hay nạp model.

## Kiểm tra khi truy vấn và lưu lỗi

[test_database_connections.py](../tests/test_database_connections.py) kiểm tra các nhánh sau bằng `MagicMock`:

| Phần có sẵn | Tình huống và điều cần giữ |
|---|---|
| `app.query()` | Thành công, lỗi SQL và lỗi lúc thoát ngữ cảnh giao dịch đều gọi đóng kết nối |
| `app.update_environment()` | Lỗi ghi cảnh báo, phân tích, snapshot hoặc `commit()` trả 503; không đưa snapshot mới vào cache. Khi thành công, gọi commit rồi mới có snapshot trong cache của địa điểm |
| `ReportRepository` | Chuẩn bị schema, tạo, liệt kê và đọc báo cáo đều đóng kết nối khi thành công hoặc khi câu SQL lỗi; schema lỗi không được đánh dấu sẵn sàng |
| `LocationStore.ensure_schema()` | Schema lỗi vẫn đóng kết nối, giữ `ready` là `False`; lần gọi sau có thể thử lại và đánh dấu sẵn sàng sau khi thành công |
| `AirMapRepository` | Lỗi chuẩn bị schema hoặc đọc mẫu vẫn đóng kết nối. Lỗi commit khi lưu mẫu mới không đưa lô chưa lưu vào cache |

Mã dùng `with closing(connection) as conn, conn:` để vừa thoát ngữ cảnh giao dịch vừa đóng kết nối. Bài test kiểm tra lời gọi `__exit__()` với đúng kiểu lỗi và `close()`, kể cả khi bước thoát giao dịch ném lỗi. Đây là kiểm tra cách mã dùng kết nối giả, chưa xác nhận rollback, tính nguyên vẹn dữ liệu hoặc hết rò rỉ kết nối trên SQL Server thật.

Đối chiếu các hàm trong [app.py](../app.py), [location_catalog.py](../location_catalog.py), [environment_reports.py](../environment_reports.py) và [air_quality_map.py](../air_quality_map.py) khi sửa đường ghi. Lỗi nguồn trả 502 trước bước lưu là trường hợp khác; xem [kiểm tra dữ liệu nguồn và cache](kiem-thu-du-lieu-nguon.md).

## Khi mock qua nhưng ứng dụng vẫn lỗi SQL

| Biểu hiện | Phần cần đối chiếu trên môi trường triển khai riêng |
|---|---|
| Health trả 503 | Driver, instance, database, xác thực và kết quả truy vấn; phản hồi cố ý không công khai chi tiết lỗi |
| Health 200 nhưng danh mục/báo cáo/bản đồ trả 503 | Schema và quyền của tài khoản ứng dụng. `SELECT 1` qua không chứng minh có quyền tạo/sửa bảng hoặc ghi dữ liệu |
| Số liệu cũ vẫn hiện sau lần lưu lỗi | Đọc lỗi và giờ snapshot; cache cũ không chứng minh lần ghi vừa rồi đã thành công |

Các kiểm tra mock không cấp quyền SQL, chạy schema hoặc gọi lại API nghiệp vụ trên ứng dụng đang dùng. Chuẩn bị SQL theo [hướng dẫn cài đặt](huong-dan-chi-tiet.md#chọn-địa-điểm-và-lưu-database) ở môi trường riêng. Xem [tác động ghi của từng API](api-hien-co.md#địa-điểm-và-dữ-liệu-trả-về) trước khi kiểm tra tích hợp: một số GET vẫn có thể chuẩn bị schema, cập nhật danh mục hoặc lưu mẫu.
