# Tìm địa điểm và thử lại danh mục

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Ô **Tìm địa điểm hoặc chức năng…** ở đầu trang tìm trong danh mục địa điểm và các mục có sẵn của ứng dụng. Có thể gõ không dấu, ví dụ `ho chi minh`, `bao cao`, `ban do` hoặc `canh bao`. Đây không phải ô nhập tọa độ hoặc tìm một địa chỉ bất kỳ trên Internet.

## Chọn bằng chuột hoặc bàn phím

| Thao tác | Kết quả |
|---|---|
| Gõ tên rồi bấm một kết quả | Chọn địa điểm hoặc mở chức năng tương ứng |
| Mũi tên xuống/lên | Đổi kết quả đang chọn trong danh sách gợi ý |
| Enter | Mở kết quả đang chọn; nếu chưa dùng mũi tên thì mở kết quả đầu tiên |
| Escape | Đóng gợi ý, giữ focus ở ô tìm kiếm, không chuyển mục |
| Enter khi không có kết quả | Giữ ô tìm kiếm và hiện lời nhắc thử tên khác |

Danh sách hiện tối đa 8 kết quả, gồm nhóm chức năng trước nhóm địa điểm. Gõ tên cụ thể hơn nếu chưa thấy nơi cần tìm. Có thể dùng danh sách **Chọn địa điểm** để xem các địa điểm theo nhóm.

Chọn **Báo cáo** hoặc **Bản đồ** giữ địa điểm hiện tại và đưa focus đến nội dung chính. Chọn địa điểm cũng đưa focus đến nội dung; đọc lại tên nơi đang giám sát trước khi xem số liệu. Chọn **Lịch sử cảnh báo** mở bảng cảnh báo và đưa focus đến nút chuông. Sau khi chọn thành công, ô tìm kiếm được xóa và gợi ý đóng lại.

Trình duyệt nhớ địa điểm đã chọn cho lần tải lại nếu cho phép lưu tại máy. Khi tải danh mục, ứng dụng ưu tiên mã địa điểm đã lưu còn hợp lệ, sau đó mới dùng địa điểm mặc định từ API hoặc mục đầu danh sách. Việc giữ địa điểm không xác nhận có số liệu mới; xem [trạng thái tải dashboard](dashboard-khi-tai-loi.md).

## Khi danh mục chưa tải được

| Trạng thái | Cách xử lý |
|---|---|
| Đang tải danh mục | Danh sách và ô tìm kiếm tạm khóa; chờ kết quả hoặc thông báo lỗi |
| **Tải danh sách địa điểm quá lâu. Hãy thử lại.** | Request danh mục đã vượt 15 giây ở trình duyệt; bấm **Thử lại** cạnh thông báo |
| **Chưa tải được danh sách địa điểm. Hãy thử lại.** | Có thể do HTTP lỗi, JSON không đọc được hoặc danh sách rỗng; dùng cùng nút **Thử lại** |

Không cần tải lại cả trang để thử lại danh mục. Khi lần đầu thất bại, danh sách địa điểm vẫn khóa; ô tìm kiếm có thể dùng các mục chức năng sau khi phần tải còn lại kết thúc. Tên Hà Nội có sẵn trên giao diện ban đầu không chứng minh danh mục API đã tải thành công.

Dùng Tab đến **Thử lại**, rồi Enter. Nếu vẫn lỗi, focus trở về nút để thử tiếp; thành công thì chuyển đến nội dung chính. Nếu đã chuyển focus sang chỗ khác trong lúc chờ, kết quả thử lại không kéo focus về. Phản hồi của request đầu đã bị hủy không được thay địa điểm của lần thử lại thành công.

## Kiểm tra bằng API giả lập

Cần Python đã cài `requirements-dev.txt` và Microsoft Edge. Chạy từ thư mục gốc repo:

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B tests/browser/check_header_search.py
& $python -B tests/browser/check_catalogue_timeout.py
```

Hai bài tự mở server tĩnh trên cổng trống, mock mọi API và chặn HTTPS ra ngoài; không dùng `TEST_BASE_URL`, Flask, SQL Server hay model. Chúng chỉ gửi GET đến API mock. Danh mục lấy từ `locations.json`, số AQI và giờ trong fixture không phải số đo mới.

| Tệp trong `.runtime/test-results/` | Kết quả mong đợi ở 1280, 390 và 320 px |
|---|---|
| `header-search-check.json` | `api: "mock"`; `keyboard_destination_focus`, `pointer_destination_focus`, `place_focus`, `notifications_focus`, `escape_no_results`, `history_location_preserved` đều `true` |
| `catalogue-timeout-check.json` | `api: "mock"`, `clock: "virtual"`; `timeout_unblocks_bootstrap`, `retry_keyboard`, `late_response_ignored`, `focus_preserved`, `no_page_errors` đều `true` |

Cả hai phải kết thúc với mã thoát 0, không lỗi JavaScript và không tràn ngang ở ba chiều rộng. Bài tìm kiếm thử chuột, bàn phím, Quay lại và giữ địa điểm sau tải lại. Bài danh mục thử request treo, HTTP 503, thử lại thành công, phản hồi cũ đến muộn và người dùng đã chuyển focus. Đồng hồ ảo vượt mốc 15 giây, không đo độ trễ API thật.

Đối chiếu [mã tìm kiếm](../static/dashboard.js), [mã chọn địa điểm](../static/locations.js), [bài tìm kiếm](../tests/browser/check_header_search.py) và [bài tải danh mục](../tests/browser/check_catalogue_timeout.py) khi sửa. Kết quả mock không xác nhận SQL, quyền schema, định vị thiết bị, độ mới dữ liệu hay trình đọc màn hình. Xem [cách ghi kết quả của lần chạy](kiem-thu-trinh-duyet.md#đọc-và-ghi-kết-quả); không dùng JSON cũ để kết luận lần mới đã qua.
