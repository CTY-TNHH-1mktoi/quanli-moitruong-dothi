# Dùng menu điều hướng bằng bàn phím

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Nút **Mở menu điều hướng** ở đầu trang mở danh sách Tổng quan, Chỉ số môi trường, Bản đồ chất lượng không khí, Xu hướng dữ liệu, Phân tích & tư vấn và Báo cáo môi trường. Chọn mục vẫn giữ địa điểm đang xem; chọn mục chỉ đổi phần hiển thị, không phải thao tác đổi địa điểm.

Nhấn Tab khi vừa mở trang để đến liên kết **Đến nội dung chính**, rồi Enter để bỏ qua đầu trang. Focus chuyển vào nội dung của mục đang xem; URL và lịch sử trình duyệt được giữ, nên tải lại vẫn mở đúng mục. Bài `python -B tests/browser/check_skip_link.py` kiểm tra thao tác này, tải lại và Quay lại/Tiến ở 1280/390/320 px bằng API mock, không dùng SQL hoặc model. Kết quả nằm trong `.runtime/test-results/skip-link-check.json`.

## Menu trên màn hình nhỏ

Với chiều rộng tối đa 991 px, menu mở như một hộp thoại. Trong lúc mở, bàn phím ở trong menu; đầu trang, nội dung chính và các phần nền tạm không nhận tương tác. Đóng menu sẽ khôi phục trạng thái tương tác trước đó.

| Thao tác | Kết quả |
|---|---|
| Bấm nút mở menu, hoặc dùng Tab đến nút rồi Enter | Mở menu, focus vào nút **Đóng menu điều hướng** |
| Tab từ liên kết cuối | Quay lại nút đóng; Shift+Tab từ nút đóng quay về liên kết cuối |
| Escape, bấm nút đóng hoặc bấm vùng tối bên ngoài menu | Đóng menu và trả focus về nút mở |
| Chọn một mục | Đóng menu, chuyển nội dung và đưa focus vào vùng nội dung chính; giữ địa điểm |
| Quay lại/Tiến của trình duyệt khi menu đang mở | Đóng menu trước khi chuyển focus đến nội dung của mục trong lịch sử |
| Đổi hash sang mục khác, ví dụ `#trends` | Chuyển mục và đóng menu; nền dùng lại được |

Nếu đang mở menu rồi đổi chiều rộng qua ngưỡng 991 px, menu đóng. Khi phần tử đang có focus trong menu bị ẩn, focus trở lại nút mở. Trên màn hình rộng hơn 991 px, menu mở không khóa tương tác ở phần nền và không giữ vòng Tab như hộp thoại di động.

Khi đổi hash, trình duyệt có thể phát `popstate` rồi `hashchange` cho cùng URL. Sau bước chuyển tới fragment, focus vẫn phải ở nội dung chính. Thông báo lặp không được lấy focus khỏi ô tìm kiếm nếu người dùng đang nhập. Bài sidebar kiểm tra cả hai trường hợp này.

## Mở một mục ở tab mới

Trên Windows, giữ **Ctrl** rồi bấm liên kết mục để trình duyệt mở tab mới. Cách này áp dụng cho liên kết mục trong menu, thanh vào nhanh, tên ứng dụng trong menu và nút **Về tổng quan**. Tab mới mở đúng mục và giữ địa điểm đã chọn; URL và mục đang xem ở tab gốc vẫn giữ nguyên.

Bấm chuột trái bình thường vẫn chuyển mục ngay trong tab hiện tại và đưa focus đến nội dung chính. Các tổ hợp Meta/Shift/Alt được giao cho trình duyệt xử lý; kết quả cửa sổ hoặc tải xuống tùy trình duyệt và hệ điều hành. Nút mở chat là nút thao tác, không nằm trong nhóm liên kết mở mục ở tab mới.

Kiểm tra riêng bằng môi trường Edge/mock bên dưới:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_navigation_tabs.py
```

[Bài tab mới](../tests/browser/check_navigation_tabs.py) tự mở server tĩnh trên cổng trống, mock mọi API, chặn HTTPS ngoài và chỉ GET đến API mock. Không dùng `TEST_BASE_URL`, Flask, SQL Server hoặc model. Mã thoát cần là 0; file `.runtime/test-results/navigation-tabs-check.json` có `api: "mock"` và kết quả ở 1280, 390, 320 px:

| Mục kết quả | Đã kiểm tra |
|---|---|
| `native_ctrl_click_tabs` | `4`: Ctrl+bấm mở tab thật từ thanh vào nhanh, mục Xu hướng trong menu, tên ứng dụng và nút Về tổng quan |
| `selected_location_preserved` | `true`: tab con giữ TP.HCM trong fixture, tab gốc giữ URL và mục đang xem |
| `plain_click_focus` | `true`: bấm thường chuyển mục trong cùng tab và đưa focus đến nội dung |
| `other_modifiers_not_cancelled` | `true`: sự kiện Meta/Shift/Alt tổng hợp không bị mã ứng dụng chặn; chưa thử mở cửa sổ hoặc tải xuống thật bằng các phím này |
| `no_page_errors` | `true`: không có lỗi JavaScript trong các tab được kiểm tra |

Script tự đóng tab con, không chụp ảnh, và kiểm tra không tràn ngang. API giả lập cho bài tab mới và URL địa điểm được phục vụ ngay tại HTTP server riêng, để yêu cầu khởi tạo của popup không rơi về lỗi 404 của server tĩnh khi route trình duyệt chưa bắt được. Server chỉ phục vụ GET và từ chối POST; các bài giả lập lỗi/timeout vẫn dùng route riêng. Kết quả không xác nhận hành vi macOS, trình duyệt khác hoặc toàn bộ liên kết ngoài ứng dụng.

## Chạy kiểm tra riêng bằng mock

Chạy từ thư mục gốc bằng Python đã cài `requirements-dev.txt` và có Microsoft Edge:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_sidebar.py
```

[Script](../tests/browser/check_sidebar.py) cùng [helper offline](../tests/browser/offline.py) tự phục vụ file tĩnh trên cổng trống, mock mọi API và chặn HTTPS ngoài. Không cần `app.py`, `TEST_BASE_URL`, SQL Server hoặc model. Test chỉ gửi GET đến API mock; không tạo báo cáo hoặc thu thập số đo. Lỗi nền bản đồ do chặn mạng không xác nhận nguồn bản đồ thật bị lỗi.

Script kiểm tra ở 390 và 320 px, trong mỗi lượt đổi sang 1280 px rồi quay lại chiều rộng ban đầu. Mã thoát phải là 0; `.runtime/test-results/sidebar-check.json` có `api: "mock"` và hai mục trong `results`:

| Mục kết quả | Giá trị mong đợi và phạm vi |
|---|---|
| `width` | 390 hoặc 320, chiều rộng bắt đầu của lượt |
| `focus_loop` | `true`: Tab/Shift+Tab giữ vòng trong menu |
| `background_inert` | `true`: phần nền tạm không nhận focus; thử chuyển focus bằng mã cũng quay về menu |
| `close_methods` | `3`: Escape, nút đóng và vùng tối đều trả focus về nút mở |
| `navigation_focus`, `location_preserved` | `true`: chọn mục đến nội dung chính và giữ TP.HCM đã chọn trong fixture |
| `history_closes_drawer`, `hash_closes_drawer` | `true`: Quay lại/Tiến và đổi hash đóng menu, trả tương tác cho nội dung |
| `resize_focus` | `true`: qua lại kích thước desktop/di động không để focus trong phần menu đã ẩn |
| `no_page_errors` | `true`: không có lỗi JavaScript trên trang trong lượt kiểm tra |

Hai ảnh `sidebar-390.png` và `sidebar-320.png` nằm cùng thư mục kết quả, chụp lúc menu đang mở. Script còn kiểm tra không tràn ngang sau khi quay về chiều rộng di động. Đọc kết quả của đúng lần chạy; ảnh cũ không chứng minh lần mới đã qua.

Bài này không thử trình đọc màn hình, cảm ứng trên thiết bị thật, trình duyệt khác hoặc dữ liệu SQL/nguồn thật. Nó cũng không kiểm tra toàn bộ thanh vào nhanh, tìm kiếm hay phân trang báo cáo; chọn thêm bài tương ứng trong [hướng dẫn trình duyệt](kiem-thu-trinh-duyet.md).

Các hành vi trên đối chiếu với [dashboard.js](../static/dashboard.js) và [cấu trúc trang](../static/index.html). Khi sửa menu, giữ riêng yêu cầu trên di động và desktop; không coi việc chuyển sang mục thành công là đã kiểm tra đường thoát focus hoặc khôi phục tương tác ở nền.
