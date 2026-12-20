# Kiểm tra dữ liệu dự báo cho Xanh Non

Luồng chat đọc dự báo bằng `chat_air_data.py` và `chat_weather_data.py`, tách khỏi lần cập nhật bảng giám sát. Những lần đọc này không ghi bản ghi giám sát mới.

- Câu hỏi dự báo không khí/thời tiết đi thẳng tới nguồn dự báo, không đọc số hiện tại từ SQL, chuẩn bị schema hay gọi thêm nguồn không khí hiện tại để dựng snapshot. Khi người dùng chuyển về “bây giờ”, chat lại chọn luồng dữ liệu hiện tại.
- Khoảng giờ dùng múi giờ Việt Nam. “Sáng ngày kia” và “ngày kia vào buổi sáng” cùng chọn 05:00 đến trước 12:00; giờ cụ thể ưu tiên hơn tên buổi. Câu nối tiếp giữ địa điểm từ câu hỏi của người dùng, không lấy số trong câu trả lời cũ làm dữ liệu nguồn.
- `FORECAST_DAYS = 5` được dùng chung cho yêu cầu không khí, thời tiết và giới hạn cửa sổ chat: phần còn lại của hôm nay cùng bốn ngày kế tiếp theo giờ Việt Nam, không phải 120 giờ tính từ lúc hỏi. Ngày ngoài khoảng hoặc buổi hôm nay đã qua được hỏi lại trước khi gọi nguồn; giờ cuối của ngày thứ năm vẫn dùng được nếu nguồn có đủ dữ liệu.
- Mỗi giờ trong khoảng hỏi phải có đúng một mẫu ở đầu giờ. Thiếu giờ, trùng giờ hoặc lệch phút/giây/phần giây thì không tóm tắt khoảng đó thành dự báo đầy đủ. Timestamp có offset được đối chiếu theo cùng thời điểm; mẫu đảo thứ tự được sắp lại, không đổi giá trị.
- Nguồn không khí phải có đơn vị `USAQI` cho `us_aqi` và `μg/m³` (hoặc ký tự tương đương `µg/m³`) cho PM2.5/PM10 ở cả `current_units` và `hourly_units`. Đây là các nhãn trong [SDK Open-Meteo](https://github.com/open-meteo/sdk/blob/main/swift/Sources/OpenMeteoSdk/Unit.swift), được đối chiếu ngày 05/12/2026. Xem thêm [cấu trúc JSON của nguồn](https://open-meteo.com/en/docs/air-quality-api). Payload thiếu/sai đơn vị hoặc mảng không khớp không được lưu vào cache chat.
- Số 0 hợp lệ được giữ nguyên. PM thiếu vẫn là `null`, không dùng PM suy ra AQI. Nhiệt độ có thể âm; độ ẩm tương đối chỉ hợp lệ từ 0 đến 100%. Độ ẩm ngoài khoảng được báo thiếu và bỏ khỏi chứng cứ gửi mô hình; snapshot nguồn không bị sửa.
- Dự báo thời tiết kiểm tra riêng nhiệt độ và độ ẩm. Khi một chỉ số thiếu hoặc sai ở bất kỳ giờ nào trong khoảng hỏi, bot vẫn trả chỉ số còn đầy đủ và nêu rõ phần thiếu. Không lấy số hiện tại điền vào giờ dự báo; lưới giờ thiếu/trùng vẫn làm cả khoảng không dùng được. Payload sai đơn vị hoặc kích thước mảng vẫn bị từ chối trước khi cache.
- “PM2.5 mai bao nhiêu?” dùng riêng mảng `pm2_5`, trả khoảng nồng độ `µg/m³`; PM10 dùng `pm10`. Hỏi cả AQI và PM thì mỗi chỉ số giữ số và đơn vị riêng. Các khoảng thấp–cao là theo những giờ đã chọn, không phải trung bình cả ngày hoặc mức đạt quy chuẩn. Chỉ phần US AQI có phân loại AQI và hướng dẫn hoạt động; thiếu AQI thì không suy ra lời khuyên chạy bộ từ nồng độ PM.
- Khi hỏi nhiều chỉ số không khí, bot giữ từng chỉ số có đủ dữ liệu hợp lệ ở mọi giờ đã chọn và nói rõ chỉ số còn thiếu. Ví dụ AQI đủ nhưng PM2.5 thiếu thì vẫn trả AQI; PM đủ nhưng AQI thiếu thì vẫn trả nồng độ, đồng thời nói chưa đủ dữ liệu để khuyên hoạt động ngoài trời nếu người dùng đang hỏi lời khuyên. Không lấy số hiện tại hoặc chỉ số không được hỏi để bù vào. Lưới giờ thiếu/trùng vẫn làm toàn bộ khoảng không dùng được.
- Số giờ/phút/ngày tương đối quá lớn được hỏi lại về thời điểm trong phạm vi hỗ trợ, thay vì trả lỗi chuyển số ở JSON hoặc SSE. Số 0 đứng trước không đổi giá trị của khoảng thời gian. Chuỗi số vượt giới hạn chuyển đổi được xử lý trước khi gọi nguồn.
- Giờ có tên buổi được đổi sang giờ 24 giờ: “7 giờ tối” chọn mẫu 19:00, “12 giờ đêm” chọn 00:00, “12 giờ trưa” chọn 12:00. Phút vẫn được giữ trong ngữ cảnh, còn dữ liệu nguồn được chọn theo giờ. Đại từ “tôi” sau giờ không được hiểu thành “tối”; dạng không dấu `7 gio toi` được hiểu là 19:00.
- Câu đổi cả nơi và thời điểm như “Còn Đà Nẵng sáng mai?” giữ chủ đề trước, thay địa điểm và ngày. Buổi mới bỏ giờ cũ; đổi riêng ngày vẫn giữ giờ đã chốt. “Cuối tuần tới” chỉ đổi ngày, không phải buổi tối. “Bây giờ” bỏ ngày/giờ dự báo cũ. Câu có chủ đề mới không dùng cơ chế kế thừa này.
- Quy tắc bỏ giờ cũ cũng áp dụng khi giữ nguyên địa điểm, đổi chỉ số hoặc đang chọn lại chủ đề. Sau “AQI Đà Nẵng ngày mai lúc 19h”, câu “Còn sáng mai?” dùng cả khoảng sáng; “Còn độ ẩm sáng mai?” đổi sang độ ẩm buổi sáng. Nếu trước đó hỏi cả thời tiết và AQI, câu hỏi làm rõ chủ đề cũng bỏ 19h. “Còn ngày kia?” vẫn giữ 19h; “Còn sáng mai lúc 9h?” ưu tiên giờ 9h vừa nêu.
- Timestamp nguồn ở biên năm gây tràn khi đổi múi giờ, hoặc có phần giây dài hơn sáu chữ số, không được dùng làm mẫu dự báo. Không cắt phần giây thành đầu giờ để lấp chỗ thiếu. Mẫu không đọc được ở ngoài khoảng hỏi không làm hỏng những giờ hợp lệ đã đủ trong khoảng đó.

## Khi thời điểm cần hỏi lại

Với câu hỏi có giờ cụ thể, chat chỉ tra một mốc giờ mỗi lượt. Câu hỏi theo ngày hoặc buổi vẫn dùng khoảng giờ nêu trên. Trước khi gọi nguồn, bot kiểm tra cả chuỗi thời gian, giữ dấu và phần lẻ để tránh chọn nhầm giờ:

| Câu hỏi | Kết quả cần có |
|---|---|
| `AQI -2 giờ nữa?`, `Nhiệt độ 1,5 giờ nữa?` | Hỏi lại thời điểm trong phạm vi hỗ trợ; không đổi thành 2 hoặc 5 giờ tới |
| `AQI mai lúc 7h300?`, `Nhiệt độ mai lúc 7:3?` | Yêu cầu giờ hợp lệ từ 00:00 đến 23:59; không bỏ giờ lỗi để trả cả ngày |
| `AQI mai lúc 7h30:20?`, `Nhiệt độ mai lúc 07:30.5?` | Hỏi lại giờ; không cắt phần giây hoặc phần lẻ để lấy 07:30 |
| `AQI mai lúc 7h-30?`, `Độ ẩm mai lúc 7h 1 / 2?` | Hỏi lại giờ; không đổi phút có dấu hoặc phân số thành 00 hay 01 phút |
| `AQI mai từ 7h đến 9h?`, `Nhiệt độ mai 7h-9h?` | Yêu cầu chọn một giờ hoặc một buổi; chưa tra khoảng có nhiều mốc giờ, không lấy riêng mốc đầu |
| `AQI 2 giờ nữa hay 4 giờ nữa?`, `Nhiệt độ 1 ngày nữa và 2 ngày nữa?` | Yêu cầu chọn một thời điểm; chưa lấy riêng khoảng tương đối đầu tiên |
| `AQI hôm nay và mai?`, `Nhiệt độ từ mai đến ngày kia?` | Yêu cầu chọn một ngày; chưa trả nhiều ngày hoặc tự chọn một ngày trong câu |
| `AQI sáng và chiều mai?`, `Nhiệt độ sáng mai hay chiều?` | Yêu cầu chọn một buổi; không lấy riêng buổi đứng sát ngày |
| `AQI mai hay 2 giờ nữa?`, `Nhiệt độ 2 giờ nữa lúc 19h?` | Yêu cầu chốt một thời điểm; chưa tự chọn hoặc ghép khoảng tương đối với ngày/giờ cố định |
| `AQI mai lúc 7h30?`, `AQI mai lúc 07 : 30?` | Dùng mẫu theo giờ 07:00; không mô tả nguồn có độ phân giải từng phút |

Thời gian tương đối nhận số nguyên từ 0 đến 1.000 hoặc chữ “một”, “hai”, “ba”, đồng thời phải nằm trong cửa sổ năm ngày nêu trên. Số có dấu, phần thập phân hoặc phân số như `1 / 2 giờ nữa` được hỏi lại. Dấu và dấu phân cách không bị xóa trước bước kiểm tra, kể cả khi người dùng chỉ nói “Còn 1,5 giờ nữa?” hoặc đổi chỉ số.

Nếu một câu có nhiều cụm “giờ nữa”, “phút nữa” hoặc “ngày nữa”, bot yêu cầu chọn một thời điểm trước khi chọn nguồn. Quy tắc cũng áp dụng khi hai cụm trùng nhau, khi một cụm sai dạng, khi hỏi cả thời tiết và AQI, hoặc khi nối tiếp “Còn Hà Nội 2 giờ nữa hay 4 giờ nữa?”. Bot chưa tự cộng, so sánh hay chọn một trong các khoảng này. Một cụm hợp lệ như “hai giờ nữa” vẫn được tính từ giờ Việt Nam lúc hỏi.

Các câu chứa nhiều cụm ngày như “hôm nay và mai”, “mai hay ngày kia” hoặc “mai hoặc cuối tuần” cũng được hỏi lại trước khi chọn dữ liệu. Câu nối tiếp giữ nguyên các lựa chọn, không ghép thêm ngày hay giờ cũ; áp dụng cả khi đổi địa điểm/chỉ số hoặc trước đó hỏi cả thời tiết và AQI. Cụm ngày lặp vẫn cần chốt lại; “cây mai”, “hoa mai” không tính là ngày mai.

Với nhiều tên buổi như “sáng và chiều mai” hoặc “từ sáng đến tối mai”, bot hỏi chọn một buổi trước khi lấy dự báo. “Tôi”, “đổi sang”, “ánh sáng” và “cuối tuần tới” không được đếm thành tên buổi. Một buổi hợp lệ vẫn chọn khoảng giờ đã nêu; một giờ cụ thể kèm tên buổi như “7 giờ sáng” vẫn chọn mẫu 07:00.

Một khoảng tương đối xuất hiện cùng ngày, buổi hoặc giờ cố định cũng cần chốt lại, kể cả khi hai cách nói có thể trùng thời điểm. Bot chưa tự suy ra chúng tương đương. Nếu chưa chốt mà chỉ đổi sang “Còn độ ẩm?”, các lựa chọn thời gian vẫn được giữ và bot hỏi lại; sau khi nêu đầy đủ một ngày/buổi hợp lệ, bot dùng chỉ số và địa điểm đã chọn.

Một thời gian tương đối mới ở lượt sau thay ngày/giờ cũ: sau “AQI Đà Nẵng mai lúc 19h”, câu “Còn 2 giờ nữa?” tính từ giờ Việt Nam lúc hỏi, không mang theo ngày mai hay 19h. Quy tắc cũng áp dụng khi đổi chỉ số, đổi nơi hoặc đang chọn giữa thời tiết và không khí. Chọn lại “Chiều mai” sau câu có nhiều buổi bỏ toàn bộ buổi và giờ chưa chốt trước đó.

Câu nối tiếp có giờ lỗi hoặc nhiều mốc giờ không được lấy giờ đã chốt trước đó để thay vào. Điều này cũng áp dụng sau câu hỏi có cả thời tiết và AQI, hoặc khi đổi địa điểm. Bot hỏi lại thời gian trước khi chọn nguồn; không đọc SQL, gọi API dự báo hay dùng số trong câu trả lời cũ để trả lời các trường hợp này. Các bài JSON/SSE bên dưới kiểm tra cùng kết quả qua cả hai cách nhận phản hồi.

Nếu chưa chốt thời gian mà chỉ đổi chỉ số hoặc địa điểm, bot tiếp tục hỏi lại. Ví dụ sau “AQI Đà Nẵng mai lúc 7h300?” hoặc “mai từ 7h đến 9h?”, câu “Còn độ ẩm?” không được đổi thành dự báo cả ngày. Khi đổi sang Hà Nội, các phần `07:30.5`, `-2 giờ nữa` hoặc `1 / 2 giờ nữa` vẫn được giữ để kiểm tra, không chuẩn hóa thành giờ hay khoảng dương khác. Bài `tests/test_chat_pending_time_context.py` kiểm tra JSON/SSE, ngăn SQL/HTTP/model và xác nhận có thể chọn lại ngày/giờ hợp lệ ở lượt sau.

Với câu đổi địa điểm có phút sai dạng, phần giờ được tách trước bước chuẩn hóa tên nơi. Ví dụ sau “AQI Đà Nẵng mai lúc 19h bao nhiêu?”, câu “Còn Hà Nội mai lúc 7h30:20?” phải nhận yêu cầu nhập giờ hợp lệ, không rơi sang model hoặc dùng 19h cũ. Các bài kiểm tra chặn SQL, HTTP và model để phát hiện việc chọn nhầm luồng này.

## Dữ liệu hiện tại thiếu từng chỉ số

Cache phải có giờ cập nhật hợp lệ để được coi là mới. Thiếu giờ, chỉ có ngày, sai định dạng, ở tương lai hoặc đã đủ 600 giây đều được đánh dấu cũ. Timestamp không có offset được hiểu theo múi giờ Việt Nam; có offset thì giữ đúng thời điểm đó. Đây là kiểm tra tuổi snapshot, không xác nhận độ mới của thời gian đo trong nguồn.

Giờ snapshot và giờ nguồn dùng chung bộ đọc: ngày dạng `YYYY-MM-DD`, phân cách `T` hoặc dấu cách, có giờ/phút; giây và tối đa sáu chữ số phần giây là tùy chọn. Offset dạng `Z` hoặc `±HH:MM` phải có giờ dưới 24, phút dưới 60. Ngày theo tuần, phân cách lạ, phần giây dài hơn hoặc offset như `+06:60` bị bỏ qua thay vì tự chuẩn hóa. Chuỗi hợp lệ vẫn giữ nguyên trong chứng cứ; không sửa timestamp hay số liệu gốc. Cache sai giờ mang nhãn cũ, chỉ thử lấy lại không khí khi câu hỏi cần nguồn đó.

Khi thiếu đúng chỉ số không khí người dùng đang hỏi, chat thử lấy lại nguồn dù AQI khác còn mới. Nguồn có PM hợp lệ nhưng thiếu AQI vẫn dùng được phần PM; giá trị không hợp lệ được giữ là thiếu, không lấy số AQI/PM của lần cũ điền vào phần vừa lấy. Làm mới không khí không biến nhiệt độ/độ ẩm cũ thành hiện tại. Nếu nguồn lỗi hoặc toàn bộ chỉ số không khí đều thiếu, snapshot cũ vẫn mang trạng thái cũ.

Phần `current` của luồng lấy không khí chỉ đọc phải có `current.time` hợp lệ, không ở tương lai và chưa đủ 3.600 giây. Đây là ngưỡng chấp nhận của chat, không phải cam kết độ trễ của nguồn. Kiểm tra lại tuổi nguồn mỗi lần dùng, kể cả khi payload còn trong cache 600 giây; `LayLuc` không thay thế giờ nguồn. Điều kiện áp dụng cả khi hỏi riêng một thành phố khác. Phần hiện tại không đạt điều kiện thì giữ snapshot cũ cùng nhãn cũ hoặc báo chưa lấy được; dự báo `hourly` hợp lệ vẫn dùng được và payload gốc được giữ nguyên. Việc này không bổ sung giờ nguồn còn thiếu cho bản ghi SQL cũ; tuổi snapshot SQL vẫn được kiểm tra riêng như mô tả ở trên.

Khi khôi phục bản ghi SQL, JSON chi tiết hỏng, quá sâu, sai cấu trúc hoặc sai địa điểm được bỏ qua; chat chỉ dùng các cột số liệu của cùng bản ghi và giữ giờ lưu. Không lấy AQI hoặc giờ nguồn từ chi tiết không hợp lệ. Số nguyên quá lớn gây tràn khi kiểm tra tính hữu hạn được coi là thiếu trong ngữ cảnh, câu trả lời hiện tại và dự báo thời tiết.

Nếu cache hoặc bản ghi SQL có `ThoiGianNguonKhongKhi` hoặc `ThoiGianNguonThoiTiet`, chat kiểm tra từng giờ nguồn theo ngưỡng 3.600 giây. Giờ sai, ở tương lai hoặc hết hạn thì chat bỏ các chỉ số của nguồn tương ứng trong bản sao dùng cho hội thoại. Với không khí, chat thử lấy lại khi được hỏi. Giờ nguồn hợp lệ có thể dùng `T`, `t` hoặc khoảng trắng giữa ngày và giờ. Bản ghi cũ thiếu trường giờ nguồn vẫn được kiểm tra theo giờ lưu của snapshot.

Cache bộ nhớ cũng cần snapshot dạng object, `DiaDiem.MaDiaDiem` khớp và `DuLieu` dạng object. Cache hoặc snapshot mặc định sai cấu trúc được bỏ qua để khôi phục bản ghi SQL đúng địa điểm khi câu hỏi cần số liệu hiện tại. Câu xã giao và dự báo không đọc SQL để bù cache hỏng; không mang địa điểm hay số liệu của cache sai nơi vào ngữ cảnh.

Khi hỏi thời tiết hiện tại tại địa điểm đang chọn, nếu chỉ nhiệt độ hoặc độ ẩm hợp lệ thì bot giữ phần đó và nêu phần chưa có số đo. Số 0 và nhiệt độ âm vẫn hợp lệ. Hỏi riêng nhiệt độ không kéo thêm cảnh báo thiếu độ ẩm; thiếu cả hai thì báo chưa có số liệu thời tiết. Snapshot cũ vẫn được báo cũ trước khi trả lời về hiện tại.

## Chọn bài kiểm tra

| File trong `tests/` | Điều kiện kiểm tra |
|---|---|
| `test_chat_snapshot_freshness.py` | Thiếu/sai giờ, timestamp Việt Nam/UTC tương đương, quá hạn và giờ tương lai |
| `test_chat_partial_air.py` | PM thiếu khi AQI còn mới, nguồn thiếu AQI, số 0, số lỗi, câu nối tiếp và thời tiết cũ |
| `test_chat_forecast_isolation.py` | Chặn SQL/schema và lần lấy không khí hiện tại cho dự báo; giữ địa điểm, JSON/SSE và chuyển về hiện tại |
| `test_chat_pm_forecast.py` | Tách nồng độ PM khỏi AQI, giờ thiếu/trùng, UTC đảo thứ tự, thiếu dữ liệu và JSON/SSE |
| `test_chat_forecast_grid.py`, `test_chat_air_source.py` | Lưới giờ đầy đủ và đơn vị/mảng của nguồn không khí |
| `test_chat_forecast_periods.py`, `test_chat_humidity_context.py` | Buổi/ngày trong câu nối tiếp và giới hạn độ ẩm |
| `test_chat_saved_data.py` | JSON SQL hỏng/quá sâu, sai cấu trúc hoặc địa điểm; dùng cột cùng bản ghi, giữ giờ cũ và JSON/SSE |
| `test_chat_numeric_limits.py` | Số nguyên quá lớn trong ngữ cảnh/hiện tại/dự báo; số 0, nhiệt độ âm, độ ẩm biên và JSON/SSE |
| `test_chat_partial_weather.py` | Giữ chỉ số dự báo đủ giờ, nêu chỉ số thiếu, giữ địa điểm/đơn vị, JSON/SSE và lưới giờ lỗi |
| `test_chat_current_weather_missing.py` | Thời tiết hiện tại thiếu một hoặc cả hai chỉ số; số 0, nhiệt độ âm, độ ẩm sai và JSON/SSE |
| `test_chat_partial_air_forecast.py` | AQI/PM thiếu riêng từng chỉ số, chỉ khuyên hoạt động khi đủ AQI, giữ nồng độ/địa điểm và JSON/SSE |
| `test_chat_memory_snapshot.py` | Cache bộ nhớ/snapshot mặc định sai cấu trúc, khôi phục SQL đúng nơi, câu xã giao không đọc SQL và JSON/SSE |
| `test_chat_relative_time_limits.py` | Chuỗi số thời gian quá dài, số 0 đứng trước, hỏi lại thời điểm qua JSON/SSE mà không gọi nguồn |
| `test_chat_relative_time_tokens.py` | Giữ dấu/phần lẻ/phân số của thời gian tương đối; hỏi lại qua JSON/SSE và câu nối tiếp trước khi gọi nguồn |
| `test_chat_malformed_clocks.py` | Giờ/phút quá dài, sai định dạng hoặc có phần lẻ; giữ lỗi qua câu nối tiếp, hỏi giờ hợp lệ qua JSON/SSE |
| `test_chat_clock_minutes.py` | Giữ trọn phút có dấu/phân số/phần giây; không lấy tiền tố hợp lệ; giờ có khoảng trắng, câu đổi nơi và JSON/SSE |
| `test_chat_multiple_clocks.py` | Khoảng giờ, nhiều lựa chọn hoặc mốc lặp; hỏi lại trước khi chọn giờ đầu, kể cả khi đổi chỉ số/địa điểm và qua JSON/SSE |
| `test_chat_multiple_relative_times.py` | Nhiều khoảng giờ/phút/ngày tương đối, mốc lặp hoặc sai dạng; giữ yêu cầu qua ngữ cảnh và hỏi lại trước SQL/nguồn/model qua JSON/SSE |
| `test_chat_multiple_dates.py` | Nhiều ngày, khoảng ngày, câu nối tiếp đổi nơi/chỉ số và JSON/SSE hỏi chọn ngày trước nguồn; giữ một ngày hợp lệ và không nhầm cây/hoa mai |
| `test_chat_multiple_day_periods.py` | Nhiều buổi cùng ngày, hỏi lại qua JSON/SSE và câu nối tiếp; không nhầm đại từ, hướng chuyển đổi hay ánh sáng với tên buổi |
| `test_chat_mixed_time_references.py` | Khoảng tương đối đi kèm ngày/buổi/giờ cố định; thay thời gian cũ, giữ lựa chọn khi đổi chỉ số và dùng đúng nơi sau khi chốt; JSON/SSE trước nguồn |
| `test_chat_clock_period.py` | Giờ sáng/chiều/tối/đêm, phân biệt “tôi”, dạng có dấu/không dấu và JSON/SSE chọn mẫu 19:00 |
| `test_chat_place_time_followup.py` | Đổi nơi kèm ngày/buổi/giờ, giữ giờ khi chỉ đổi ngày, bỏ giờ cũ khi đổi buổi và không kế thừa chủ đề mới |
| `test_chat_timestamp_limits.py` | Timestamp tràn ngày khi đổi offset, phần giây quá dài, payload không bị sửa và JSON/SSE báo thiếu dự báo |
| `test_chat_current_air_time.py` | Giờ nguồn hiện tại thiếu/sai/cũ/tương lai, biên một giờ, UTC tương đương, kiểm tra lại tuổi và giữ dự báo độc lập |
| `test_chat_period_replacement.py` | Đổi buổi bỏ giờ cũ khi nối tiếp, đổi chỉ số và chọn chủ đề; đổi riêng ngày giữ giờ, giờ mới ưu tiên và JSON/SSE |
| `test_chat_clock_validation.py` | Cache sai định dạng, offset sai thành phần, giờ Việt Nam/UTC tương đương, chứng cứ nguồn và JSON/SSE không gọi số cũ là hiện tại |
| `test_chat_forecast_horizon.py` | Biên hôm nay cộng bốn ngày, giờ cuối còn hỗ trợ, buổi đã qua và JSON/SSE hỏi lại trước khi gọi nguồn |

Chạy từng file bằng `python -m unittest discover -s tests -p <tên-file>`, rồi chạy các bài hồi quy dữ liệu không khí, thời tiết, ngữ cảnh và giờ nguồn liên quan. Ví dụ:

```powershell
python -B -m unittest discover -s tests -p test_chat_snapshot_freshness.py -v
python -B -m unittest discover -s tests -p test_chat_partial_air.py -v
python -B -m unittest discover -s tests -p test_chat_forecast_isolation.py -v
python -B -m unittest discover -s tests -p test_chat_pm_forecast.py -v
```

Khi sửa bộ đọc thời gian, chạy thêm hai nhóm sau: mẫu `test_chat_*clocks.py` chọn cả bài giờ sai và nhiều mốc giờ; mẫu `test_chat_relative_time*.py` chọn cả giới hạn số và cách giữ phần số trong ngữ cảnh.

```powershell
python -B -m unittest discover -s tests -p 'test_chat_*clocks.py' -v
python -B -m unittest discover -s tests -p 'test_chat_relative_time*.py' -v
python -B -m unittest discover -s tests -p test_chat_clock_minutes.py -v
python -B -m unittest discover -s tests -p test_chat_multiple_relative_times.py -v
python -B -m unittest discover -s tests -p test_chat_multiple_dates.py -v
python -B -m unittest discover -s tests -p test_chat_multiple_day_periods.py -v
python -B -m unittest discover -s tests -p test_chat_mixed_time_references.py -v
```

Các trường hợp kiểm thử dùng dữ liệu giả lập, SQL/API mock và kiểm tra JSON/SSE qua Flask test client; không chứng minh chất lượng câu trả lời sinh bằng model thật, khả năng truy cập API ngoài hay kết nối SQL Server thật. Không cần khởi động ứng dụng, worker thu thập hoặc trainer để chạy các trường hợp này.
