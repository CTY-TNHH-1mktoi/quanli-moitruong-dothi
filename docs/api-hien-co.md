# API môi trường và báo cáo hiện có

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Tài liệu đối chiếu với [app.py](../app.py), [environment_reports.py](../environment_reports.py), [air_quality_map.py](../air_quality_map.py) và [location_catalog.py](../location_catalog.py). Xem [cấu hình chạy](huong-dan-chi-tiet.md#cấu-hình) trước khi dùng trên môi trường triển khai. Hợp đồng chat được mô tả riêng trong hướng dẫn chi tiết.

## Địa điểm và dữ liệu trả về

Các GET nghiệp vụ nhận `location` ở query string. `POST /api/capnhat` cũng lấy địa điểm từ query string, còn `POST /api/baocao` lấy từ JSON. Bỏ địa điểm thì dùng `hanoi`; chuỗi rỗng hoặc mã không thuộc `locations.json` là không hợp lệ. Không dùng tên hiển thị thay cho `MaDiaDiem`.

| Endpoint | Kết quả khi thành công | Có thể ghi gì |
|---|---|---|
| `GET /api/health` | 200, `Flask: ok` và `Database: ok` | Chỉ `SELECT 1`, đóng kết nối; không sửa schema |
| `GET /api/diadiem` | 200, object có `MacDinh`, `DiaDiem` | Chuẩn bị schema địa điểm và cập nhật danh mục SQL |
| `GET` hoặc `POST /api/capnhat` | 200, snapshot có `Manguon`, `DiaDiem`, `DuLieu`, `DuDoanRF`, `CanhBao`, `PhanTich` | Khi cần làm mới: thu thập nguồn, lưu số đo/cảnh báo/phân tích và snapshot; có cache riêng từng nơi trong 600 giây |
| `GET /api/dulieu/moinhat` | 200, bản ghi mới nhất hoặc `{}` | Có thể chuẩn bị schema địa điểm |
| `GET /api/dulieu/lichsu` | 200, mảng bản ghi cũ → mới, rỗng là `[]` | Có thể chuẩn bị schema địa điểm |
| `GET /api/canhbao` | 200, mảng cảnh báo mới → cũ của địa điểm | Có thể chuẩn bị schema địa điểm |
| `GET /api/phantich` | 200, mảng phân tích mới → cũ của địa điểm | Có thể chuẩn bị schema địa điểm |
| `GET /api/bando/khongkhi` | 200, lưới `ViDo`, `KinhDo`, ma trận `AQI`, `PM25` và metadata nguồn | Chuẩn bị schema bản đồ, gọi nguồn và lưu mẫu chưa có trong cache giờ hiện tại |
| `GET /api/baocao` | 200, mảng thông tin báo cáo mới → cũ của địa điểm | Có thể chuẩn bị schema địa điểm/báo cáo |
| `GET /api/baocao/<id>` | 200, nội dung JSON đã lưu, không tính lại | Có thể chuẩn bị schema địa điểm/báo cáo |
| `POST /api/baocao` | 201, báo cáo mới có `MaBaoCao` | Đọc bản ghi trong kỳ rồi lưu một báo cáo mới |

GET không đồng nghĩa với không ghi database trong repo này. Khi chỉ kiểm tra mã, dùng Flask test client và mock thay vì gọi các endpoint nghiệp vụ lên ứng dụng đang dùng. Health qua cũng không xác nhận quyền chạy các bước chuẩn bị schema.

## Đọc dữ liệu giám sát đã lưu

`/api/dulieu/moinhat` và `/api/dulieu/lichsu` đọc các hàng `NguonDL`, không gọi nguồn để tạo số đo mới. Phản hồi khác snapshot của `/api/capnhat`:

| Phản hồi | Cấu trúc và cách đọc |
|---|---|
| `/api/capnhat` | Object có `DuLieu`, `DuDoanRF`, `PhanTich`, `CanhBao` và `DiaDiem`; có thể dùng lại snapshot hoặc thu thập/lưu mới |
| `/api/dulieu/moinhat` | Một object chứa các cột SQL như `Manguon`, `ThoiGian`, `PM25`, `TiengOn`, `MaDiaDiem`, `ChiTiet`; chưa có hàng thì `{}` |
| `/api/dulieu/lichsu` | Mảng các hàng cùng dạng với bản mới nhất; chưa có hàng thì `[]` |
| `/api/canhbao`, `/api/phantich` | Mảng các cột của bảng cảnh báo/phân tích, lọc địa điểm qua `Manguon`; API không bọc thêm `DiaDiem` hay `DuLieu` |

Các giá trị SQL `DECIMAL` được chuyển thành số JSON, `DATETIME` thành chuỗi ISO không có offset; `NULL` giữ là `null`. Riêng `ChiTiet` vẫn là **chuỗi JSON đã lưu**, không tự giải mã thành object. Hàng cũ có thể thiếu nội dung này. Không đọc `row.DuLieu` từ phản hồi mới nhất hoặc giả định `US_AQI` là cột SQL trực tiếp: snapshot đầy đủ được lưu trong `ChiTiet` khi cập nhật thành công.

“Mới nhất” là mới nhất **trong SQL của địa điểm đó**, không xác nhận nguồn còn mới. Thứ tự được chọn theo `ThoiGian DESC, Manguon DESC`; lịch sử lấy tối đa `limit` hàng mới nhất rồi đảo thành cũ → mới để vẽ biểu đồ. Cảnh báo và phân tích vẫn là mới → cũ, khi trùng giờ lần lượt ưu tiên `Macanhbao` hoặc `Maphantich` lớn hơn. Không đảo các mảng này chỉ vì biểu đồ lịch sử dùng thứ tự khác.

Bốn route đọc trên từ chối `location` rỗng/không tồn tại bằng 400 trước khi chuẩn bị schema hoặc truy vấn; không rơi về Hà Nội. Kết quả `{}`/`[]` với HTTP 200 là chưa có bản ghi phù hợp, khác SQL lỗi 503 và khác kết luận môi trường an toàn. Việc đọc vẫn có thể chuẩn bị schema địa điểm như bảng ở trên.

Kiểm tra quy tắc địa điểm bằng Flask test client, không mở server:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_monitoring_api.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_locations.py -v
```

`test_monitoring_api.py` kiểm tra địa điểm sai bị chặn trước schema/truy vấn. `test_locations.py` kiểm tra tham số địa điểm được truyền vào bốn truy vấn, cùng cache và ngữ cảnh riêng từng nơi. Hai nhóm dùng SQL/API và sinh phản hồi giả lập; chúng không xác nhận schema, nội dung hay thứ tự hàng do SQL Server thật trả về. Thứ tự và cấu trúc ở trên được đối chiếu trực tiếp với route và `rows_to_dicts` trong [app.py](../app.py).

## Tạo báo cáo bằng JSON

Gửi `Content-Type: application/json` với một object có `days` là số nguyên `1`, `7` hoặc `30`. `location` là mã địa điểm trong object này. Chẳng hạn, yêu cầu tạo báo cáo 7 ngày cho TP.HCM có dạng:

```http
POST /api/baocao
Content-Type: application/json

{"days": 7, "location": "tphcm"}
```

| Yêu cầu | Kết quả |
|---|---|
| Body có `days` hợp lệ và `location: "tphcm"` | Tạo báo cáo TP.HCM, trả 201 kèm `MaBaoCao` nếu lưu thành công |
| Body có `days` hợp lệ nhưng thiếu `location` hoặc đặt `null` | Dùng `hanoi`, kể cả khi URL có `?location=tphcm` |
| Body có `location` rỗng hoặc mã không tồn tại, với `days` hợp lệ | Trả 400 lỗi địa điểm trước khi tạo báo cáo |
| Body thiếu, JSON hỏng, form, JSON không phải object hoặc `days` sai | Trả 400 với `Chọn kỳ báo cáo 1, 7 hoặc 30 ngày.` trước khi tạo báo cáo. Chuỗi `"7"`, số thực `7.0` và boolean đều bị từ chối. |

Khi liệt kê hoặc mở báo cáo bằng GET, truyền cùng mã qua `?location=...`. Kiểm tra bước tạo, mở lại và từ chối kỳ/địa điểm sai bằng `test_environment_reports.py` trong [hướng dẫn offline](kiem-thu-offline.md#chọn-nhóm-theo-phần-sửa). Các ca route dùng lớp lưu báo cáo giả lập nên có thể chạy mà không tạo bản ghi thật.

## Phân trang và mở báo cáo

| Endpoint | Tham số | Mặc định | Khoảng nhận sau khi giới hạn |
|---|---|---|---|
| `/api/dulieu/lichsu` | `limit` | 12 | 1–500 |
| `/api/canhbao` | `limit` | 20 | 1–200 |
| `/api/phantich` | `limit` | 1 | 1–50 |
| `GET /api/baocao` | `limit` | 10 | 1–50 |
| `GET /api/baocao` | `offset` | 0 | 0–1000000 |

Các tham số trên được chuyển bằng `type=int`: không chuyển được thì dùng mặc định; số nguyên vượt khoảng bị giới hạn về biên. Ví dụ `limit=0` thành 1, `limit=9999` của lịch sử thành 500, `offset=-2` thành 0. Chúng không trả HTTP 400 chỉ vì vượt khoảng.

Khi mở báo cáo vừa tạo, dùng `MaBaoCao` trong phản hồi và cùng `location`. ID không tồn tại, thuộc địa điểm khác hoặc ngoài khoảng SQL INT dương `1–2147483647` trả 404. Một báo cáo không có bản ghi trong kỳ vẫn có thể được lưu; đọc `TongQuan.SoBanGhi` và `GhiChu` trước khi kết luận về môi trường.

Thống kê báo cáo mới coi PM2.5/PM10 âm và độ ẩm ngoài 0–100% là thiếu, không thay bằng 0 hay loại cả bản ghi. `ChiSo[].SoBanGhi` đếm giá trị hợp lệ của từng chỉ số, khác tổng `TongQuan.SoBanGhi`; xem [cách đọc số hợp lệ, số thiếu và mẫu số thống kê](lich-su-bao-cao.md#đọc-số-bản-ghi-hợp-lệ-và-thiếu). Quy tắc không sửa dữ liệu nguồn hoặc nội dung báo cáo cũ.

Danh sách báo cáo không đọc JSON nội dung. `GET /api/baocao/<id>` có thể trả 503 dù bản đó vẫn xuất hiện trong danh sách: trường `loi` là `Không đọc được nội dung báo cáo đã lưu. Hãy thử lại sau.` khi JSON hỏng, không phải object, chứa số không hữu hạn hoặc có `DiaDiem` không hợp lệ/khác địa điểm SQL. API không tính lại hay ghi đè bản lưu. Xem [cách phân biệt lỗi và kiểm tra bản đang mở](lich-su-bao-cao.md#có-báo-cáo-trong-lịch-sử-nhưng-không-mở-được).

Nếu có `DuLieu`, nội dung phải là mảng các object; `MaDiaDiem` được lưu trong từng bản ghi phải khớp địa điểm của hàng báo cáo SQL. Lớp `DiaDiem` ngoài cùng đúng không đủ để chấp nhận bản ghi bên trong thuộc nơi khác. Nội dung sai trả cùng lỗi 503, không lọc bớt rồi tính lại báo cáo. Báo cáo cũ chưa có `DuLieu` hoặc bản ghi chưa có trường `MaDiaDiem` vẫn đọc được; số đo và giờ lịch sử được giữ nguyên.

Nếu có `CanhBao`, nội dung cũng phải là mảng các object. Khi báo cáo có `DuLieu`, `Manguon` của mỗi cảnh báo phải là số nguyên thuộc phạm vi SQL INT dương và có trong các bản ghi của báo cáo; boolean, chuỗi hay số thực không thay cho mã nguyên. Cảnh báo không khớp khiến toàn bộ bản lưu trả 503, không bị lọc bỏ để sửa lại thống kê. Bản cũ chưa có `DuLieu` vẫn đọc được danh sách cảnh báo nhưng không có dữ liệu để đối chiếu liên kết này; nội dung và giờ cảnh báo không được tính lại.

## Phạm vi bản đồ và lỗi

Không truyền giới hạn thì bản đồ lấy vùng quanh tọa độ tham chiếu của địa điểm. Nếu truyền một trong `south`, `west`, `north`, `east`, phải truyền đủ cả bốn. Giá trị cần hữu hạn, đúng thứ tự nam < bắc, tây < đông và trong giới hạn tọa độ địa lý. Lưới được cắt theo vùng phục vụ và giới hạn tối đa 196 điểm; vùng ngoài phạm vi trả lưới rỗng thay vì tự lấy cả nước.

| HTTP | Cách hiểu |
|---|---|
| 400 | Địa điểm, kỳ báo cáo hoặc phạm vi bản đồ không hợp lệ; đọc trường `loi` |
| 404 | Không tìm thấy báo cáo trong địa điểm yêu cầu |
| 502 | Lỗi gọi nguồn môi trường hoặc không đủ dữ liệu nguồn bản đồ để phục vụ |
| 503 | SQL không sẵn sàng hoặc nội dung báo cáo đã lưu không đọc được; health dùng `Database: unavailable`, API nghiệp vụ dùng `loi` để phân biệt |

Bản đồ có thể trả 200 kèm `CanhBao` khi chỉ tải được một phần và vẫn còn mẫu AQI dùng được. Vùng thiếu giữ `null`; không điền bằng 0. `ThoiGianLay`/giờ cache khác `ThoiGianNguon`; việc trả 200 không làm dữ liệu nguồn thành số đo trực tiếp hiện tại.

`ThoiGianNguonDau`/`ThoiGianNguonCuoi` chọn theo thời điểm thực sau khi xét múi giờ, chỉ từ ô có AQI và giờ nguồn; không có mốc thì trả `null`. Giờ không có offset được hiểu theo Việt Nam, phản hồi giữ nguyên chuỗi nguồn. Xem [ví dụ offset khác ngày và ô thiếu dữ liệu](kiem-thu-du-lieu-nguon.md#đọc-giờ-nguồn-đầu-và-cuối-của-bản-đồ). Với `/api/capnhat`, độ ẩm nguồn vượt 100% là lỗi nguồn 502 trước khi lưu số đo, khác cách báo cáo xử lý giá trị sai trong các bản ghi cũ.

## Kiểm tra bằng mock

Chạy các nhóm `test_health.py`, `test_locations.py`, `test_environment_reports.py` và `test_air_quality_map.py` theo [hướng dẫn offline](kiem-thu-offline.md#chọn-nhóm-theo-phần-sửa). Các nhóm này kiểm tra route, cách ly địa điểm, báo cáo, cache/lưới và lỗi bằng SQL/API giả lập. Chúng không xác nhận quyền SQL, độ mới của nguồn hoặc file model thật. CSV/PDF của báo cáo được tạo ở giao diện, không có endpoint xuất file riêng trong các route trên.
