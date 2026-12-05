# Kiểm tra dữ liệu dự báo cho Xanh Non

Luồng chat đọc dự báo bằng `chat_air_data.py` và `chat_weather_data.py`, tách khỏi lần cập nhật bảng giám sát. Những lần đọc này không ghi bản ghi giám sát mới.

- Khoảng giờ dùng múi giờ Việt Nam. “Sáng ngày kia” và “ngày kia vào buổi sáng” cùng chọn 05:00 đến trước 12:00; giờ cụ thể ưu tiên hơn tên buổi. Câu nối tiếp giữ địa điểm từ câu hỏi của người dùng, không lấy số trong câu trả lời cũ làm dữ liệu nguồn.
- Mỗi giờ trong khoảng hỏi phải có đúng một mẫu ở đầu giờ. Thiếu giờ, trùng giờ hoặc lệch phút/giây/phần giây thì không tóm tắt khoảng đó thành dự báo đầy đủ. Timestamp có offset được đối chiếu theo cùng thời điểm; mẫu đảo thứ tự được sắp lại, không đổi giá trị.
- Nguồn không khí phải có đơn vị `USAQI` cho `us_aqi` và `μg/m³` (hoặc ký tự tương đương `µg/m³`) cho PM2.5/PM10 ở cả `current_units` và `hourly_units`. Đây là các nhãn trong [SDK Open-Meteo](https://github.com/open-meteo/sdk/blob/main/swift/Sources/OpenMeteoSdk/Unit.swift), được đối chiếu ngày 05/12/2026. Xem thêm [cấu trúc JSON của nguồn](https://open-meteo.com/en/docs/air-quality-api). Payload thiếu/sai đơn vị hoặc mảng không khớp không được lưu vào cache chat.
- Số 0 hợp lệ được giữ nguyên. PM thiếu vẫn là `null`, không dùng PM suy ra AQI. Nhiệt độ có thể âm; độ ẩm tương đối chỉ hợp lệ từ 0 đến 100%. Độ ẩm ngoài khoảng được báo thiếu và bỏ khỏi chứng cứ gửi mô hình; snapshot nguồn không bị sửa.

Các test mới nằm ở `test_chat_forecast_grid.py`, `test_chat_air_source.py`, `test_chat_forecast_periods.py` và `test_chat_humidity_context.py` trong `tests/`. Chạy từng file bằng `python -m unittest discover -s tests -p <tên-file>`, rồi chạy các bài hồi quy dữ liệu không khí, thời tiết, ngữ cảnh và giờ nguồn liên quan.

Các trường hợp kiểm thử dùng dữ liệu giả lập, SQL/API mock và kiểm tra JSON/SSE qua Flask test client; không chứng minh chất lượng câu trả lời sinh bằng model thật, khả năng truy cập API ngoài hay kết nối SQL Server thật. Không cần khởi động ứng dụng, worker thu thập hoặc trainer để chạy các trường hợp này.
