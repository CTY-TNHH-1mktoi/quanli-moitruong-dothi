# Khi dashboard tải chậm hoặc báo lỗi

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Tại nút **Lịch sử cảnh báo**, nhấn Mũi tên xuống để mở bảng và đưa focus vào nội dung. Home/End hoặc các phím cuộn đọc được cảnh báo nằm ngoài vùng nhìn thấy; vùng nội dung có viền focus và tên riêng. Tab đi từ nút chuông qua nút đóng đến nội dung; đi tiếp sẽ đóng bảng. Escape trả focus về nút chuông. Cập nhật lại dữ liệu không làm mất focus nếu đang đọc trong vùng cảnh báo.

Bài `python -B tests/browser/check_alert_keyboard.py` kiểm tra cuộn Home/End, giữ vị trí cuộn trang, focus sau cập nhật, Escape và Tab ở 1280/390/320 × 480 px. Server tĩnh dùng cổng trống và API mock, chặn HTTPS ngoài, không dùng SQL/model; chưa thử trình đọc màn hình. Kết quả nằm trong `.runtime/test-results/alert-keyboard-check.json`.

Hướng dẫn này áp dụng cho số liệu, tư vấn, biểu đồ PM2.5 và chuông cảnh báo. Xem địa điểm đang chọn và **Cập nhật gần nhất** trước khi đọc các giá trị còn trên màn hình.

## Chu kỳ cập nhật và dữ liệu cache

Dashboard tải khi mở trang, khi đổi địa điểm và khi bấm **Cập nhật dữ liệu**. Tab còn đặt lịch gọi lại mỗi **10 phút 5 giây** từ lúc script chạy; bấm cập nhật thủ công không đặt lại lịch này. Đây là lịch gọi của giao diện, không phải worker thu thập chạy khi đã đóng trang, cũng không bảo đảm nguồn có số đo mới ở mỗi lượt.

| Bước trong một lượt tải | Dữ liệu được dùng |
|---|---|
| Gọi `GET /api/capnhat?location=...` trước | Backend có thể dùng snapshot hợp lệ của đúng địa điểm còn dưới 600 giây, từ bộ nhớ hoặc bản lưu SQL; khi không dùng được cache mới lấy nguồn và lưu số đo |
| Sau đó đọc lịch sử và cảnh báo song song | Lấy tối đa 12 bản ghi lịch sử và 8 cảnh báo đã lưu của địa điểm đó, kể cả khi bước số liệu hiện tại vừa lỗi |
| Hoàn tất các phần | Mở khóa nút cập nhật; lỗi lịch sử/cảnh báo được báo riêng |

Vì vậy bấm cập nhật nhiều lần trong 10 phút có thể nhận cùng `Manguon`, giờ cập nhật và số liệu; nút không gửi cờ ép bỏ cache. Cache theo địa điểm và khóa cập nhật của backend giúp các yêu cầu đồng thời trong cùng tiến trình không lưu lặp một snapshot mới. Đây không phải bảo đảm khóa chung cho nhiều tiến trình triển khai.

Khi một lượt đang tải, yêu cầu cập nhật thông thường tiếp theo được bỏ qua, không xếp hàng. Đổi địa điểm thì hủy yêu cầu phía trình duyệt, xóa số liệu nơi cũ và bắt đầu lượt cho nơi mới; phản hồi cũ không được ghi đè nơi mới. Hủy ở client không xác nhận backend đã dừng lấy nguồn hoặc lưu dữ liệu.

**Cập nhật gần nhất** là giờ của snapshot nhận được, khác giờ nguồn không khí, thời tiết và tiếng ồn. Lịch gọi 10 phút 5 giây không làm mới giờ đo NoiseCapture. Xem [dữ liệu nguồn và cache](kiem-thu-du-lieu-nguon.md) khi cần đối chiếu điều kiện dùng lại snapshot; không gọi API cập nhật lên database đang dùng chỉ để thử cache.

Để kiểm tra bằng mock, chạy `-p test_locations.py` theo [hướng dẫn offline](kiem-thu-offline.md#chọn-nhóm-theo-phần-sửa): hai bài cache riêng/đồng thời thay nguồn và thao tác lưu bằng hàm giả. [Bài timeout dashboard](#kiểm-tra-bằng-api-giả-lập) kiểm tra giữ bản cũ và hủy khi đổi nơi bằng đồng hồ ảo. Các bài này không đo lịch tự cập nhật 10 phút 5 giây hoặc việc hủy query thật; chu kỳ và thứ tự gọi ở trên được đối chiếu từ [static/script.js](../static/script.js) và [app.py](../app.py).

## Đọc trạng thái

| Trên giao diện | Ý nghĩa và cách xử lý |
|---|---|
| **Đang tải dữ liệu…**, sau đó **Đang lấy dữ liệu cho địa điểm đã chọn…** | Sau 8 giây, ứng dụng đổi lời nhắc để báo vẫn đang chờ. Đây chưa phải lỗi hoặc xác nhận có dữ liệu mới. |
| **Máy chủ phản hồi quá lâu. Hãy thử cập nhật lại.** | Một yêu cầu đã vượt 30 giây ở trình duyệt. Chờ nút **Cập nhật dữ liệu** dùng được rồi bấm lại. |
| **Chưa lấy được dữ liệu mới** | Lần lấy số liệu hiện tại thất bại. Nếu đã nhận số liệu cho cùng địa điểm, giá trị và giờ cập nhật cũ vẫn được giữ; chúng chưa phải kết quả của lần thử vừa rồi. |
| **Chưa tải đủ dữ liệu** | Chỉ số hiện tại đã tải thành công, nhưng lịch sử PM2.5 hoặc cảnh báo lỗi. Thông báo nêu phần chưa tải được; bấm **Thử lại** hoặc **Cập nhật dữ liệu** để tải lại. Chỉ số và giờ cập nhật vừa nhận vẫn được giữ. |
| **Máy chủ trả về dữ liệu không đúng định dạng.** | Phản hồi có thể là HTTP 200 nhưng JSON hỏng hoặc sai cấu trúc. Nếu số liệu hiện tại bị lỗi, giao diện giữ snapshot đã nhận của cùng địa điểm và mở khóa nút sau lượt tải để thử lại. |
| **Số liệu trả về không thuộc địa điểm đang chọn. Hãy thử cập nhật lại.** | Mã địa điểm đi kèm số liệu không khớp danh sách chọn. Giao diện từ chối snapshot trước khi thay số liệu/giờ cập nhật; không hiển thị số của nơi khác dưới tên nơi đang xem. |
| Có AQI mới nhưng **Chưa có phân tích**, **Chưa có tư vấn** | Snapshot mới có AQI nhưng thiếu phân tích. Số AQI mới vẫn hiển thị; tư vấn và màu mức đánh giá cũ được xóa. |
| AQI là `—`, **Chưa có dữ liệu**, **Chưa có tư vấn** | Snapshot mới không có AQI. Giao diện không dùng phân tích đi kèm để giữ tư vấn hoặc màu đánh giá của lượt trước. |
| **Không tải được lịch sử** | Biểu đồ PM2.5 không có lịch sử để vẽ. Phần số liệu hiện tại vẫn có thể tải thành công. |
| **Không tải được lịch sử cảnh báo** trong chuông | Không đọc được danh sách cảnh báo; không có nghĩa là địa điểm không có cảnh báo. Mở chuông để xem thông báo lỗi. |

Lần mở đầu chưa nhận được số liệu thì **Cập nhật gần nhất** vẫn là `—`. Không đọc dấu thiếu dữ liệu thành số 0. **Hệ thống hoạt động** cho biết cả ba phần số liệu hiện tại, lịch sử PM2.5 và cảnh báo đã tải thành công. Danh sách rỗng hợp lệ vẫn được coi là tải thành công; trạng thái này không xác nhận độ mới của nguồn hoặc toàn bộ hệ thống.

Phản hồi sai cấu trúc khác snapshot hợp lệ nhưng thiếu chỉ số/phân tích: trường hợp đầu giữ bản đã nhận, trường hợp sau thay bằng dữ liệu mới và xóa tư vấn không còn dùng được. Lịch sử hoặc cảnh báo sai cấu trúc báo lỗi ở phần đó và đổi trạng thái chung thành **Chưa tải đủ dữ liệu**; không bỏ số liệu hiện tại vừa tải thành công. Danh sách cảnh báo lỗi cũng không được coi là danh sách rỗng. Nếu số liệu hiện tại cũng lỗi, trạng thái **Chưa lấy được dữ liệu mới** và lỗi của lần lấy số liệu được ưu tiên giữ lại.

### Số liệu sai kiểu và chỉ số thiếu

Snapshot hiện tại được kiểm tra trước khi thay số liệu, giờ cập nhật và tư vấn. Quy tắc áp dụng cho `US_AQI`, `PM25`, `PM10`, `NhietDo`, `DoAm`, `TiengOn`:

| Giá trị trong `DuLieu` | Cách xử lý |
|---|---|
| Số hữu hạn; độ ẩm từ 0 đến 100%, chỉ số khác nhiệt độ không âm | Nhận snapshot; nhiệt độ âm và số 0 vẫn hợp lệ |
| `null` hoặc không có trường | Chỉ số thiếu, không điền số 0. Nếu thiếu AQI, xóa tư vấn/phân tích cũ |
| Chuỗi số như `"0"`, chuỗi rỗng, boolean, mảng/object hoặc số tràn thành vô cực | Từ chối toàn bộ snapshot, báo lỗi định dạng và giữ bản đã nhận của cùng địa điểm |
| PM/AQI/tiếng ồn âm hoặc độ ẩm ngoài 0–100% | Từ chối toàn bộ snapshot; không chỉ bỏ riêng giá trị lỗi rồi giữ các phần khác của phản hồi mới |

Nếu lần tải đầu đã sai, các ô và giờ cập nhật vẫn là `—`; nút cập nhật được mở lại để thử. Một snapshot hợp lệ chỉ có dữ liệu thiếu vẫn thay bản trước, nên không dùng lời tư vấn cũ để diễn giải dữ liệu mới.

Biểu đồ có cách xử lý riêng: khi danh sách lịch sử đúng cấu trúc, chỉ những giá trị PM2.5 là số hữu hạn không âm được dùng làm điểm; số 0 được giữ. Giá trị thiếu, chuỗi số, boolean hoặc số âm bị bỏ qua, không tạo điểm bằng 0. Nếu không còn điểm hợp lệ, biểu đồ báo **Chưa có bản ghi PM2.5.** Việc lọc để hiển thị không sửa hàng SQL đã lưu hoặc xác nhận số liệu nguồn chính xác.

Khi phản hồi có `DiaDiem`, snapshot cần object với `MaDiaDiem` dạng chuỗi khớp nơi đang chọn. Hàng lịch sử có `MaDiaDiem` cũng được đối chiếu trước khi vẽ; chỉ một hàng sai nơi sẽ làm cả lịch sử báo lỗi, còn chỉ số hiện tại hợp lệ vẫn được giữ. Phản hồi không kèm mã địa điểm vẫn được đọc theo request đã gửi; giao diện không thể tự xác minh nguồn thuộc nơi nào trong trường hợp này.

Bài `python -B tests/browser/check_dashboard_locations.py` dùng Edge, server tĩnh và API mock ở 1280/390/320 px. Bài thử năm metadata địa điểm sai/hỏng, giữ snapshot cũ, lịch sử trộn nơi, xóa số liệu khi đổi địa điểm và thử lại thành công. Kết quả nằm trong `.runtime/test-results/dashboard-locations-check.json`; không mở SQL/model hoặc gọi nguồn thật.

## Thử cập nhật lại và đổi địa điểm

1. Kiểm tra đúng địa điểm trên danh sách chọn.
2. Khi nút **Cập nhật dữ liệu** dùng được, bấm một lần. Trong lúc tải, nút bị khóa để tránh gửi thêm lượt trùng.
3. Đọc cả số liệu, biểu đồ và chuông. Lấy số liệu hiện tại xong, ứng dụng mới đọc lịch sử và cảnh báo song song. Giới hạn 30 giây áp dụng cho từng yêu cầu, vì vậy cả lượt có thể chờ lâu hơn 30 giây.
4. Nếu đổi địa điểm khi còn đang tải, ứng dụng hủy yêu cầu cũ ở trình duyệt, xóa phần số liệu của nơi trước và chỉ nhận kết quả cho nơi mới. Giờ cập nhật cũ không được mang sang địa điểm mới.

Trình duyệt tự thử cập nhật mỗi 10 phút 5 giây. Bấm cập nhật không bảo đảm nguồn có số đo mới: backend có cache 600 giây riêng từng địa điểm. **Cập nhật gần nhất** là giờ snapshot, khác thời gian của từng nguồn; xem [các trường thời gian](huong-dan-chi-tiet.md#chatbot-xanh-non).

Hết thời gian hoặc hủy ở trình duyệt không xác nhận backend đã dừng thu thập hay ghi SQL. Nếu cần chẩn đoán kết nối, xem [hướng dẫn môi trường](chan-doan-moi-truong.md#khoanh-vùng-lỗi). Không gọi API cập nhật trên database đang sử dụng chỉ để tái hiện lỗi; [API hiện có](api-hien-co.md#địa-điểm-và-dữ-liệu-trả-về) chỉ rõ các route có thể ghi dữ liệu.

## Đọc giờ cập nhật, cảnh báo và xu hướng

Dashboard, chuông cảnh báo, ghi chú NoiseCapture và nhãn biểu đồ hiển thị giờ Việt Nam, kể cả khi trình duyệt dùng múi giờ khác. Chuỗi có `Z` hoặc offset được đổi theo đúng thời điểm; timestamp SQL không có offset được hiểu là giờ Việt Nam. Ví dụ fixture `2025-10-01T17:30:00Z`, `2025-10-02T00:30:00+07:00` và `2025-10-02 00:30:00` đều hiển thị 00:30 ngày 02/10/2025.

Giờ thiếu hoặc không hợp lệ hiển thị `—`; biểu đồ báo **Bản ghi gần nhất chưa có thời gian hợp lệ.** khi bản ghi cuối thiếu giờ đọc được. Không lấy giờ mở trang, tự đổi ngày sai sang tháng kế tiếp hoặc coi số epoch là timestamp hợp lệ. Các chuỗi như `2026-02-29T00:30:00+07:00`, `2025-04-31T00:30:00` và giờ `24:00` đều bị loại. Dashboard cần cả ngày và giờ; ngày đơn `YYYY-MM-DD` không được tự điền thành nửa đêm.

Giờ hiển thị đúng chưa xác nhận nguồn còn mới. **Cập nhật gần nhất** vẫn là giờ snapshot, còn ghi chú tiếng ồn là giờ đo trong nguồn NoiseCapture, có thể thuộc dữ liệu lịch sử. Cách đọc kỳ báo cáo và timestamp gốc trong CSV nằm ở [hướng dẫn báo cáo](lich-su-bao-cao.md#đọc-giờ-báo-cáo-và-đối-chiếu-csv).

### Kiểm tra giờ bằng Node.js và Edge

```powershell
node tests/test_frontend_time.cjs
.\.venv\Scripts\python.exe -B tests/browser/check_dashboard_times.py
```

Bài Node kiểm tra bộ đọc [static/time.js](../static/time.js), không cần Python, trình duyệt hay dịch vụ. Bài Edge cần `requirements-dev.txt` và Microsoft Edge; tự mở server tĩnh ở cổng trống, mock mọi API và chặn HTTPS ngoài. Không dùng `TEST_BASE_URL`, Flask, SQL Server hoặc model.

Mã thoát cần là 0. File `.runtime/test-results/dashboard-times-check.json` có `api: "mock"` và ba kết quả ghép cặp `UTC`/1280 px, `America/Los_Angeles`/390 px, `Asia/Ho_Chi_Minh`/320 px; mỗi kết quả có `cases: 16`, `vietnam_times: true`, `missing_dates_not_invented: true`. Đây là ba cặp kiểm tra, không phải ma trận chín tổ hợp. Bài còn kiểm tra giờ cảnh báo, ghi chú tiếng ồn, nhãn/thuộc tính thời gian và mô tả biểu đồ; không tự chụp ảnh hoặc đánh giá độ mới của nguồn.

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

Bài payload còn kiểm tra ba trường hợp tải thiếu: lịch sử PM2.5 sai cấu trúc, cảnh báo có JSON hỏng, cả hai trả HTTP 503. Mỗi trường hợp phải báo **Chưa tải đủ dữ liệu**, nêu đúng phần lỗi và giữ AQI vừa nhận; bấm **Thử lại** khi nguồn phục hồi phải xóa lỗi và trả trạng thái thành công. Kết quả có `partial_failure_cases: 3`, `retry_clears_partial_error: true`. Bài timeout kiểm tra cùng trạng thái khi hai yêu cầu phụ hết 30 giây bằng đồng hồ ảo (`partial_failure_status: true`).

### Kiểm tra kiểu và phạm vi của chỉ số

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_dashboard_readings.py
```

[Bài số liệu](../tests/browser/check_dashboard_readings.py) dùng cùng môi trường Edge/server tĩnh và API mock ở trên; không mở SQL, nạp model hoặc gọi nguồn thật. File `.runtime/test-results/dashboard-readings-check.json` có `api: "mock"`, kết quả ở 1280, 390 và 320 px; mỗi kết quả cần `invalid_snapshots_rejected: 48` và các mục sau bằng `true`:

| Mục kết quả | Đã kiểm tra |
|---|---|
| `valid_snapshot_preserved` | Snapshot lỗi không thay số liệu, tư vấn và giờ đã nhận; nút cập nhật dùng lại được |
| `zero_and_negative_temperature` | Nhận AQI/độ ẩm bằng 0, nhiệt độ âm và khôi phục với độ ẩm 100% |
| `invalid_history_not_zero` | Lịch sử hỗn hợp chỉ còn hai điểm PM2.5 hợp lệ là 0 và 12; giá trị lỗi không tạo điểm 0 |
| `missing_readings_clear_advice` | Snapshot thiếu chỉ số xóa tư vấn cũ, lịch sử không có điểm hợp lệ hiện trạng thái trống |

Script còn kiểm tra lần tải đầu lỗi, không có lỗi JavaScript và không tràn ngang; chỉ gửi GET đến API mock. Ba ảnh `dashboard-readings-<width>.png` chụp sau khi khôi phục bằng snapshot hợp lệ, không phải ảnh của cả 48 trường hợp lỗi. Mã thoát cần là 0; các giá trị fixture không phải số đo mới.
