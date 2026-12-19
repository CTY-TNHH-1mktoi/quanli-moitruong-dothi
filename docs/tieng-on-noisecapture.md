# Đọc tiếng ồn và cache NoiseCapture

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Ứng dụng lấy tiếng ồn từ bản ZIP Việt Nam cấu hình trong [noise_data.py](../noise_data.py), không lấy trường này từ Open-Meteo. Đây là dữ liệu NoiseCapture tổng hợp khu vực, có thể gồm các lần đo lịch sử; giờ cập nhật dashboard không làm nó thành phép đo trực tiếp hiện tại. Hướng dẫn dưới đây mô tả cách mã đang chọn và giữ dữ liệu, không xác nhận nguồn hiện còn tải được.

## Chọn ô theo địa điểm

Mỗi địa điểm trong [locations.json](../locations.json) có tọa độ tham chiếu tiếng ồn `ViDoTiengOn`, `KinhDoTiengOn`; khi không có thì dùng `ViDo`, `KinhDo`. Nếu có `TepTiengOn`, chỉ các ô của đúng file `.areas.geojson` đó được xét, kể cả khi file khác có ô ở gần.

Trong số ô đúng file, ứng dụng chọn ô có tọa độ đại diện cách tâm không quá `NOISE_RADIUS_KM` (mặc định 2 km). Với Polygon, tọa độ này là trung bình các đỉnh vòng ngoài sau khi bỏ đỉnh đóng lặp; MultiPolygon chỉ dùng vòng ngoài của polygon đầu. Đây không phải kiểm tra mọi phần diện tích đa giác nằm trong bán kính. Thay địa điểm trên dashboard không biến tọa độ tham chiếu thành vị trí đo của thiết bị người dùng.

Không có ô phù hợp thì kết quả tiếng ồn là thiếu; không lấy ô của thành phố khác để bù. Bán kính không lọc theo ngày đo: các ô lịch sử hợp lệ trong vùng vẫn có thể được dùng.

## Đọc giá trị và metadata

Trong snapshot `/api/capnhat`, `DuLieu.TiengOn` là giá trị tổng hợp, còn `DuLieu.TiengOn_ChiTiet` có các trường sau khi có ô phù hợp:

| Trường | Ý nghĩa |
|---|---|
| `TiengOn` | LAeq tổng hợp theo năng lượng, làm tròn hai chữ số thập phân |
| `SoO` | Số ô đã chọn sau lọc file và bán kính |
| `SoLanDo` | Tổng trọng số `measure_count`, trả dạng số nguyên; thiếu trọng số ở một ô thì dùng 1 |
| `BanKinhKm`, `KhuVuc` | Bán kính dùng để lọc và tên khu vực tham chiếu |
| `DoDauTien`, `DoGanNhat` | Mốc đầu/cuối của các ô có thời gian nguồn hợp lệ; có thể là `null` |
| `Nguon` | Mô tả NoiseCapture tổng hợp quanh khu vực, không phải đo trực tiếp theo thời gian thực |

Phép tổng hợp là `10 × log10(Σ(w × 10^(LAeq/10)) / Σw)`, không lấy trung bình số học các dB. Ví dụ fixture gồm 60 dB có trọng số 1 và 80 dB có trọng số 3 cho 78,77 dB. `SoO` và `SoLanDo` không cho biết chuỗi đo có liên tục, có bao nhiêu thiết bị độc lập hoặc thời lượng đo. Không suy ra mức đạt quy chuẩn từ các trường này.

Timestamp nguồn cần có offset hợp lệ. Hai mốc được chọn theo thời điểm thực sau khi xét offset, nhưng giữ nguyên chuỗi gốc; không xếp bằng thứ tự chữ. Giờ sai/thiếu múi giờ thành `null` mà không bỏ ô có giá trị tiếng ồn hợp lệ. Không dùng giờ tải ZIP hoặc `ThoiGian` của dashboard thay vào. Số 0 hợp lệ vẫn được giữ, khác `null` khi thiếu dữ liệu.

## Hai lớp cache và trường hợp tải lỗi

Một file `.runtime/noise-vietnam.zip` dùng chung cho các địa điểm; danh sách ô sau khi đọc được giữ trong bộ nhớ. Bộ tổng hợp lọc lại theo từng địa điểm, không dùng kết quả tổng hợp của nơi trước cho nơi mới.

Khi có yêu cầu tiếng ồn, mã thử tải ZIP nếu file bị thiếu, đã đủ 24 giờ tuổi hoặc có giờ sửa nằm trong tương lai. Hai lần thử cách nhau ít nhất 600 giây theo đồng hồ đơn điệu, kể cả khi giờ hệ thống thay đổi. Lệnh tải có timeout 120 giây. File mới được kiểm tra ZIP/GeoJSON trước khi thay file cũ. Cache snapshot của `/api/capnhat` có thời hạn riêng.

| Tình huống | Dữ liệu trả về |
|---|---|
| Tải lại lỗi, file cũ còn đọc được | Tiếp tục tổng hợp từ file cũ, giữ nguyên ngày đo lịch sử |
| File trên đĩa hỏng/mất, tiến trình đã đọc ô trước đó | Có thể dùng các ô trong bộ nhớ; không khẳng định file trên đĩa đã được sửa |
| File hỏng/mất, tiến trình chưa có ô và chưa tải được nguồn hợp lệ | Không có tiếng ồn; `TiengOn` và `TiengOn_ChiTiet` trong snapshot là `null` |
| ZIP hợp lệ nhưng danh sách ô rỗng | Dữ liệu mới là rỗng; không giữ các ô cũ chỉ để còn số hiển thị |
| Có ô nhưng không thuộc file/bán kính của địa điểm | Không có tiếng ồn cho địa điểm đó |

Log `Không cập nhật được NoiseCapture; giữ dữ liệu hiện có` báo lần thử tải thất bại; `Không đọc được NoiseCapture` báo lỗi đọc file. Không có số trên giao diện chưa đủ để phân biệt lỗi file với vùng thiếu ô. Đọc cùng metadata, địa điểm và log; không xóa cache đang dùng chỉ để thử lại khi chỉ cần kiểm tra mã.

## Kiểm tra không tải nguồn thật

Chạy từ gốc repo bằng Python có `requirements.txt`:

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B -m unittest discover -s tests -p test_noise_data.py -v
& $python -B -m unittest discover -s tests -p test_locations.py -v
```

`test_noise_data.py` dựng ZIP trong bộ nhớ, dùng HTTP giả và file cache trong thư mục tạm. Nó kiểm tra GeoJSON sai/trống, giá trị 0, timestamp lịch sử, thứ tự offset, tải lỗi giữ file cũ, file hỏng/mất giữ ô đã đọc và đọc lại ZIP được sửa. Bài không sửa `.runtime/noise-vietnam.zip` của ứng dụng.

Hai bài trong `NoiseLocationTests` của `test_locations.py` kiểm tra tổng hợp năng lượng có trọng số và cách ly theo file/bán kính. Các bài còn lại kiểm tra cache/ngữ cảnh địa điểm bằng mock. Mã thoát cần là 0 với `OK`; ghi riêng lỗi và skip. Kết quả không xác nhận dữ liệu NoiseCapture mới, vùng thực có đủ ô, SQL Server hoặc model RF thật. Thiếu tiếng ồn còn ảnh hưởng [trạng thái đủ năm đầu vào của RF](phan-loai-random-forest.md#năm-đầu-vào-và-ba-trạng-thái).
