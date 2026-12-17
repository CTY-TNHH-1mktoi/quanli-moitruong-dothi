# Chọn địa điểm gần vị trí thiết bị

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Đợi danh mục tải xong rồi bấm **Lấy vị trí hiện tại** cạnh danh sách địa điểm. Trình duyệt chỉ xin vị trí sau thao tác này, không tự định vị khi mở hoặc tải lại trang. Trang cần chạy qua HTTPS hoặc localhost; mở bằng HTTP qua địa chỉ IP trong mạng nội bộ có thể không dùng được định vị.

## Hiểu kết quả và quyền vị trí

Ứng dụng chọn tọa độ tham chiếu gần nhất **trong danh mục**, rồi tải dashboard của địa điểm đó. Khoảng cách là đường thẳng trên bề mặt Trái Đất, không phải quãng đường di chuyển. Không có giới hạn khoảng cách để từ chối một địa điểm quá xa; cần đọc lại tên và khoảng cách trước khi dùng số liệu. Đây không phải phép đo môi trường tại tọa độ thiết bị.

Tọa độ thiết bị được đối chiếu trong trình duyệt, không đưa vào query/body của API ứng dụng hoặc lưu trong localStorage. Trình duyệt chỉ nhớ mã địa điểm đã chọn nếu được phép lưu tại máy. Các yêu cầu sau đó vẫn gửi mã này để lấy dữ liệu của địa điểm tham chiếu. Quyền vị trí và dịch vụ định vị của trình duyệt/hệ điều hành được quản lý riêng; kiểm tra quyền của trang nếu muốn tắt hoặc cấp lại.

| Tình huống | Cách tiếp tục |
|---|---|
| Chưa cấp hoặc đã từ chối quyền | Bật quyền vị trí cho trang trong trình duyệt rồi thử lại, hoặc chọn thủ công |
| Không xác định được vị trí | Kiểm tra dịch vụ vị trí của thiết bị; danh sách địa điểm vẫn dùng được |
| Lấy vị trí quá lâu | Thử lại hoặc chọn thủ công; yêu cầu định vị đặt `timeout: 12000`, khác thời hạn tải API dashboard |
| Trình duyệt không hỗ trợ hoặc trang không đủ điều kiện bảo mật | Dùng HTTPS/localhost hoặc danh sách địa điểm |
| Nút định vị bị khóa | Đợi danh mục hoặc tác vụ đang khóa lựa chọn kết thúc; khi chỉ đang chờ định vị vẫn có thể chọn thủ công |

Khi kích hoạt nút bằng bàn phím, bạn có thể nhấn Tab để đi tiếp hoặc giữ focus ở nút trong lúc chờ. Nhấn Enter hoặc Space thêm lần nữa khi đang định vị sẽ không gửi thêm yêu cầu.

Chọn thủ công trong lúc chờ sẽ hủy hiệu lực kết quả định vị đến muộn. Nếu định vị thất bại, địa điểm đang chọn được giữ nguyên. Ứng dụng yêu cầu độ chính xác cao và không dùng lại vị trí cache (`maximumAge: 0`), nhưng không hiển thị hay kiểm tra bán kính sai số `accuracy`; khoảng cách hiển thị vẫn chỉ là ước tính.

## Kiểm tra trên server tĩnh riêng

Cần Python có `requirements-dev.txt` và Microsoft Edge. Chạy từ gốc checkout; có thể đổi `$python` thành đường dẫn interpreter đã có. Lệnh sau dùng server tĩnh ở cổng trống, đóng server khi kết thúc:

```powershell
$python = '.\.venv\Scripts\python.exe'
@'
import sys
from pathlib import Path
sys.path.insert(0, str(Path('tests/browser').resolve()))
from offline import static_dashboard
import check_geolocation
with static_dashboard() as base:
    check_geolocation.BASE = base
    check_geolocation.main()
'@ | & $python -B -
```

Đoạn chạy đặt `BASE` của bài kiểm tra sang server vừa mở. Chạy trực tiếp `tests/browser/check_geolocation.py` thì bài vẫn dùng `TEST_BASE_URL`, mặc định cổng 5000, và không tự mở server. Không cần khởi động Flask hoặc ứng dụng đang dùng SQL.

[Bài định vị](../tests/browser/check_geolocation.py) giả lập mọi `/api/**`, chặn HTTPS ngoài và dùng tọa độ giả của Playwright. Nó kiểm tra ba vị trí ở 1600/390 px, nhớ mã sau tải lại, không tự xin vị trí, không gửi tọa độ lên API; thêm các trường hợp từ chối quyền, dịch vụ lỗi, timeout, tọa độ sai, chọn thủ công trước kết quả đến muộn, trạng thái khóa và trình duyệt không hỗ trợ.

Bài cũng kiểm tra focus trong lúc chờ và sau thành công hoặc lỗi, thao tác Tab ra khỏi nút và chặn yêu cầu lặp từ bàn phím.

Cần mã thoát 0; `.runtime/test-results/geolocation-results.json` có hai kết quả theo chiều rộng và một kết quả nhóm lỗi, đều `passed`, không lỗi JavaScript. Hai ảnh `geolocation-1600.png`, `geolocation-390.png` chụp trạng thái thành công. Bài không thử GPS thật, hộp thoại xin quyền thật, HTTP mạng nội bộ hoặc độ chính xác của vị trí; không dùng nó để xác nhận dữ liệu môi trường mới.

Hành vi nằm trong [static/locations.js](../static/locations.js). Xem [tìm địa điểm và thử lại danh mục](tim-dia-diem.md) nếu danh mục chưa sẵn sàng.
