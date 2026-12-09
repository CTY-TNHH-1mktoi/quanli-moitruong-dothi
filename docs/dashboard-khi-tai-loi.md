# Khi dashboard tải chậm hoặc báo lỗi

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Hướng dẫn này áp dụng cho số liệu, tư vấn, biểu đồ PM2.5 và chuông cảnh báo. Xem địa điểm đang chọn và **Cập nhật gần nhất** trước khi đọc các giá trị còn trên màn hình.

## Đọc trạng thái

| Trên giao diện | Ý nghĩa và cách xử lý |
|---|---|
| **Đang tải dữ liệu…**, sau đó **Đang lấy dữ liệu cho địa điểm đã chọn…** | Sau 8 giây, ứng dụng đổi lời nhắc để báo vẫn đang chờ. Đây chưa phải lỗi hoặc xác nhận có dữ liệu mới. |
| **Máy chủ phản hồi quá lâu. Hãy thử cập nhật lại.** | Một yêu cầu đã vượt 30 giây ở trình duyệt. Chờ nút **Cập nhật dữ liệu** dùng được rồi bấm lại. |
| **Chưa lấy được dữ liệu mới** | Lần lấy số liệu hiện tại thất bại. Nếu đã nhận số liệu cho cùng địa điểm, giá trị và giờ cập nhật cũ vẫn được giữ; chúng chưa phải kết quả của lần thử vừa rồi. |
| **Máy chủ trả về dữ liệu không đúng định dạng.** | Phản hồi có thể là HTTP 200 nhưng JSON hỏng hoặc sai cấu trúc. Nếu số liệu hiện tại bị lỗi, giao diện giữ snapshot đã nhận của cùng địa điểm và mở khóa nút sau lượt tải để thử lại. |
| Có AQI mới nhưng **Chưa có phân tích**, **Chưa có tư vấn** | Snapshot mới có AQI nhưng thiếu phân tích. Số AQI mới vẫn hiển thị; tư vấn và màu mức đánh giá cũ được xóa. |
| AQI là `—`, **Chưa có dữ liệu**, **Chưa có tư vấn** | Snapshot mới không có AQI. Giao diện không dùng phân tích đi kèm để giữ tư vấn hoặc màu đánh giá của lượt trước. |
| **Không tải được lịch sử** | Biểu đồ PM2.5 không có lịch sử để vẽ. Phần số liệu hiện tại vẫn có thể tải thành công. |
| **Không tải được lịch sử cảnh báo** trong chuông | Không đọc được danh sách cảnh báo; không có nghĩa là địa điểm không có cảnh báo. Mở chuông để xem thông báo lỗi. |

Lần mở đầu chưa nhận được số liệu thì **Cập nhật gần nhất** vẫn là `—`. Không đọc dấu thiếu dữ liệu thành số 0. **Hệ thống hoạt động** chỉ cho biết lần lấy số liệu hiện tại thành công; vẫn cần xem lỗi riêng ở biểu đồ và chuông, không dùng trạng thái này thay cho kiểm tra toàn bộ hệ thống.

Phản hồi sai cấu trúc khác snapshot hợp lệ nhưng thiếu chỉ số/phân tích: trường hợp đầu giữ bản đã nhận, trường hợp sau thay bằng dữ liệu mới và xóa tư vấn không còn dùng được. Lịch sử hoặc cảnh báo sai cấu trúc chỉ báo lỗi ở phần đó; không bỏ số liệu hiện tại vừa tải thành công. Danh sách cảnh báo lỗi cũng không được coi là danh sách rỗng.

## Thử cập nhật lại và đổi địa điểm

1. Kiểm tra đúng địa điểm trên danh sách chọn.
2. Khi nút **Cập nhật dữ liệu** dùng được, bấm một lần. Trong lúc tải, nút bị khóa để tránh gửi thêm lượt trùng.
3. Đọc cả số liệu, biểu đồ và chuông. Lấy số liệu hiện tại xong, ứng dụng mới đọc lịch sử và cảnh báo song song. Giới hạn 30 giây áp dụng cho từng yêu cầu, vì vậy cả lượt có thể chờ lâu hơn 30 giây.
4. Nếu đổi địa điểm khi còn đang tải, ứng dụng hủy yêu cầu cũ ở trình duyệt, xóa phần số liệu của nơi trước và chỉ nhận kết quả cho nơi mới. Giờ cập nhật cũ không được mang sang địa điểm mới.

Trình duyệt tự thử cập nhật mỗi 10 phút 5 giây. Bấm cập nhật không bảo đảm nguồn có số đo mới: backend có cache 600 giây riêng từng địa điểm. **Cập nhật gần nhất** là giờ snapshot, khác thời gian của từng nguồn; xem [các trường thời gian](huong-dan-chi-tiet.md#chatbot-xanh-non).

Hết thời gian hoặc hủy ở trình duyệt không xác nhận backend đã dừng thu thập hay ghi SQL. Nếu cần chẩn đoán kết nối, xem [hướng dẫn môi trường](chan-doan-moi-truong.md#khoanh-vùng-lỗi). Không gọi API cập nhật trên database đang sử dụng chỉ để tái hiện lỗi; [API hiện có](api-hien-co.md#địa-điểm-và-dữ-liệu-trả-về) chỉ rõ các route có thể ghi dữ liệu.

## Kiểm tra bằng API giả lập

Cần Python, các gói trong `requirements-dev.txt` và Microsoft Edge đã cài. Chạy từ thư mục gốc repo bằng interpreter của môi trường đó:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_dashboard_timeout.py
```

Script tự mở server tĩnh trên cổng trống, giả lập mọi API và chặn HTTPS ra ngoài. Không cần chạy Flask, SQL Server hoặc nạp model; `TEST_BASE_URL` không được dùng. Đồng hồ ảo tiến qua mốc 30 giây, không đo thời gian phản hồi thật.

Kết quả mong đợi: mã thoát 0 và `.runtime/test-results/dashboard-timeout-check.json` có `api: "mock"`, `clock: "virtual"`; các mục ở 1280, 390 và 320 px đều là `true`:

| Mục kết quả | Đã kiểm tra |
|---|---|
| `current_timeout_retry` | Yêu cầu số liệu treo được hủy, nút dùng lại được, bấm thử lại tải thành công |
| `history_alert_timeouts` | Lịch sử/cảnh báo lỗi riêng, chuông vẫn mở được |
| `received_data_preserved` | Lỗi cập nhật sau không đổi số liệu và giờ đã nhận |
| `location_cancellation` | Đổi địa điểm hủy yêu cầu cũ, kết quả nơi cũ không ghi đè nơi mới |
| `no_page_errors` | Không phát sinh lỗi JavaScript của trang trong các tình huống trên |

Kết quả này không xác nhận SQL/API thật, độ mới của nguồn, chu kỳ tự cập nhật hoặc trình duyệt khác. Đối chiếu hành vi trong [static/script.js](../static/script.js) và kịch bản [check_dashboard_timeout.py](../tests/browser/check_dashboard_timeout.py); xem [cách ghi kết quả của lần chạy](kiem-thu-trinh-duyet.md#đọc-và-ghi-kết-quả).

### Phản hồi sai định dạng và tư vấn thiếu

Cùng môi trường trên, chạy riêng hai bài:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_dashboard_payloads.py
.\.venv\Scripts\python.exe -B tests/browser/check_analysis_refresh.py
```

Cả hai tự mở server tĩnh trên cổng trống, giả lập mọi API và chặn HTTPS ngoài; chỉ gửi GET đến API mock. Không dùng `TEST_BASE_URL`, Flask, SQL Server hoặc model. Các mốc giờ và AQI trong phản hồi là fixture, không phải số đo mới.

| Tệp trong `.runtime/test-results/` | Kết quả mong đợi ở 1280, 390 và 320 px |
|---|---|
| `dashboard-payloads-check.json` | `api: "mock"`, mỗi chiều rộng có `invalid_payloads: 5`; `refresh_unlocked`, `snapshot_preserved`, `independent_errors`, `recovery`, `no_page_errors` đều `true` |
| `analysis-refresh-check.json` | `api: "mock"`; `missing_analysis_clears_advice`, `missing_aqi_clears_analysis`, `recovery` đều `true` |

Bài payload thử `null`, sai kiểu object/mảng, phần tử cảnh báo/lịch sử sai và JSON không đọc được; kiểm tra giữ AQI, giờ cập nhật và tư vấn cũ khi snapshot mới bị từ chối. Bài analysis thử nhận AQI mới thiếu phân tích, khôi phục tư vấn khi dữ liệu đủ rồi nhận snapshot thiếu AQI; tư vấn cũ phải được xóa đúng lúc. Cả hai cần mã thoát 0, không phát sinh lỗi JavaScript; chúng không đo tốc độ hay xác nhận nguồn/SQL thật.
