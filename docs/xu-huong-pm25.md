# Đọc biểu đồ xu hướng PM2.5

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Chọn địa điểm rồi mở **Xu hướng dữ liệu** trong menu. Biểu đồ dùng `GET /api/dulieu/lichsu?limit=12` của địa điểm đó: tối đa 12 bản ghi SQL gần nhất, trả theo thứ tự cũ → mới. Đây là nồng độ PM2.5 (`µg/m³`) đã lưu, khác US AQI, dữ liệu dự báo và số liệu hiện tại trên thẻ dashboard.

## Điểm, nhãn giờ và khoảng cách

Giao diện chỉ giữ PM2.5 là số hữu hạn không âm; số 0 vẫn là một điểm. Bản ghi thiếu PM2.5, chuỗi số hoặc giá trị sai bị bỏ qua, nên biểu đồ có thể ít hơn 12 điểm. Số lớn bên phải là điểm hợp lệ cuối cùng trong danh sách, không phải trung bình hay giá trị lớn nhất.

Các điểm được giãn đều theo **thứ tự bản ghi**, không theo số phút/giờ giữa hai lần lưu. Hai điểm cạnh nhau có thể cách nhau vài phút hoặc nhiều ngày. Đường nối không chứng minh có số đo liên tục trong khoảng trống. Trục dọc bắt đầu từ 0 và tự đổi thang theo dữ liệu, vì vậy cần đọc số và đơn vị khi so sánh hai địa điểm hoặc hai lần tải.

Tối đa năm nhãn thời gian được đặt ngay dưới các điểm tương ứng, gồm điểm đầu và cuối khi có ít nhất hai điểm. Nhãn hiển thị giờ/ngày Việt Nam; thuộc tính `datetime` giữ chuỗi gốc. Giờ này là `NguonDL.ThoiGian` của bản ghi đã lưu, không phải giờ nguồn Open-Meteo hay giờ vừa mở trang. Xem [quy tắc timestamp và múi giờ](dashboard-khi-tai-loi.md#đọc-giờ-cập-nhật-cảnh-báo-và-xu-hướng).

| Trạng thái | Cách đọc |
|---|---|
| **Bản ghi gần nhất: …** | Giờ của điểm PM2.5 hợp lệ cuối cùng; ngày cũ vẫn được giữ nguyên |
| **Bản ghi gần nhất chưa có thời gian hợp lệ.** | Vẫn có PM2.5 để vẽ, nhưng không xác định được giờ của điểm cuối; nhãn thiếu giờ là `—` |
| **Chưa có bản ghi PM2.5.** | Danh sách tải được nhưng không có điểm PM2.5 hợp lệ; số lớn là `—` |
| **Không tải được lịch sử** / **Chưa tải được lịch sử PM2.5.** | Yêu cầu lỗi hoặc phản hồi sai cấu trúc; biểu đồ bị xóa, khác lịch sử rỗng hợp lệ |

Nếu lịch sử lỗi, đọc thông báo ở biểu đồ dù thẻ số liệu hiện tại đã tải thành công. Thử lại bằng **Cập nhật dữ liệu**; thao tác này có thể thu thập và lưu số đo qua `/api/capnhat`, xem [các route có thể ghi SQL](api-hien-co.md#địa-điểm-và-dữ-liệu-trả-về).

## Nhãn tăng, giảm và dao động

[Hàm `describeTrend`](../static/script.js) chỉ so sánh giá trị đầu và cuối sau khi lọc. Ngưỡng thay đổi là `max(3, 15% giá trị đầu)` theo `µg/m³`:

| Điều kiện | Nhãn |
|---|---|
| Ít hơn hai điểm | **Chưa đủ dữ liệu** |
| Cuối − đầu lớn hơn ngưỡng | **Đang tăng** |
| Đầu − cuối lớn hơn ngưỡng | **Đang giảm** |
| Các trường hợp còn lại, kể cả đúng bằng ngưỡng | **Dao động nhẹ** |

Ví dụ giả định: `20 → 23` là **Dao động nhẹ**, `20 → 24` là **Đang tăng**, `20 → 16` là **Đang giảm**. Chuỗi `20 → 100 → 20` vẫn là **Dao động nhẹ** vì hai đầu bằng nhau. Nhãn không xét tốc độ thay đổi theo thời gian hoặc toàn bộ dao động giữa hai đầu; không dùng nó làm kết luận rằng mọi bản ghi đều ổn định.

## Kiểm tra bằng dữ liệu giả lập

Chạy tại gốc checkout bằng Python có `requirements-dev.txt` và Microsoft Edge; nếu dùng interpreter ngoài repo, xem [cách chọn môi trường](kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục):

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B tests/browser/check_trend_times.py
node tests/test_frontend_time.cjs
```

[Bài Edge](../tests/browser/check_trend_times.py) tự mở server tĩnh trên cổng trống, mock mọi API và chặn HTTPS ngoài. Không dùng `TEST_BASE_URL`, Flask, SQL Server hoặc model. Nó kiểm tra sáu trường hợp ở mỗi chiều rộng 1280, 390 và 320 px:

- `historical`: 12 bản ghi tháng 10/2025, năm nhãn ngày/giờ nằm dưới đúng điểm và không chồng nhau; mô tả canvas có giờ điểm cuối.
- `zero`: giữ PM2.5 bằng 0 và đặt nhãn dưới điểm duy nhất; `empty`: không có điểm.
- `missing`, `invalid`: thiếu hoặc sai giờ không bị đổi thành năm 1970.
- `unavailable`: API lịch sử trả 503, giao diện phân biệt với danh sách rỗng.

Cần mã thoát 0 và `.runtime/test-results/trend-times-check.json` có `api: "mock"`, 18 kết quả với `passed: true`. Ba ảnh `trend-times-<width>.png` chỉ chụp trường hợp `historical`. Bài Node kiểm tra bộ đọc timestamp độc lập, không cần Python hoặc Edge. Hai bài không xác nhận dữ liệu SQL thật, độ mới của nguồn, quy tắc nhãn tăng/giảm hoặc trình đọc màn hình; phần công thức ở trên được đối chiếu trực tiếp với mã hiện có.
