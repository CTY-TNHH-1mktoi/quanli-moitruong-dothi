# Đọc trạng thái phân loại Random Forest

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Phần Random Forest trên dashboard dùng [environment_predictor.py](../environment_predictor.py) để phân loại **một bộ dữ liệu đầu vào**. Nó không dự báo AQI của giờ/ngày tiếp theo. Nhãn được học từ ngưỡng minh họa; xem [nguồn và giới hạn mô hình](huong-dan-chi-tiet.md#giới-hạn-của-mô-hình-random-forest). Hướng dẫn này không yêu cầu train lại hoặc tải model.

## Năm đầu vào và ba trạng thái

Mô hình cần đủ năm trường trong `DuLieu` của snapshot. Tên cột đưa vào classifier theo thứ tự cố định:

| Trường ứng dụng | Cột model | Đơn vị đầu vào |
|---|---|---|
| `PM25` | `pm25` | µg/m³ |
| `PM10` | `pm10` | µg/m³ |
| `NhietDo` | `temperature_c` | °C |
| `DoAm` | `humidity_pct` | % |
| `TiengOn` | `noise_db` | dB, tổng hợp khu vực từ NoiseCapture |

`US_AQI` không phải một trong năm đầu vào. Thiếu tiếng ồn vẫn làm RF thiếu dữ liệu dù dashboard đã có AQI, bụi và thời tiết. Không lấy AQI thay PM2.5 hoặc điền tiếng ồn bằng 0 để đủ trường; số 0 thật vẫn là giá trị có thể dùng.

| `DuDoanRF.TrangThai` | Phản hồi và giao diện |
|---|---|
| `ok` | Có `ChatLuongKhongKhi`, `MucTiengOn`; dashboard hiện hai nhãn |
| `thieu_du_lieu` | Có mảng `Thieu` liệt kê trường không chuyển được thành số hữu hạn; dashboard hiện `—` và nhắc chưa đủ 5 chỉ số |
| `loi_mo_hinh` | Luồng cập nhật bắt lỗi nạp/chạy RF; dashboard hiện `—` và thông báo chưa tải được mô hình |

Thiếu trường, `null` hoặc số không hữu hạn được phát hiện trước bước nạp file. Khi đủ đầu vào, `load_model()` đọc `environment_rf.joblib` ở thư mục chứa module, kiểm tra danh sách `features` và sự có mặt của hai classifier `air_quality_model`, `noise_level_model`. Bundle nạp thành công được giữ trong bộ nhớ của tiến trình; thay file không tự làm bundle đang giữ được nạp lại. File thiếu, con trỏ LFS hoặc bundle không khớp có thể làm lần nạp trả `loi_mo_hinh`; thông báo này không chỉ ra riêng nguyên nhân nào. Chỉ dùng model từ nguồn tin cậy vì `joblib.load` đọc đối tượng Python.

## Tách RF khỏi số liệu và US AQI

[Luồng cập nhật](../app.py) vẫn thử lưu dữ liệu nguồn, cảnh báo và `PhanTich` khi RF thiếu đầu vào hoặc gặp lỗi. `PhanTich` phân loại theo `DuLieu.US_AQI` của nguồn, độc lập với nhãn RF. Vì vậy có thể nhận HTTP 200, AQI và tư vấn đã có nhưng RF vẫn hiện `—`. Nếu lưu SQL lỗi, yêu cầu vẫn trả 503; lỗi model không làm SQL thành công thay cho kết quả thật.

Snapshot lưu cả trạng thái RF trong `NguonDL.ChiTiet`. Cache cập nhật có thể trả lại kết quả đó trong 600 giây; đọc dữ liệu không có nghĩa RF vừa chạy lại hoặc model vừa được kiểm tra. Tên nhãn “Tốt” của RF cũng không chứng minh US AQI thuộc cùng mức, dữ liệu tiếng ồn là hiện tại hay nguồn đáp ứng quy chuẩn.

## Kiểm tra khi checkout không có model

Chạy từ gốc repo với Python đã cài `requirements.txt`. Ví dụ dưới đây chỉ kiểm tra nhánh thiếu tiếng ồn và chặn việc nạp bundle; các con số là fixture, không phải số đo hiện tại:

```powershell
$python = '.\.venv\Scripts\python.exe'
@'
from unittest.mock import patch
from environment_predictor import predict_environment
readings = {"PM25": 12, "PM10": 20, "NhietDo": 28, "DoAm": 65, "TiengOn": None}
with patch("environment_predictor.load_model", side_effect=AssertionError("No model")):
    result = predict_environment(readings)
assert result == {"TrangThai": "thieu_du_lieu", "Thieu": ["TiengOn"]}
print(result)
'@ | & $python -B -
```

Mã thoát 0 và kết quả `{'TrangThai': 'thieu_du_lieu', 'Thieu': ['TiengOn']}` xác nhận nhánh này không cần đọc model. Nó không kiểm tra hai classifier, chất lượng nhãn hoặc file `.joblib` thật. Nếu Python nằm ngoài checkout, đổi `$python` theo [hướng dẫn offline](kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục).

Chạy thêm nhóm kết nối và dữ liệu nguồn khi sửa luồng cập nhật:

```powershell
& $python -B -m unittest discover -s tests -p test_database_connections.py -v
& $python -B -m unittest discover -s tests -p test_environment_source.py -v
```

Các bài này thay RF bằng mock, dùng SQL/API giả và kiểm tra lưu/cache hoặc lỗi nguồn; không phải đánh giá RF. Để chẩn đoán file thiếu/con trỏ LFS mà không nạp trọng số, dùng [kiểm tra file trước khi chạy](chan-doan-moi-truong.md#phân-biệt-file-thiếu-và-con-trỏ-lfs). `/api/health` cũng không kiểm tra file hay kết quả RF.
