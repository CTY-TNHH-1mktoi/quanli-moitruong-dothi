# Kiểm tra dữ liệu nguồn và cache

[Về README](../README.md) · [Mục lục tài liệu](README.md) · [Các nhóm offline](kiem-thu-offline.md)

Hướng dẫn này dành cho phần lấy số đo, khôi phục snapshot và bản đồ đã có. Các bài bên dưới dùng SQL/HTTP giả, đồng hồ cố định khi cần và ZIP thử trong bộ nhớ/thư mục tạm. Không cần chạy Flask, mở cổng, gọi nguồn môi trường hoặc nạp mô hình.

## Cache nào được dùng lại

| Thành phần | Điều kiện dùng lại | Khi dữ liệu hỏng hoặc hết hạn |
|---|---|---|
| `/api/capnhat` | Cache bộ nhớ của đúng địa điểm có tuổi từ 0 đến dưới 600 giây; nếu không dùng được thì đọc snapshot SQL mới nhất của nơi đó. Snapshot SQL cần JSON object, `DiaDiem.MaDiaDiem` khớp, `DuLieu` là object và thời gian bản ghi còn trong khoảng trên. Chỉ số phải là số hữu hạn hoặc `null`, bụi/khí/AQI không âm, độ ẩm trong 0–100%; nhiệt độ và tiếng ồn có thể âm. | Bỏ snapshot không hợp lệ rồi gọi nguồn để cập nhật. Cache có giờ tương lai sau khi đồng hồ lùi cũng không được coi là mới. Lỗi truy vấn SQL trả 503, không chuyển sang gọi nguồn. |
| `/api/bando/khongkhi` | Mẫu đúng ô/tọa độ, số hợp lệ, `ThoiGianLay` nằm trong giờ hiện tại theo Việt Nam và không vượt giờ đang xét. | Không dùng mẫu hỏng trong bộ nhớ/SQL; tải lại các ô thiếu và giữ các ô hợp lệ khác. Giờ nguồn được kiểm tra riêng, không được thay bằng giờ lấy mẫu. |
| NoiseCapture | Thử tải lại `.runtime/noise-vietnam.zip` nếu file bị thiếu, đủ 24 giờ tuổi hoặc có giờ sửa trong tương lai. Khoảng cách giữa hai lần thử ít nhất 600 giây theo đồng hồ đơn điệu. | ZIP tải về phải có `.areas.geojson` với danh sách `features` đọc được trước khi thay file cũ. Lỗi tải hoặc định dạng giữ file cũ. Feature riêng lẻ sai được bỏ qua. Nếu file trên đĩa hỏng hoặc mất, tiến trình có thể dùng tiếp các ô hợp lệ đã đọc. |

Snapshot được dùng lại giữ số đo và giờ nguồn đã lưu. Tuổi cache tính theo giờ snapshot/lấy mẫu, không chứng minh thời gian đo của nguồn là hiện tại. Với NoiseCapture, ngày tải ZIP cũng không đổi `DoDauTien`/`DoGanNhat` của dữ liệu lịch sử.

Snapshot cập nhật còn cần `Manguon` là số nguyên dương trong phạm vi SQL INT (`1–2147483647`). Khi đọc từ SQL, mã trong JSON phải khớp `Manguon` của hàng chứa nó; mã lệch hoặc sai kiểu khiến snapshot bị bỏ và cập nhật lại. Không lấy thời gian mới của hàng SQL để coi nội dung sao chép từ bản ghi khác là hợp lệ.

`ThoiGian` trong chính snapshot cũng phải có ngày và giờ hợp lệ, không nằm trong tương lai và chưa đủ 600 giây tuổi. Giờ mới của hàng SQL hoặc vỏ cache không làm mới nội dung cũ, thiếu giờ hay sai giờ. Snapshot bị bỏ thì luồng vẫn thử cập nhật và trả lỗi nguồn/SQL nếu thất bại. Kiểm tra này không áp dụng tuổi 600 giây cho các mốc giờ nguồn bên trong `DuLieu`; dữ liệu NoiseCapture lịch sử vẫn giữ ngày đo gốc.

NoiseCapture chọn `DoDauTien`/`DoGanNhat` theo thời điểm thực sau khi đối chiếu offset, giữ chuỗi giờ gốc trong kết quả. Giờ đo sai, chỉ có ngày hoặc thiếu offset được coi là chưa rõ thời gian; ô đo và giá trị tiếng ồn hợp lệ vẫn được giữ. Không tự đoán múi giờ hoặc lấy giờ tải ZIP điền vào.

Một danh sách `features: []` hợp lệ vẫn là nguồn không có ô đo; khác ZIP thiếu file vùng hoặc sai cấu trúc. Không có ô NoiseCapture phù hợp với địa điểm/bán kính thì tiếng ồn là thiếu, không lấy số của nơi khác hoặc điền 0.

Phép tổng hợp tiếng ồn chuẩn hóa trọng số trước khi cộng năng lượng, tránh tạo `Infinity` khi số lượt đo lớn nhưng từng trọng số vẫn hữu hạn. Đây vẫn là trung bình theo năng lượng dBA; tỷ lệ trọng số, số ô và giờ đo lịch sử được giữ. Test dùng trọng số rất lớn để tái hiện tràn số, không mô tả số lượt đo thực tế của nguồn.

Khi đọc lại ZIP lỗi, log ghi lỗi và `loaded_mtime` không được cập nhật thành công; lần sau vẫn có thể đọc file đã sửa. Các ô giữ trong bộ nhớ chỉ tồn tại trong tiến trình hiện tại, không được ghi đè vào ZIP hỏng. Chưa từng đọc được ô nào thì tiếp tục trả thiếu. Một ZIP mới hợp lệ nhưng không có ô đo vẫn thay thế dữ liệu cũ bằng danh sách rỗng.

## Phân biệt thiếu dữ liệu với lỗi nguồn

JSON nguồn lồng quá sâu đến mức bộ giải mã không đọc được cũng trả lỗi nguồn 502, giống JSON hỏng. Luồng dừng trước khi đọc NoiseCapture, chạy RF hay mở giao dịch lưu số đo; không trả nội dung phản hồi nguồn trong thông báo lỗi. `test_environment_source.py` dùng `requests.Response` chứa JSON dựng sẵn để kiểm tra bộ giải mã thật, còn HTTP/SQL/model vẫn bị giả lập hoặc chặn.

| Tình huống | Kết quả cần giữ |
|---|---|
| Nguồn thời tiết/không khí có `current` hợp lệ nhưng thiếu một chỉ số | Giữ chỉ số đó là `null`; số 0 hợp lệ vẫn là 0. Không suy US AQI từ PM2.5. |
| Chỉ `current.time` thiếu hoặc sai định dạng | Giữ số đo hợp lệ, giờ nguồn là `null`; timestamp hợp lệ giữ nguyên giờ và offset. |
| `current.time` chỉ có ngày, ngày dạng gọn/tuần ISO hoặc ký tự ngăn ngày giờ sai | Coi giờ nguồn là thiếu; không thêm giờ 00:00. Dashboard giữ chuỗi giờ hợp lệ, bản đồ chuẩn hóa ISO như trước; cả hai không lấy giờ refresh thay vào. |
| JSON/`current` sai cấu trúc, chỉ số là chuỗi/boolean/số không hữu hạn hoặc gây tràn, hay giá trị âm ngoài nhiệt độ | `/api/capnhat` trả 502 trước bước dự đoán và lưu số đo; phản hồi không chứa chi tiết lỗi nguồn. |
| Độ ẩm nguồn lớn hơn 100% | Trả 502 trước khi đọc nguồn không khí, gọi NoiseCapture, RF hoặc mở kết nối lưu số đo. Độ ẩm `0`, `100` và `null` vẫn được nhận; không ép giá trị sai về 100%. |
| Lô nguồn bản đồ không thể ghi thành JSON chuẩn | Không chèn mẫu nào của lô đó. Nếu còn ô cache có AQI dùng được thì trả 200 kèm `CanhBao`, ô thiếu để `null`; không còn thì trả 502. |
| AQI/PM2.5 bản đồ là chuỗi hoặc boolean; `location_id` sai kiểu | Không ép chuỗi/boolean thành số đo. `location_id` nếu có phải là số nguyên đúng thứ tự, không nhận `false` như 0 hoặc `true` như 1. |
| NoiseCapture tải lỗi nhưng còn file cũ đọc được | Có thể tiếp tục trả tiếng ồn lịch sử từ file cũ; không đổi ngày đo thành ngày tải lại. |

Hai API cập nhật/bản đồ vẫn có thể chuẩn bị schema hoặc ghi SQL khi gọi thật. Điều kiện “không lưu số đo/mẫu của lô lỗi” không có nghĩa toàn bộ request không thể ghi database. Dùng các bài mock bên dưới để kiểm tra trong checkout riêng.

## Đọc giờ nguồn đầu và cuối của bản đồ

`ThoiGianNguonDau` và `ThoiGianNguonCuoi` là mốc sớm nhất/muộn nhất theo thời điểm thực của các ô có AQI và giờ nguồn. Không xếp chúng bằng thứ tự chuỗi ngày giờ. Timestamp không có offset được hiểu theo múi giờ Việt Nam (`+07:00`); JSON vẫn giữ nguyên chuỗi và offset nguồn.

Ví dụ cố định trong `AirGridTimeTests`, không phải dữ liệu hiện tại:

| Giờ trong ô | Thời điểm UTC để so sánh | Trường kết quả |
|---|---|---|
| `2026-12-09T08:00:00+07:00` | `2026-12-09T01:00:00Z` | `ThoiGianNguonDau` |
| `2026-12-08T23:45:00-02:00` | `2026-12-09T01:45:00Z` | `ThoiGianNguonCuoi` |

Ô thiếu AQI không góp vào khoảng giờ dù có timestamp; AQI bằng 0 vẫn là dữ liệu hợp lệ. Ô có AQI nhưng thiếu giờ vẫn được tính trong `SoDiem`, chỉ không góp mốc thời gian. Không có mốc dùng được thì cả hai trường giờ là `null`. Khoảng này không thay cho `ThoiGianLay` của cache và không xác nhận mọi ô đều có cùng giờ nguồn.

## Chạy đúng nhóm kiểm tra

Chạy từ thư mục gốc repo, bằng Python đã cài `requirements.txt`. Nếu môi trường Python nằm ngoài checkout, đổi `$python` sang đường dẫn interpreter đó:

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B -m unittest discover -s tests -p test_environment_source.py -v
& $python -B -m unittest discover -s tests -p test_source_time.py -v
& $python -B -m unittest discover -s tests -p test_monitoring_snapshots.py -v
& $python -B -m unittest discover -s tests -p test_air_quality_map.py -v
& $python -B -m unittest discover -s tests -p test_noise_data.py -v
```

| Nhóm | Phần kiểm tra bằng giả lập |
|---|---|
| `test_environment_source.py` | HTTP thời tiết/không khí và NoiseCapture giả; kiểm tra số/giờ nguồn, độ ẩm vượt 100%, biên 0/100 và giá trị thiếu, 502 trước khi lưu, JSON lưu qua kết nối SQL giả và không gọi RF thật. |
| `test_source_time.py` | Kiểm tra ngày cần có giờ, ngày/offset không hợp lệ và giữ thời điểm lịch sử với offset; không dùng SQL/HTTP/model. |
| `test_monitoring_snapshots.py` | Hàng SQL và đồng hồ cố định; kiểm tra snapshot đúng nơi, hỏng JSON, số không hữu hạn, JSON quá sâu, hết hạn/giờ tương lai và lỗi SQL. Hàm cập nhật được thay bằng mock nên không tải hay lưu số đo mới. |
| `test_air_quality_map.py` | SQL/HTTP giả; kiểm tra ô/lưới, cache SQL/bộ nhớ hỏng, giờ lấy mẫu, tải đồng thời, giữ ô tốt khi nguồn lỗi và từ chối lô JSON lỗi trước khi chèn mẫu. `AirGridTimeTests` dùng Flask test client với mẫu ô giả để kiểm tra offset khác ngày, giờ không có offset và ô thiếu AQI/giờ. |
| `test_noise_data.py` | ZIP dựng trong bộ nhớ, HTTP giả, file cache trong thư mục tạm; kiểm tra GeoJSON, ô lỗi, số 0, giờ khác offset/thiếu múi giờ, giữ file cũ khi tải lỗi, giữ ô đã đọc khi file hỏng/mất và đọc lại ZIP đã sửa. |

Mỗi lệnh cần mã thoát 0 và `OK`; ghi riêng lỗi và skip, không tính skip là đã kiểm tra. Test qua chỉ xác nhận cách xử lý fixture. Chưa xác nhận SQL Server, quyền/schema thật, nguồn còn truy cập được, độ mới/phạm vi số đo hay kết quả mô hình. Các ngày trong fixture là mốc thử cố định, không phải số đo của hôm chạy test.

Lỗi JSON của **báo cáo đã lưu** có cách xử lý khác snapshot cập nhật: API báo lỗi thay vì tự tải số mới để tính lại. Xem [lỗi mở nội dung báo cáo](lich-su-bao-cao.md#có-báo-cáo-trong-lịch-sử-nhưng-không-mở-được).
