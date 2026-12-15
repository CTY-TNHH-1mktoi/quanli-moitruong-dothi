# Xuất CSV và in báo cáo đang mở

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Trong mục **Báo cáo**, mở đúng mã và địa điểm trước khi chọn **Tải dữ liệu CSV** hoặc **In / Lưu PDF**. Đổi kỳ trong ô chọn chưa tạo lại nội dung; file vẫn thuộc bản đang mở cho đến khi tạo hoặc mở thành công một bản khác. Nếu mở bản mới lỗi, nội dung cũ còn trên màn hình và vẫn là nguồn xuất file.

## CSV gồm những gì

File có tên `bao-cao-<mã địa điểm>-<mã báo cáo>.csv`. Trình duyệt dựng file từ `DuLieu` và `CanhBao` trong báo cáo đã mở, không gọi API xuất riêng hoặc lấy số liệu mới. Mỗi phần tử `DuLieu` thành một dòng theo thứ tự đã lưu; số dòng dữ liệu không phải số báo cáo đang hiện trong lịch sử.

| Nhóm cột | Nội dung |
|---|---|
| Nhận diện | Mã báo cáo, mã/tên địa điểm và tọa độ tham chiếu của địa điểm; không phải tọa độ thiết bị |
| Kỳ và bản ghi | Kỳ bắt đầu/kết thúc, mã bản ghi, tên nguồn và thời gian bản ghi |
| Chỉ số | PM2.5, PM10, nhiệt độ, độ ẩm, tiếng ồn tổng hợp; đơn vị nằm trong tiêu đề cột |
| Cảnh báo | Tổng số cảnh báo và số mức Cao gắn cùng `Manguon` trong bản báo cáo |

Có **17 cột**, không có cột US AQI, trung bình, đề xuất hoặc nội dung đầy đủ từng cảnh báo. Không tính lại số cảnh báo từ các chỉ số khi xuất. Muốn đọc thống kê và căn cứ, xem [nội dung báo cáo](thong-ke-bao-cao.md) hoặc bản in.

Giá trị thiếu thành ô rỗng, số 0 vẫn là `0`, số dùng dấu chấm thập phân. Timestamp giữ nguyên chuỗi đã lưu, kể cả offset; khác giờ Việt Nam đang hiển thị. Xem [đối chiếu giờ với CSV](lich-su-bao-cao.md#đọc-giờ-báo-cáo-và-đối-chiếu-csv).

File dùng UTF-8 có BOM, dấu phẩy phân cột và CRLF giữa các dòng. Mọi ô được bọc bằng dấu nháy kép; nháy kép bên trong được nhân đôi. Tên nguồn có dấu phẩy hoặc xuống dòng vẫn nằm trong một ô khi đọc bằng bộ phân tích CSV. Nếu Excel mở thành một cột, dùng chức năng nhập CSV và chọn UTF-8 cùng dấu phân cách phẩy.

Với ô chuỗi bắt đầu bằng `=`, `+`, `@`, `-`, tab hoặc carriage return, mã xuất thêm dấu nháy đơn ở đầu để tránh đọc trực tiếp như công thức. Đây là thay đổi có chủ đích của chuỗi xuất; chẳng hạn tên nguồn `=1+1` thành `'=1+1`. Số nhiệt độ âm dạng số vẫn giữ dấu âm, không bị thêm nháy đơn. Không bỏ dấu này chỉ để làm chuỗi xuất giống chuỗi nguồn.

## Nút xuất bị khóa và bản in

CSV bị khóa khi chưa có báo cáo, đang tải hoặc `TongQuan.SoBanGhi` bằng 0. Bản rỗng vẫn có thể in ghi chú **Chưa có dữ liệu**; nút in chỉ cần bản đang mở và không bận. Tạo báo cáo mới để mở khóa CSV sẽ ghi thêm một bản lưu, không phải cách sửa dữ liệu thiếu.

**In / Lưu PDF** gọi hộp thoại in của trình duyệt. Chọn máy in hoặc đích lưu PDF tại đó; ứng dụng không tạo file PDF trên server. Bố cục in chỉ hiện phần báo cáo đang mở, ẩn thanh công cụ/lịch sử, menu và chat; bảng bỏ vùng cuộn và lặp tiêu đề khi sang trang. Kiểm tra xem trước, khổ giấy và ngắt trang trước khi lưu hoặc in. Đây không phải bản sao đầy đủ dữ liệu CSV hay bản sao lưu database.

## Kiểm tra bằng API giả lập

Chạy từ gốc repo với Python có `requirements-dev.txt` và Microsoft Edge:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_report_focus.py
.\.venv\Scripts\python.exe -B tests/browser/check_report_times.py
```

Hai bài tự mở server tĩnh ở cổng trống, mock mọi API và chặn HTTPS ngoài. Bài focus có POST đến API mock để thử tạo báo cáo; không ghi SQL. Nó tải CSV sau khi mở một bản khác lỗi và kiểm tra tên/nội dung vẫn thuộc mã cũ ở 1280/390/320 px. Bài giờ tải CSV trong ba múi giờ và kiểm tra timestamp gốc không bị đổi.

Cần mã thoát 0, các trường kết quả của `report-focus-check.json` và `report-times-check.json` đều đạt theo [bảng kiểm tra trình duyệt](kiem-thu-trinh-duyet.md). Các file tải xuống ở thư mục tạm của Playwright. Hai bài không mở Excel, hộp thoại in, máy in thật hoặc kiểm tra toàn bộ quy tắc nháy kép/công thức. Quy tắc định dạng được đối chiếu từ [static/reports.js](../static/reports.js); bố cục in nằm trong [static/style.css](../static/style.css) và [static/dashboard.css](../static/dashboard.css).
