# Chọn bài kiểm tra trình duyệt

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Các script trong [tests/browser](../tests/browser/) dùng Playwright với Microsoft Edge (`channel="msedge"`). Cài `requirements-dev.txt` vào cùng môi trường Python; cài Playwright không tự cài Microsoft Edge. Chạy script trực tiếp từ thư mục gốc repo, không dùng unittest discovery để thay cho các hàm `main()`/`run()` của chúng.

## Server, mạng và lưu trữ

| Script | Server và nguồn | Phần ghi dữ liệu |
|---|---|---|
| `check_shortcuts.py` | Tự mở server tĩnh ở cổng trống; mock mọi `/api/**`, chặn HTTPS ngoài | JSON kết quả; không SQL/model |
| `check_sidebar.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; 390/320 px và đổi qua 1280 px | Ảnh/JSON kết quả; chỉ GET, không SQL/model |
| `check_navigation_tabs.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; Ctrl+bấm mở tab thật | JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_skip_link.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; Tab/Enter, tải lại và Quay lại/Tiến ở 1280/390/320 px | `skip-link-check.json`; chỉ GET đến API mock, không SQL/model |
| `check_header_search.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài | JSON kết quả; không SQL/model |
| `check_search_loading.py` | Tự mở server tĩnh ở cổng trống; giữ phản hồi danh mục/báo cáo bằng mock, chặn HTTPS ngoài | Ảnh/JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_search_selection.py` | Tự mở server tĩnh ở cổng trống; giữ phản hồi danh mục/báo cáo bằng mock; kiểm tra lựa chọn bàn phím ở 1280/390/320 px, chặn HTTPS ngoài | `search-selection-check.json`; chỉ GET đến API mock, không SQL/model |
| `check_location_urls.py` | Tự mở server tĩnh ở cổng trống, phục vụ API mock cho cả tab mới, chặn HTTPS ngoài | JSON kết quả, chỉ GET đến API mock |
| `check_dashboard_timeout.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài, dùng đồng hồ ảo | JSON kết quả; không SQL/model |
| `check_dashboard_payloads.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài | JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_dashboard_readings.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; 1280/390/320 px | Ảnh/JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_dashboard_locations.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; kiểm tra metadata địa điểm và lịch sử trộn nơi ở 1280/390/320 px | `dashboard-locations-check.json`; chỉ GET đến API mock, không SQL/model |
| `check_dashboard_times.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; ba cặp múi giờ/kích thước | JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_alert_keyboard.py` | Tự mở server tĩnh ở cổng trống, mock mọi API, chặn HTTPS ngoài, thử chiều rộng 1280/390/320 px và chiều cao 480 px | JSON kết quả, chỉ GET đến API mock |
| `check_trend_times.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; sáu trường hợp ở 1280/390/320 px | Ảnh/JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_analysis_refresh.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài | JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_catalogue_timeout.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài, dùng đồng hồ ảo | JSON kết quả; không SQL/model |
| `check_catalogue_payloads.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; 32 danh mục lỗi mỗi chiều rộng | JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_report_pagination.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài | Ảnh/JSON kết quả; chỉ đọc báo cáo giả lập, không SQL/model |
| `check_report_overlap.py` | Tự mở server tĩnh ở cổng trống, mock mọi API, chặn HTTPS ngoài | JSON kết quả, chỉ GET đến API mock |
| `check_report_tables.py` | Tự mở server tĩnh ở cổng trống, mock mọi API, chặn HTTPS ngoài | Ảnh/JSON kết quả, chỉ GET đến API mock |
| `check_report_focus.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài | Ảnh/JSON và CSV tải xuống; POST chỉ đến API mock, không lưu SQL/model |
| `check_report_payloads.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài | JSON kết quả và CSV tải xuống; chỉ GET, không SQL/model |
| `check_report_numbers.py` | Tự mở server tĩnh ở cổng trống, mock mọi API, chặn HTTPS ngoài | Ảnh/JSON và CSV tải xuống, GET và POST chỉ đến API mock |
| `check_report_times.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; chạy ở ba múi giờ | JSON kết quả, đọc CSV tải xuống tạm; chỉ GET, không SQL/model |
| `check_geolocation.py` | Dùng `TEST_BASE_URL`; mock mọi API và chặn HTTPS, có thể phục vụ bằng server tĩnh HTTP | Ảnh/JSON kết quả, không gửi tọa độ thiết bị lên API |
| `check_air_map_payloads.py` | Tự mở server tĩnh ở cổng trống; mock mọi API, chặn HTTPS ngoài; kiểm tra canvas ở 1280/390/320 px | Ảnh/JSON kết quả; chỉ GET đến API mock, không SQL/model |
| `check_map.py` | Dùng `TEST_BASE_URL`, danh mục và nền bản đồ thật; chỉ chặn một số API nghiệp vụ | Danh mục/bản đồ vẫn có thể chuẩn bị schema hoặc lưu cache SQL |
| `check_air_map.py` | Dùng `TEST_BASE_URL`, nền bản đồ và API AQI thật ở phần đầu; phần lỗi/đến muộn dùng mock | API bản đồ vẫn có thể lưu mẫu vào SQL |
| `check_locations.py` | Dùng `TEST_BASE_URL`; phần đầu chạy thật, phần sau mock một số API để kiểm tra phản hồi đến muộn/chat | Mở trang và đổi nơi có thể gọi cập nhật số đo; cần báo cáo TP.HCM đã lưu cho kiểm tra CSV |
| `check_chat_feedback.py` | Tự mở Flask riêng ở cổng trống; chat và số đo dùng mock, route góp ý chạy HTTP thật | SQLite thật trong thư mục tạm, được dọn khi xong; không phải database góp ý đang sử dụng |
| `check_chat_learning.py` | Tự mở Flask riêng ở cổng trống; route chat chạy thật với snapshot và sinh chữ giả lập | Kho câu hỏi/góp ý SQLite thật trong thư mục tạm; không train hoặc nạp model thật |

Hai bài góp ý/tích lũy cô lập nơi lưu, nhưng không chặn toàn bộ HTTPS như bài shortcuts; trang vẫn có thể tải font hoặc tile bản đồ. Vì vậy không mô tả chúng là kiểm tra hoàn toàn không mạng. SQLite tạm cũng cần được ghi rõ là lưu trữ thật trong test, không gọi chung là SQL mock.

`common.py` lấy `TEST_BASE_URL` lúc import, mặc định `http://127.0.0.1:5000`. Chỉ bốn bài dùng biến này trong bảng mới cần server có sẵn; đổi biến sau khi script đã import không đổi `BASE`. Các bài tự mở server chọn cổng bằng `127.0.0.1:0`, bỏ qua `TEST_BASE_URL` và tự đóng server khi xong.

Hàm `no_measurement_writes` chỉ thay phản hồi của `capnhat`, `dulieu/lichsu`, `canhbao`, `baocao` có query string. Nó không chặn danh mục hoặc API bản đồ. Do đó hai bài map vẫn có thể ghi SQL dù không tạo thêm bản ghi giám sát; không dùng chúng trong lượt chỉ cho phép SQL/API mock. Xem [các route có thể ghi SQL](api-hien-co.md#địa-điểm-và-dữ-liệu-trả-về).

## Bài chạy riêng bằng mock

Khi chỉ cần kiểm tra điều hướng, bàn phím, giữ địa điểm, in và bố cục ở 1280/390/320 px:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_shortcuts.py
```

Không khởi động `app.py` hoặc `run_project.cmd` trước bài này. Script dùng server tĩnh riêng, không cần SQL Server hoặc trọng số. Lỗi tải nền bản đồ là trạng thái dự kiến do chặn mạng; bài này không xác nhận tile hoặc nguồn AQI thật hoạt động.

Bài shortcuts chờ đủ phản hồi số liệu, lịch sử và cảnh báo của đúng địa điểm trước khi kiểm tra trạng thái sẵn sàng. Lần mở đầu giữ phản hồi lịch sử chưa trả về để kiểm tra dashboard vẫn báo đang tải và khóa nút cập nhật; sau khi trả dữ liệu, dashboard phải mở khóa. Thao tác đổi địa điểm và tải lại cũng chờ đúng các phản hồi này; không dùng mốc 5 giây sau khi trang vừa mở để đo tốc độ tải.

Với menu di động, chạy `python -B tests/browser/check_sidebar.py`. Bài kiểm tra vòng Tab, nền không nhận tương tác, ba cách đóng, giữ địa điểm, Quay lại/Tiến, đổi hash và focus khi đổi kích thước. Hai lượt bắt đầu ở 390/320 px rồi đổi sang 1280 px và quay lại; xem [thao tác và các trường kết quả](dieu-huong-menu.md).

Với mở mục ở tab mới, chạy `python -B tests/browser/check_navigation_tabs.py`. Bài mở bốn tab con bằng Ctrl+bấm ở mỗi chiều rộng 1280/390/320 px, giữ địa điểm và tab gốc, rồi kiểm tra bấm thường chuyển focus. Meta/Shift/Alt chỉ được kiểm tra bằng sự kiện tổng hợp; xem [phạm vi bài tab mới](dieu-huong-menu.md#mở-một-mục-ở-tab-mới).

Với ô tìm kiếm đầu trang, chạy `python -B tests/browser/check_header_search.py`. Bài kiểm tra chọn chức năng/địa điểm bằng bàn phím và chuột, chuyển focus đến nội dung, mở cảnh báo, Escape, không có kết quả và giữ địa điểm sau tải lại ở 1280/390/320 px.

Kiểm tra API số liệu bị treo, thử cập nhật lại và đổi địa điểm khi request cũ chưa xong:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_dashboard_timeout.py
```

Bài này kiểm tra Edge ở 1280/390/320 px, dùng đồng hồ ảo để vượt thời hạn 30 giây của từng request. Kiểm tra cả API số liệu hiện tại, lịch sử và cảnh báo; số liệu đã nhận cùng giờ cập nhật được giữ khi lần cập nhật sau lỗi. Không đo độ trễ của API thật.

Với HTTP 200 nhưng JSON hỏng/sai cấu trúc, chạy `python -B tests/browser/check_dashboard_payloads.py`: lỗi không làm kẹt nút cập nhật, không thay snapshot đã nhận và vẫn cho phép thử lại. Chạy `python -B tests/browser/check_analysis_refresh.py` để kiểm tra snapshot hợp lệ mới thiếu phân tích hoặc AQI phải xóa tư vấn/màu đánh giá cũ. Hai bài chạy ở 1280/390/320 px; xem [trường kết quả và cách phân biệt hai tình huống](dashboard-khi-tai-loi.md#phản-hồi-sai-định-dạng-và-tư-vấn-thiếu).

Với chuỗi số, boolean hoặc số ngoài phạm vi, chạy `python -B tests/browser/check_dashboard_readings.py`. Bài thử 48 snapshot lỗi ở mỗi chiều rộng, giữ bản cũ, nhận số 0/nhiệt độ âm và bỏ điểm PM2.5 không hợp lệ. Xem [quy tắc chỉ số và kết quả](dashboard-khi-tai-loi.md#kiểm-tra-kiểu-và-phạm-vi-của-chỉ-số).

Với giờ dashboard/cảnh báo/xu hướng, chạy `python -B tests/browser/check_dashboard_times.py`. Mỗi cặp UTC/1280 px, Los Angeles/390 px và Việt Nam/320 px thử 16 timestamp; xem [cách đọc giờ và phạm vi bài test](dashboard-khi-tai-loi.md#kiểm-tra-giờ-bằng-nodejs-và-edge). Kiểm tra bộ đọc thời gian riêng bằng Node có trong [hướng dẫn offline](kiem-thu-offline.md).

Để kiểm tra cuộn và focus của danh sách cảnh báo bằng bàn phím, chạy `python -B tests/browser/check_alert_keyboard.py`. Xem [cách thao tác với danh sách cảnh báo](dashboard-khi-tai-loi.md).

Với biểu đồ lịch sử PM2.5, chạy `python -B tests/browser/check_trend_times.py`. Bài thử ngày lịch sử, số 0, lịch sử rỗng, giờ thiếu/sai và lỗi 503 ở 1280/390/320 px; xem [cách đọc điểm, nhãn và kết quả](xu-huong-pm25.md). Đây là 18 trường hợp API mock, không kiểm tra nhãn tăng/giảm hoặc dữ liệu SQL thật.

Danh mục địa điểm có thời hạn 15 giây, sau đó có thể thử lại mà không tải lại trang. Chạy `python -B tests/browser/check_catalogue_timeout.py` để kiểm tra timeout, lỗi HTTP, phản hồi cũ và focus sau khi thử lại ở 1280/390/320 px. Đồng hồ ảo chỉ vượt thời hạn phía giao diện, không đo tốc độ API thật.

Với danh mục HTTP 200 nhưng sai cấu trúc, chạy `python -B tests/browser/check_catalogue_payloads.py`; với tìm kiếm lúc danh mục/báo cáo chưa trả về, chạy `python -B tests/browser/check_search_loading.py`. Hai bài kiểm tra trang không mắc kẹt, chức năng vẫn chọn được, địa điểm đang khóa bị bỏ qua bằng bàn phím và thử lại khôi phục danh mục. Xem [hướng dẫn tìm địa điểm và thử lại danh mục](tim-dia-diem.md) để đối chiếu điều kiện nhận dữ liệu, focus và các trường JSON kết quả.

Để kiểm tra giữ địa điểm theo URL khi tải lại, mở tab mới hoặc dùng Quay lại/Tiến, chạy `python -B tests/browser/check_location_urls.py`. Xem [cách chọn và giữ địa điểm](tim-dia-diem.md#chọn-bằng-chuột-hoặc-bàn-phím).

Kiểm tra tải thêm lịch sử báo cáo bằng bàn phím:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_report_pagination.py
```

Bài phân trang kiểm tra ở 1280/390/320 px: focus vào mục mới, trang cuối ít mục hoặc rỗng, giữ danh sách và offset sau lỗi, tải lại lịch sử và không kéo focus về khi người dùng đã chuyển chỗ. API chỉ trả báo cáo giả lập; không tạo hoặc lưu báo cáo thật.

Chạy `python -B tests/browser/check_report_overlap.py` để thử trang trùng một phần, trùng toàn bộ và thử lại đúng offset sau lỗi. Chạy `python -B tests/browser/check_report_tables.py` để thử thứ tự Tab và cuộn trong bảng. Ca cuộn ngang cần đạt ở 390/320 px, nơi bảng mẫu rộng hơn vùng hiển thị. Ca cuộn dọc cần đạt ở cả ba chiều rộng. Xem [thao tác trong lịch sử báo cáo](lich-su-bao-cao.md#tải-thêm-bằng-chuột-hoặc-bàn-phím).

Chạy `python -B tests/browser/check_report_focus.py` để kiểm tra mở/tạo báo cáo ở cùng ba chiều rộng. Thành công đưa focus và cuộn đến tiêu đề; bài chờ màn hình ngừng cuộn rồi kiểm tra tiêu đề vẫn nằm trong vùng nhìn thấy. Lỗi đưa đến nút tải lại lịch sử và nêu mã bản cũ đang hiển thị. Bài này còn kiểm tra CSV giữ đúng mã bản cũ, tạo thành công nhưng tải lịch sử lỗi và phản hồi đến muộn không giành focus. Các yêu cầu POST được giả lập hoàn toàn, không ghi database.

Chạy `python -B tests/browser/check_report_payloads.py` để kiểm tra phản hồi thiếu trường, sai kiểu danh sách, JSON hỏng và sai địa điểm. Giao diện báo lỗi trước khi thay nội dung/bản xuất, giữ danh sách cùng vị trí phân trang và mở khóa các nút. Bài kiểm tra cả lần tải đầu lỗi rồi mở được bản khác; không xác nhận tính hợp lệ của bản lưu trong SQL thật.

Chạy `python -B tests/browser/check_report_numbers.py` để kiểm tra cách xử lý số liệu sai và việc giữ nguyên nội dung báo cáo cùng CSV sau lỗi. Xem [quy tắc kiểm tra số liệu báo cáo](lich-su-bao-cao.md#số-liệu-sai-kiểu-trong-phản-hồi-báo-cáo).

Với giờ báo cáo và CSV, chạy `python -B tests/browser/check_report_times.py`. Bài dùng ba múi giờ UTC, Los Angeles và Việt Nam để kiểm tra kỳ/giờ tạo, nhóm ngày, dấu `—` khi giờ tạo sai và timestamp CSV giữ nguyên. Không chạy ma trận 1280/390/320 px; xem [cách đọc giờ và kết quả kiểm tra](lich-su-bao-cao.md#đọc-giờ-báo-cáo-và-đối-chiếu-csv).

Nếu kiểm tra định vị bằng `check_geolocation.py`, dùng [lệnh chạy trên server tĩnh ở cổng trống](dinh-vi-gan-nhat.md#kiểm-tra-trên-server-tĩnh-riêng), hoặc chuẩn bị server tĩnh HTTP riêng và đặt `TEST_BASE_URL` trước khi chạy script. Bản thân script không tự mở server. Các bài map và locations cần môi trường tích hợp riêng có SQL/API; xem tác động ghi dữ liệu trong bảng trước khi chọn.

Để chỉ kiểm tra lớp màu AQI bằng mock, chạy `python -B tests/browser/check_air_map_payloads.py`. Bài thử 42 lưới sai cấu trúc ở mỗi chiều rộng, JSON hỏng/sai địa điểm, giữ lớp cũ, khôi phục, ô thiếu/số 0 và lưới rỗng. Xem [trạng thái bản đồ và cách đọc kết quả](ban-do-khong-khi.md); bài này tự mở server tĩnh, chặn nền bản đồ thật và không dùng `TEST_BASE_URL`.

## Đọc và ghi kết quả

Kết quả được ghi dưới `.runtime/test-results/`, ngoài Git:

| Bài | Tệp kết quả chính |
|---|---|
| Shortcuts | `shortcuts-check.json`; script không tự chụp ảnh |
| Menu di động | `sidebar-check.json`, `sidebar-390.png`, `sidebar-320.png` |
| Mở mục ở tab mới | `navigation-tabs-check.json`; không có ảnh |
| Bỏ qua đầu trang bằng bàn phím | `skip-link-check.json` |
| Tìm kiếm đầu trang | `header-search-check.json` |
| Tìm kiếm khi đang tải | `search-loading-check.json`, `search-loading-<width>.png` |
| Giữ lựa chọn khi kết quả tìm kiếm cập nhật | `search-selection-check.json` |
| Địa điểm trong URL và tab mới | `location-urls-check.json` |
| Hết thời gian tải dashboard | `dashboard-timeout-check.json` |
| Cấu trúc phản hồi dashboard | `dashboard-payloads-check.json` |
| Kiểu và phạm vi chỉ số | `dashboard-readings-check.json`, `dashboard-readings-<width>.png` |
| Giờ dashboard/cảnh báo/xu hướng | `dashboard-times-check.json`; ba cặp múi giờ/kích thước, không có ảnh |
| Danh sách cảnh báo bằng bàn phím | `alert-keyboard-check.json` |
| Giờ biểu đồ lịch sử PM2.5 | `trend-times-check.json`, `trend-times-<width>.png`; ảnh chỉ cho trường hợp lịch sử |
| Xóa tư vấn cũ khi cập nhật | `analysis-refresh-check.json` |
| Hết thời gian tải danh mục | `catalogue-timeout-check.json` |
| Danh mục sai cấu trúc | `catalogue-payloads-check.json`; không có ảnh |
| Phân trang báo cáo | `report-pagination-check.json`, `report-pagination-<width>.png` |
| Mã báo cáo trùng khi phân trang | `report-overlap-check.json` |
| Cuộn bảng báo cáo bằng bàn phím | `report-tables-check.json`, `report-tables-<width>.png` |
| Focus khi mở/tạo báo cáo | `report-focus-check.json`, `report-focus-<width>.png` |
| Cấu trúc phản hồi báo cáo | `report-payloads-check.json` |
| Số liệu báo cáo và CSV sau lỗi | `report-numbers-check.json`, `report-numbers-<width>.png` |
| Giờ báo cáo và timestamp CSV | `report-times-check.json`; mảng ba múi giờ, không có ảnh |
| Định vị | `geolocation-results.json`, `geolocation-<width>.png` |
| Lưới AQI và lớp canvas bằng mock | `air-map-payloads-check.json`, `air-map-payloads-<width>.png` |
| Bản đồ, AQI, địa điểm | `map-*.png`, `air-map-*.png`, `locations-*.png` và kết luận trên stdout |
| Góp ý | `feedback/result.json`, ảnh desktop/mobile trong cùng thư mục |
| Tích lũy câu hỏi | `chat-learning/result.json`, ảnh desktop/mobile trong cùng thư mục |

Ảnh hoặc JSON cũ không chứng minh lần chạy mới đã qua: ghi lại lệnh, mã thoát, HEAD và kết quả của chính lần đó. Thiếu Edge/Playwright hoặc thiếu server phải ghi chưa chạy/lỗi môi trường, không tính là pass hay lấy ảnh cũ thay thế. Kiểm tra bằng Edge không xác nhận các trình duyệt khác, trình đọc màn hình hoặc chất lượng câu trả lời model.
