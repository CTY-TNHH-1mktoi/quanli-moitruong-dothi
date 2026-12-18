# Đọc lớp màu AQI và thử lại khi tải lỗi

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Chọn địa điểm rồi mở **Bản đồ chất lượng không khí**. Lớp màu biểu diễn **US AQI** nội suy từ các điểm mô hình Open-Meteo/CAMS Global, không phải số đo trực tiếp tại điểm bấm. Vùng trong suốt có thể thiếu dữ liệu; không đọc vùng đó thành AQI bằng 0 hoặc không khí tốt.

Sau khi kéo hoặc phóng to, bạn có thể sang mục khác rồi quay lại vùng đang xem. Chọn **Về địa điểm đã chọn** để lấy lại khung ban đầu. Khi đổi địa điểm, bản đồ tự chuyển đến địa điểm mới.

## Đọc trạng thái lớp màu

| Trạng thái | Ý nghĩa và cách xử lý |
|---|---|
| **Nguồn lúc … (giờ Việt Nam)** | Đọc kèm nguồn, độ phân giải mô hình và khoảng lấy mẫu; giờ nguồn khác giờ tải trang |
| **Lưới AQI không đúng định dạng** hoặc **Dữ liệu bản đồ không đúng địa điểm đang chọn** | Phản hồi bị từ chối trước khi thay lớp màu; dùng nút tải lại lớp AQI |
| **Lớp màu đang hiển thị là dữ liệu đã tải trước đó.** | Lượt tải mới lỗi nhưng còn lớp đã nhận; màu trên bản đồ chưa phải kết quả của lần thử vừa rồi |
| **Chưa có dữ liệu AQI phủ vùng đang xem** | Phản hồi hợp lệ nhưng không có điểm AQI; lớp cũ được xóa, không giữ màu cũ như dữ liệu mới |
| Cảnh báo chưa tải đủ dữ liệu, có vùng trong suốt | Chỉ một phần lưới có AQI; vẫn có thể tải lại, không điền số vào ô thiếu |
| **Nguồn lúc chưa rõ thời gian** | Giờ thiếu hoặc không đọc được; không tự lấy giờ tải trang thay cho giờ nguồn |

Lỗi ngay lần tải đầu không có lớp cũ để giữ. Nếu đã nhận phản hồi rỗng hợp lệ rồi lượt sau lỗi, giao diện cũng không nhắc đang giữ lớp đã tải. JSON không đọc được và HTTP 200 có lưới sai cấu trúc đều có thể dẫn đến lỗi định dạng; HTTP thành công chưa xác nhận có lớp màu dùng được.

Timestamp có `Z` hoặc offset được đổi sang giờ Việt Nam; timestamp không có offset được hiểu là giờ Việt Nam. Ngày không tồn tại hoặc giờ `24:00` không được tự chuyển sang ngày khác. Giờ đọc được vẫn có thể là dữ liệu cũ. Khi bấm bản đồ, popup chỉ trả giá trị nội suy nếu có đủ các điểm cần dùng; thiếu điểm thì báo chưa có dữ liệu tại đó.

## Khi đối chiếu phản hồi API

Giao diện kiểm tra các điều kiện sau trước khi thay lớp màu và dữ liệu popup:

| Trường | Điều kiện |
|---|---|
| `ViDo`, `KinhDo`, `BuocLuoiDo` | Hai trục tăng đều theo bước dương hữu hạn, tọa độ nằm trong phạm vi địa lý; trục có dữ liệu cần ít nhất hai điểm |
| `AQI` | Số hàng/cột khớp hai trục; ô là `null` hoặc số hữu hạn không âm. Chuỗi số và boolean bị từ chối; số 0 được giữ |
| `SoDiem` | Số nguyên không âm, đúng bằng số ô AQI khác `null` |
| `Nguon`, `DoPhanGiaiMoHinhKm`, `CanhBao` | Nguồn là chuỗi không rỗng, độ phân giải là số dương hữu hạn; cảnh báo nếu có phải là chuỗi |
| `DiaDiem.MaDiaDiem` | Khớp địa điểm đang chọn |

Lưới rỗng hợp lệ có `ViDo: []`, `KinhDo: []`, `AQI: []`, `SoDiem: 0`; khác lưới có kích thước sai. Lưới đủ kích thước nhưng mọi ô đều `null` cũng có `SoDiem: 0`. Giao diện không biến PM2.5 thành AQI để lấp ô thiếu.

Route `GET /api/bando/khongkhi` có thể đọc/ghi cache SQL và gọi nguồn bên ngoài. Không gọi route trên database đang sử dụng để thay cho kiểm tra mock. Mã lỗi 400/502/503 và tham số vùng xem nằm trong [hướng dẫn API](api-hien-co.md); điều kiện dùng lại cache nằm trong [hướng dẫn dữ liệu nguồn](kiem-thu-du-lieu-nguon.md).

## Kiểm tra bằng dữ liệu giả lập

Chạy từ thư mục gốc repo:

```powershell
node tests/test_air_overlay.cjs
node tests/test_air_grid.cjs
.\.venv\Scripts\python.exe -B tests/browser/check_air_map_payloads.py
```

Hai bài Node chỉ đọc mã JavaScript và fixture, không cần Python, SQL hoặc mạng. Bài Edge cần `requirements-dev.txt` và Microsoft Edge; tự mở server tĩnh trên cổng trống, mock mọi API, chặn HTTPS ngoài và chỉ gửi GET đến API mock. Không dùng `TEST_BASE_URL`, Flask hoặc model. Nền bản đồ thật bị chặn; bài này kiểm tra lớp canvas AQI, không xác nhận tile bản đồ hoặc nguồn thật hoạt động.

Mã thoát cần là 0. File `.runtime/test-results/air-map-payloads-check.json` có `api: "mock"` và kết quả cho 1280, 390, 320 px:

| Mục kết quả | Đã kiểm tra |
|---|---|
| `invalid_grids` | Số biến thể lưới lỗi đã bị từ chối; không gồm lượt JSON hỏng và sai địa điểm chạy riêng |
| `previous_layer_preserved`, `retry_recovers` | `true`: lưới lỗi giữ nguyên lớp đã nhận, thử lại với fixture hợp lệ khôi phục được |
| `broken_json_and_wrong_place` | `true`: JSON hỏng hoặc sai địa điểm không thay lớp cũ |
| `null_cells_and_zero` | `true`: ô thiếu trong suốt, AQI bằng 0 vẫn được vẽ; giờ nguồn sai không thành `Invalid Date` |
| `empty_coverage` | `true`: lưới rỗng xóa lớp cũ, lượt lỗi tiếp theo không báo giữ lớp cũ |
| `no_page_errors` | `true`: không có lỗi JavaScript của trang |

Ảnh `air-map-payloads-<width>.png` nằm cùng thư mục, chụp lớp thiếu một phần trước lượt lưới rỗng. Các giờ/AQI trong fixture là dữ liệu kiểm thử cố định. Xem [cách ghi kết quả của lần chạy](kiem-thu-trinh-duyet.md#đọc-và-ghi-kết-quả); bài `check_air_map.py` dùng nguồn thật có phạm vi khác bài mock này.
