# Đọc cảnh báo đang hiển thị và lịch sử đã lưu

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Chuông ở đầu trang mở **Lịch sử cảnh báo** của địa điểm đang chọn. Danh sách lấy tối đa tám hàng gần nhất qua `/api/canhbao?limit=8`, theo giờ mới → cũ; khi trùng giờ, ưu tiên mã cảnh báo lớn hơn. Số trên chuông là số hàng vừa tải, không phải tổng cảnh báo trong database, số chưa đọc hoặc số sự cố đang diễn ra. Mở hay đóng chuông không đánh dấu đã đọc và không xóa hàng SQL.

## Phân biệt các danh sách cảnh báo

| Nơi đọc | Phạm vi |
|---|---|
| `CanhBao` trong snapshot `/api/capnhat` | Cảnh báo của lần cập nhật được trả về, có thể từ cache 600 giây; mỗi mục có `LoaiCanhBao`, `MucDo`, `NoiDung` |
| Chuông / `/api/canhbao` | Những hàng cảnh báo đã lưu theo địa điểm; có `Manguon`, `Macanhbao`, `ThoiGian` và có thể thuộc nhiều lần cập nhật |
| Cảnh báo trong báo cáo | Các hàng thuộc kỳ và địa điểm của bản báo cáo đã lưu; mở lại không tự tính từ số mới |

Một lần cập nhật có thể sinh nhiều cảnh báo cho nhiều chỉ số, nên tám hàng không đồng nghĩa tám lần đo hay tám sự cố riêng. Snapshot không còn cảnh báo cũng không làm mất các hàng cảnh báo lịch sử. `ThoiGian` trên hàng cảnh báo là giờ ghi nhận khi cập nhật, không thay cho giờ nguồn của từng chỉ số; tiếng ồn vẫn có thể là dữ liệu lịch sử. Xem [phạm vi NoiseCapture](tieng-on-noisecapture.md) và [giờ hiển thị ở Việt Nam](dashboard-khi-tai-loi.md#đọc-giờ-cập-nhật-cảnh-báo-và-xu-hướng).

| Trong chuông | Ý nghĩa |
|---|---|
| **Đang tải lịch sử cảnh báo…** | Chưa có kết quả; số trên chuông bị ẩn |
| **Chưa có cảnh báo đã lưu** | API trả danh sách rỗng hợp lệ cho địa điểm; không chứng minh nguồn đầy đủ hoặc môi trường an toàn |
| Có các hàng cảnh báo | Số trên chuông đếm danh sách đã nhận; cần đọc giờ của từng hàng |
| **Không tải được lịch sử cảnh báo** | Request lỗi hoặc phản hồi sai cấu trúc; không được đọc như danh sách rỗng |

Nếu không tải được lịch sử cảnh báo, chọn **Thử lại** ngay trong bảng cảnh báo để đọc lại lịch sử đã lưu của địa điểm đang chọn. Trong lúc tải, số trên chuông được ẩn. **Cập nhật dữ liệu** tải lại cả số liệu và lịch sử; thao tác này có thể thu thập/lưu số đo, xem [phạm vi ghi SQL của các API](api-hien-co.md#địa-điểm-và-dữ-liệu-trả-về).

## Ngưỡng đang dùng trong mã

[Hàm `build_alerts`](../app.py) dùng các ngưỡng vận hành sau, không phải phép đánh giá tuân thủ quy chuẩn:

| Chỉ số đầu vào | Đơn vị ghi trong cảnh báo | Trung bình | Cao |
|---|---|---|---|
| `PM25` | µg/m³ | Từ 35.5 đến dưới 55.5 | Từ 55.5 |
| `PM10` | µg/m³ | Từ 100 đến dưới 154 | Từ 154 |
| `NhietDo` | °C | Từ 35 đến dưới 38 | Từ 38 |
| `DoAm` | % | Từ 85 đến dưới 95 | Từ 95 |
| `TiengOn` | dB | Từ 70 đến dưới 85 | Từ 85 |

Đúng bằng ngưỡng đã sinh cảnh báo, dù câu `NoiDung` hiện dùng chữ “vượt”. Giá trị `None` được bỏ qua, không thay bằng 0; dưới ngưỡng trung bình thì không sinh cảnh báo cho chỉ số đó. Hàm này nhận dữ liệu đã được luồng nguồn kiểm tra, không tự kiểm tra kiểu/đơn vị của mọi đầu vào.

`PhanTich.KetQua` trên thẻ AQI dùng **US AQI từ nguồn**, còn [nhãn Random Forest](phan-loai-random-forest.md) dùng model riêng. Cảnh báo PM2.5 không được tính từ nhãn RF hoặc màu AQI. Vì vậy fixture có `US_AQI=45` và `PM25=55.5` có thể vừa được phân tích “Tốt” theo AQI vừa có cảnh báo PM2.5 “Cao”; không lấy nhãn ở một phần để xóa kết quả của phần khác.

## Kiểm tra không gọi SQL hoặc nguồn thật

Ví dụ dưới đây chỉ gọi hai hàm tính toán với số giả định; không tạo request cập nhật, lưu cảnh báo hay nạp model. Chạy từ gốc repo bằng Python đã cài `requirements.txt`:

```powershell
$python = '.\.venv\Scripts\python.exe'
@'
from app import build_alerts, build_analysis
readings = dict.fromkeys(("PM25", "PM10", "NhietDo", "DoAm", "TiengOn"))
readings.update(PM25=55.5, US_AQI=45)
alerts = build_alerts(readings)
assert len(alerts) == 1 and alerts[0][:2] == ("PM2.5", "Cao")
print(alerts)
print(build_analysis(readings)[0])
'@ | & $python -B -X utf8 -
```

Cần mã thoát 0, đúng một cảnh báo PM2.5 mức **Cao** và nhãn phân tích **Tốt**. Đây chỉ là kiểm tra fixture tại ngưỡng, không xác minh dữ liệu nguồn, tính đúng của US AQI hoặc chất lượng mô hình. Để kiểm tra bộ lọc địa điểm và lỗi tải chuông, chạy `test_monitoring_api.py`, `test_locations.py` theo [hướng dẫn offline](kiem-thu-offline.md#chọn-nhóm-theo-phần-sửa), và `check_dashboard_timeout.py` theo [hướng dẫn dashboard](dashboard-khi-tai-loi.md#kiểm-tra-bằng-api-giả-lập). Các bài dùng SQL/API giả; kiểm tra trình duyệt cần thêm Playwright và Microsoft Edge.
