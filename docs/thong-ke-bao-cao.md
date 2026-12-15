# Đọc thống kê trong báo cáo

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Chọn địa điểm, vào **Báo cáo**, chọn kỳ 24 giờ, 7 ngày hoặc 30 ngày rồi bấm **Tạo & lưu báo cáo**. Backend tổng hợp các bản ghi SQL đã lưu của địa điểm đó, không gọi nguồn môi trường để lấp đầy kỳ báo cáo. Mở lại một mã báo cáo giữ nguyên nội dung đã lưu. Xem [lịch sử và xử lý lỗi lưu](lich-su-bao-cao.md) trước khi tạo lại sau mất phản hồi.

## Kỳ báo cáo và mức độ đầy đủ

Kỳ là khoảng lùi 1/7/30 ngày từ lúc backend bắt đầu tạo báo cáo, không phải ngày/tuần/tháng lịch. Truy vấn gồm cả hai đầu `TuNgay ≤ ThoiGian ≤ DenNgay`. Hai báo cáo tạo ở thời điểm khác nhau có thể chồng kỳ; không cộng tổng của chúng như hai kỳ độc lập.

Backend lấy mốc bằng `datetime.now()` trên máy chạy Python, không gắn offset vào mốc này. Đối chiếu giờ máy chủ khi triển khai; cách giao diện hiểu timestamp không offset và hiển thị giờ Việt Nam nằm trong [hướng dẫn giờ báo cáo](lich-su-bao-cao.md#đọc-giờ-báo-cáo-và-đối-chiếu-csv).

`TongQuan.ThoiGianDau` và `ThoiGianCuoi` là hai bản ghi thực tế đầu/cuối, có thể chỉ phủ một phần nhỏ của kỳ. `SoBanGhi` là số hàng đã lưu, không phải số giờ có dữ liệu, số lần đo độc lập hoặc phần trăm bao phủ. Khoảng không có bản ghi không được nội suy; bản ghi lặp nguồn/giá trị vẫn được tính theo từng hàng.

## Trung bình, thay đổi và nhóm thời gian

| Thống kê | Cách tính |
|---|---|
| `ChiSo[].TrungBinh` | Trung bình số học của các giá trị hợp lệ, mỗi bản ghi có trọng số như nhau, làm tròn hai chữ số thập phân |
| `ChiSo[].GanNhat` | Giá trị hợp lệ cuối theo thứ tự thời gian rồi mã bản ghi; có thể cũ hơn bản ghi cuối kỳ nếu bản cuối thiếu chỉ số này |
| `ChiSo[].ThayDoi` | Giá trị hợp lệ cuối trừ đầu, cùng đơn vị chỉ số; không phải phần trăm hoặc tốc độ thay đổi. Cần ít nhất hai giá trị |
| `XuHuong` | Kỳ 24 giờ nhóm theo giờ; kỳ 7/30 ngày nhóm theo ngày. Chỉ có nhóm chứa bản ghi, không tự thêm giờ/ngày trống |
| `XuHuong[].TrungBinhPM25` | Tính từ PM2.5 hợp lệ của riêng nhóm; `SoBanGhiPM25` có thể nhỏ hơn `SoBanGhi` của nhóm |

Ví dụ giả định có PM2.5 lần lượt 0, 60 và 60 µg/m³ ở ba thời điểm cách nhau không đều: trung bình là 40 µg/m³. Công thức không dùng độ dài các khoảng giữa ba lần lưu để tính trọng số. Không lấy trung bình các nhóm giờ/ngày làm trung bình toàn kỳ khi số bản ghi mỗi nhóm khác nhau.

Tiếng ồn có `LoaiDuLieu: "tong_hop_khu_vuc"`, không tính `TrungBinh` hoặc `ThayDoi` trong báo cáo. Min/max/gần nhất vẫn là các giá trị tổng hợp khu vực đã lưu, có thể cùng lặp một bộ dữ liệu lịch sử. Xem [phạm vi NoiseCapture](tieng-on-noisecapture.md). Quy tắc chỉ số thiếu và mẫu số hợp lệ nằm trong [hướng dẫn số bản ghi](lich-su-bao-cao.md#đọc-số-bản-ghi-hợp-lệ-và-thiếu).

## Phân biệt hai tỷ lệ cảnh báo

| Trường | Tử số và mẫu số |
|---|---|
| `ChiSo[].TyLeNguongLuuY` | Số giá trị **đạt hoặc vượt** `NguongLuuY` chia số giá trị hợp lệ của riêng chỉ số, nhân 100, làm tròn một chữ số |
| `TongQuan.TyLeBanGhiCoCanhBao` | Số mã bản ghi có ít nhất một cảnh báo đã lưu chia tổng bản ghi trong kỳ, nhân 100, làm tròn một chữ số |
| `TongQuan.SoCanhBao` | Số cảnh báo đã lưu gắn với các bản ghi trong kỳ; một bản ghi có thể có nhiều loại cảnh báo |

Ví dụ giả định có hai bản ghi, PM2.5 là 10 và 50 µg/m³; bản thứ hai có hai cảnh báo thuộc hai loại. Trung bình PM2.5 là 30, tỷ lệ đạt ngưỡng PM2.5 là 50%, tổng cảnh báo là 2 nhưng chỉ 1/2 bản ghi có cảnh báo, tức 50%. Không lấy 2 cảnh báo chia 2 bản ghi để kết luận tất cả bản ghi đều có cảnh báo.

Ngưỡng trong báo cáo dùng phép so sánh `>=`, kể cả các trường tên `VuotNguongLuuY`/`VuotNguongCao`: PM2.5 đúng 35,5 đã tính vào ngưỡng lưu ý. Đây là [ngưỡng vận hành của ứng dụng](canh-bao.md#ngưỡng-đang-dùng-trong-mã), không dùng thống kê này để kết luận vi phạm quy chuẩn. Tỷ lệ tính từ giá trị và số cảnh báo đã lưu có thể khác nhau; báo cáo không tạo lại cảnh báo từ các giá trị đó khi mở.

`TongQuan.MucUuTien` dựa trên cảnh báo đã lưu: **Cao** nếu có cảnh báo mức Cao, **Theo dõi** nếu có cảnh báo khác, **Theo dõi định kỳ** nếu có bản ghi mà không có cảnh báo. Không có bản ghi thì là **Chưa có dữ liệu** và tỷ lệ là `null`. Các nhãn này không xác nhận an toàn hoặc sự cố thực tế; đọc cả chỉ số thiếu, ghi chú và căn cứ trong từng đề xuất.

## Kiểm tra bằng dữ liệu giả lập

Chạy từ gốc repo với Python đã cài `requirements.txt`:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_environment_reports.py -v
```

Trong [bài báo cáo](../tests/test_environment_reports.py), `ReportAnalysisTests` kiểm tra trung bình/thay đổi, hai mẫu số cảnh báo, nhóm giờ/ngày, dữ liệu thiếu và không lấy trung bình số học tiếng ồn. Nhóm route dùng repository giả; nhóm bản lưu dùng kết nối/hàng SQL giả. Cần `OK`, mã thoát 0; ghi riêng số lỗi/skip. Không chạy migration, gọi nguồn, nạp model hoặc ghi SQL thật.

Các ví dụ số ở trên là dữ liệu minh họa. Kỳ lùi, điều kiện biên truy vấn và mức ưu tiên được đối chiếu từ [environment_reports.py](../environment_reports.py); bài mock không xác nhận đồng hồ máy chủ, quyền SQL hay đủ dữ liệu trong kỳ triển khai.
