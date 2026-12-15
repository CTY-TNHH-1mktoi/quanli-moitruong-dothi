# Tìm địa điểm và thử lại danh mục

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Ô **Tìm địa điểm hoặc chức năng…** ở đầu trang tìm trong danh mục địa điểm và các mục có sẵn của ứng dụng. Có thể gõ không dấu, ví dụ `ho chi minh`, `bao cao`, `ban do` hoặc `canh bao`. Đây không phải ô nhập tọa độ hoặc tìm một địa chỉ bất kỳ trên Internet.

Muốn chọn theo vị trí thiết bị, dùng [nút định vị gần nhất](dinh-vi-gan-nhat.md). Hướng dẫn giải thích quyền vị trí, khoảng cách trong danh mục và cách thử bằng tọa độ giả mà không mở ứng dụng thật.

## Chọn bằng chuột hoặc bàn phím

| Thao tác | Kết quả |
|---|---|
| Gõ tên rồi bấm một kết quả | Chọn địa điểm hoặc mở chức năng tương ứng |
| Mũi tên xuống/lên | Đổi kết quả đang chọn, bỏ qua địa điểm đang tạm khóa |
| Enter | Mở kết quả đang chọn; nếu chưa dùng mũi tên thì mở kết quả đầu tiên có thể chọn |
| Escape | Đóng gợi ý, giữ focus ở ô tìm kiếm, không chuyển mục |
| Enter khi không có kết quả | Giữ ô tìm kiếm và hiện lời nhắc thử tên khác |

Danh sách hiện tối đa 8 kết quả, gồm nhóm chức năng trước nhóm địa điểm. Gõ tên cụ thể hơn nếu chưa thấy nơi cần tìm. Có thể dùng danh sách **Chọn địa điểm** để xem các địa điểm theo nhóm.

Chọn **Báo cáo** hoặc **Bản đồ** giữ địa điểm hiện tại và đưa focus đến nội dung chính. Chọn địa điểm cũng đưa focus đến nội dung; đọc lại tên nơi đang giám sát trước khi xem số liệu. Chọn **Lịch sử cảnh báo** mở bảng cảnh báo và đưa focus đến nút chuông. Sau khi chọn thành công, ô tìm kiếm được xóa và gợi ý đóng lại.

Trình duyệt nhớ địa điểm đã chọn cho lần tải lại nếu cho phép lưu tại máy. Khi URL không chỉ định địa điểm hợp lệ, ứng dụng ưu tiên mã địa điểm đã lưu còn hợp lệ, sau đó mới dùng địa điểm mặc định từ API hoặc mục đầu danh sách. Việc giữ địa điểm không xác nhận có số liệu mới; xem [trạng thái tải dashboard](dashboard-khi-tai-loi.md).

URL có `?location=tphcm#reports` mở báo cáo của TP.HCM. Mã hợp lệ trong URL được ưu tiên trước lựa chọn đã lưu; mã lạ dùng lại lựa chọn đã lưu hoặc địa điểm mặc định. Chọn địa điểm cập nhật URL hiện tại, giữ các tham số khác và mục đang xem, không thêm bước Quay lại. Các liên kết mở bằng Ctrl+bấm giữ địa điểm trong URL dù bộ nhớ trình duyệt bị chặn hoặc tab khác vừa đổi lựa chọn. Quay lại/Tiến giữa các mục vẫn giữ địa điểm hiện tại.

Bài `python -B tests/browser/check_location_urls.py` kiểm tra URL, tải lại, hai tab mở bằng Ctrl+bấm, bộ nhớ bị chặn và lịch sử điều hướng ở 1280/390/320 px bằng Edge/API mock. Kết quả nằm trong `.runtime/test-results/location-urls-check.json`; không dùng SQL/model hoặc định vị thật.

## Khi danh mục chưa tải được

| Trạng thái | Cách xử lý |
|---|---|
| Đang tải danh mục | Danh sách địa điểm tạm khóa; ô tìm kiếm vẫn mở được các mục chức năng |
| **Tải danh sách địa điểm quá lâu. Hãy thử lại.** | Request danh mục đã vượt 15 giây ở trình duyệt; bấm **Thử lại** cạnh thông báo |
| **Chưa tải được danh sách địa điểm. Hãy thử lại.** | Có thể do HTTP lỗi, JSON không đọc được hoặc danh sách rỗng; dùng cùng nút **Thử lại** |

Không cần tải lại cả trang để thử lại danh mục. Khi lần đầu thất bại, danh sách địa điểm vẫn khóa; ô tìm kiếm luôn dùng được các mục chức năng. Tên Hà Nội có sẵn trên giao diện ban đầu không chứng minh danh mục API đã tải thành công.

Khi đang đọc hoặc lưu báo cáo, vẫn có thể tìm và mở chức năng khác. Kết quả địa điểm hiện **Chờ xử lý xong để đổi địa điểm** và chưa cho chọn bằng chuột hoặc bàn phím. Khi yêu cầu kết thúc, gợi ý đang mở tự cập nhật để cho chọn lại; không cần gõ lại tên.

Kết quả đã chọn bằng mũi tên được giữ khi danh mục hoặc báo cáo tải xong, nếu mục đó vẫn chọn được. Enter mở đúng mục đang tô sáng. Đổi nội dung tìm kiếm hoặc địa điểm đang chọn bị khóa sẽ xóa lựa chọn cũ.

Dùng Tab đến **Thử lại**, rồi Enter. Nếu vẫn lỗi, focus trở về nút để thử tiếp; thành công thì chuyển đến nội dung chính. Nếu đã chuyển focus sang chỗ khác trong lúc chờ, kết quả thử lại không kéo focus về. Phản hồi của request đầu đã bị hủy không được thay địa điểm của lần thử lại thành công.

### HTTP 200 nhưng danh mục không hợp lệ

Giao diện từ chối cả danh mục nếu `DiaDiem` không phải mảng có phần tử, có mã địa điểm trùng hoặc một mục không hợp lệ. Mỗi mục cần `MaDiaDiem`, `Ten`, `Nhom`, `TenKhuVucTiengOn` là chuỗi không rỗng; `ViDo`/`KinhDo` là số hữu hạn trong khoảng −90…90/−180…180. Tọa độ dạng chuỗi số hoặc boolean không được tự ép thành số.

Khi lần tải đầu nhận danh mục lỗi, danh sách chọn và nút định vị vẫn khóa; tên Hà Nội ban đầu chưa phải kết quả danh mục đã nhận. Ô tìm kiếm vẫn mở được chức năng như **Báo cáo**, trạng thái đang tải của nội dung/báo cáo được kết thúc để trang không mắc kẹt. **Thử lại** thành công mới nạp danh mục, khôi phục chọn/tìm địa điểm và giữ lựa chọn cho lần tải lại sau.

Với danh sách gợi ý có cả chức năng và địa điểm đang khóa, Mũi tên lên/xuống chỉ đi qua mục chọn được. Khi yêu cầu báo cáo kết thúc, kết quả địa điểm đang mở được bật lại; không cần đóng gợi ý rồi gõ lại.

## Kiểm tra bằng API giả lập

Cần Python đã cài `requirements-dev.txt` và Microsoft Edge. Chạy từ thư mục gốc repo:

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B tests/browser/check_header_search.py
& $python -B tests/browser/check_catalogue_timeout.py
& $python -B tests/browser/check_search_loading.py
& $python -B tests/browser/check_catalogue_payloads.py
```

Bốn bài tự mở server tĩnh trên cổng trống, mock mọi API và chặn HTTPS ra ngoài; không dùng `TEST_BASE_URL`, Flask, SQL Server hay model. Chúng chỉ gửi GET đến API mock. Danh mục lấy từ `locations.json`, số AQI và giờ trong fixture không phải số đo mới.

| Tệp trong `.runtime/test-results/` | Kết quả mong đợi ở 1280, 390 và 320 px |
|---|---|
| `header-search-check.json` | `api: "mock"`; `keyboard_destination_focus`, `pointer_destination_focus`, `place_focus`, `notifications_focus`, `escape_no_results`, `history_location_preserved` đều `true` |
| `catalogue-timeout-check.json` | `api: "mock"`, `clock: "virtual"`; `timeout_unblocks_bootstrap`, `retry_keyboard`, `late_response_ignored`, `focus_preserved`, `no_page_errors` đều `true` |
| `search-loading-check.json` | `api: "mock"`; `pending_catalogue_navigation`, `pending_reports_navigation`, `places_locked_until_ready`, `open_result_updates`, `mixed_results_skip_locked_places`, `no_page_errors` đều `true` |
| `catalogue-payloads-check.json` | `api: "mock"`, `invalid_catalogues: 32`; `bootstrap_and_function_search`, `retry_and_place_search`, `selection_persisted`, `no_page_errors` đều `true` |

Cả bốn phải kết thúc với mã thoát 0, không lỗi JavaScript và không tràn ngang ở ba chiều rộng. Bài tìm kiếm thử chuột, bàn phím, Quay lại và giữ địa điểm sau tải lại. Bài timeout danh mục thử request treo, HTTP 503, thử lại thành công, phản hồi cũ đến muộn và người dùng đã chuyển focus. Bài tìm kiếm khi đang tải giữ phản hồi danh mục/báo cáo để kiểm tra điều hướng và khóa đổi địa điểm; có ảnh `search-loading-<width>.png` lúc địa điểm còn khóa. Bài payload thử 32 danh mục lỗi ở mỗi chiều rộng rồi khôi phục, tìm/chọn địa điểm và tải lại trang; không tự chụp ảnh. Đồng hồ ảo của bài timeout vượt mốc 15 giây, không đo độ trễ API thật.

Bài bổ sung `python -B tests/browser/check_search_selection.py` giữ hai phản hồi danh mục/báo cáo để kiểm tra lựa chọn bàn phím không bị mất khi kết quả cập nhật. Bài cũng kiểm tra Enter mở đúng mục, đổi truy vấn xóa lựa chọn và không giữ địa điểm vừa bị khóa. Cùng môi trường Edge/server tĩnh, API mock và ba chiều rộng ở trên; kết quả nằm trong `.runtime/test-results/search-selection-check.json`.

Đối chiếu [mã tìm kiếm](../static/dashboard.js), [mã chọn địa điểm](../static/locations.js), [bài tìm kiếm](../tests/browser/check_header_search.py) và [bài tải danh mục](../tests/browser/check_catalogue_timeout.py) khi sửa. Kết quả mock không xác nhận SQL, quyền schema, định vị thiết bị, độ mới dữ liệu hay trình đọc màn hình. Xem [cách ghi kết quả của lần chạy](kiem-thu-trinh-duyet.md#đọc-và-ghi-kết-quả); không dùng JSON cũ để kết luận lần mới đã qua.
