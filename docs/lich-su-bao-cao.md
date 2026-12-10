# Mở lịch sử báo cáo và kiểm tra sau lỗi lưu

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Chọn đúng địa điểm rồi vào **Báo cáo**. Lịch sử liệt kê các bản đã lưu của địa điểm đó, mới nhất trước; lần mở đầu tải tối đa 10 bản và tự mở bản gần nhất nếu chưa có báo cáo đang xem. Tải lịch sử hoặc bấm **Mở** không tạo báo cáo mới. Cách tạo báo cáo và ý nghĩa thống kê nằm trong [hướng dẫn chi tiết](huong-dan-chi-tiet.md#báo-cáo-phục-vụ-quy-hoạch-và-xử-lý-sự-cố).

## Tải thêm bằng chuột hoặc bàn phím

| Thao tác hoặc tình huống | Kết quả |
|---|---|
| Bấm **Xem thêm báo cáo**, hoặc dùng Tab đến nút rồi Enter | Nối tối đa 10 bản tiếp theo vào danh sách. Báo cáo đang mở vẫn giữ nguyên. |
| Tải thêm xong, focus vẫn ở nút vừa bấm | Focus chuyển đến nút **Mở** của bản đầu tiên vừa thêm và cuộn đến đó. |
| Trang cuối ít hơn 10 bản | Nút **Xem thêm báo cáo** ẩn. Nếu trang cuối rỗng, focus về bản cuối đã tải và thông báo đã tải hết. |
| Người dùng đã chuyển focus hoặc rời mục Báo cáo khi đang chờ | Phản hồi đến muộn không kéo focus về lịch sử. |
| Tải trang kế tiếp lỗi | Các bản đã tải vẫn giữ nguyên, focus chuyển đến **Tải lại lịch sử** nếu người dùng chưa chuyển chỗ. |

Khi trang kế tiếp lỗi, có hai cách tiếp tục:

- Chọn lại **Xem thêm báo cáo** để thử đúng trang vừa lỗi. Vị trí phân trang chỉ tăng sau khi nhận được kết quả thành công.
- Chọn **Tải lại lịch sử** để tải lại từ 10 bản đầu tiên. Thao tác này thay danh sách bằng trang đầu, không nối tiếp vị trí vừa lỗi; báo cáo đang mở vẫn giữ nếu đã có.

Số bản đang hiển thị trong lịch sử không phải số bản ghi môi trường của báo cáo. Đọc mã báo cáo, địa điểm và kỳ ngay trên nội dung đang mở để biết bản nào được dùng khi xuất file. **Tải dữ liệu CSV** chỉ xuất bản đang mở và bị khóa khi bản đó không có bản ghi; **In / Lưu PDF** mở hộp thoại in của trình duyệt, không xuất cả danh sách lịch sử.

## Khi chưa xác nhận được báo cáo đã lưu

Yêu cầu đọc/lưu báo cáo có giới hạn 30 giây ở trình duyệt. Nếu hết thời gian, ứng dụng nhắc **Tải lại lịch sử để kiểm tra báo cáo đã được lưu hay chưa**. Mất phản hồi không xác nhận SQL đã hủy thao tác lưu.

1. Chờ thao tác kết thúc và nút dùng lại được, giữ nguyên địa điểm.
2. Bấm **Tải lại lịch sử** rồi tìm báo cáo theo mã, kỳ và thời gian tạo. Nếu đang xem bản cũ, danh sách tải lại không tự thay nội dung đó; bấm **Mở** bản cần kiểm tra.
3. Chỉ tạo lại khi đã kiểm tra tình trạng lưu. Bấm **Tạo & lưu báo cáo** là yêu cầu tạo bản mới, không phải lệnh tải lại bản vừa gửi.

Nếu hiện **Báo cáo đã lưu, nhưng chưa tải lại được lịch sử**, thao tác tạo đã nhận phản hồi thành công; lỗi nằm ở bước đọc danh sách tiếp theo. Tải lại lịch sử thay vì bấm tạo thêm chỉ để làm mới danh sách.

Mở lại một báo cáo đọc nguyên nội dung đã lưu, không tính lại từ số liệu vừa cập nhật. Bản không có bản ghi vẫn có thể được lưu; đọc ghi chú và số bản ghi trước khi kết luận về môi trường. Xem [hợp đồng API báo cáo](api-hien-co.md#phân-trang-và-kỳ-báo-cáo) để phân biệt đọc danh sách, mở bản đã lưu và tạo bản mới.

## Đọc số bản ghi hợp lệ và thiếu

Khi lập báo cáo mới, PM2.5/PM10 âm, độ ẩm ngoài 0–100% và số không hữu hạn được coi là thiếu ở từng chỉ số. Bản ghi vẫn nằm trong kỳ; chỉ giá trị lỗi trong `DuLieu` của báo cáo thành `null`. PM bằng 0, độ ẩm 0/100% và nhiệt độ âm vẫn được giữ.

| Trường trong JSON báo cáo | Cách đọc |
|---|---|
| `TongQuan.SoBanGhi` | Tổng số bản ghi trong kỳ, gồm cả bản có chỉ số thiếu |
| `ChiSo[].SoBanGhi`, `ChiSo[].SoThieu` | Số giá trị hợp lệ và số thiếu của riêng chỉ số đó; tổng hai số bằng tổng bản ghi trong kỳ |
| `ChiSo[].TrungBinh`, `ChiSo[].TyLeNguongLuuY` | Chỉ tính trên giá trị hợp lệ của chỉ số; không có giá trị thì là `null`. Tiếng ồn không lấy trung bình số học. |
| `ChiSo[].ThayDoi` | Cần ít nhất hai giá trị hợp lệ; chỉ còn một hoặc không có thì là `null` |

Ví dụ fixture có hai bản ghi PM2.5 là `-50` và `50`: tổng vẫn là 2, riêng PM2.5 có 1 hợp lệ, 1 thiếu, trung bình 50 và thay đổi là `null`. Nhóm giờ/ngày chỉ có PM2.5 lỗi cũng có `TrungBinhPM25: null`. Nếu mọi giá trị độ ẩm đều sai, báo cáo không tạo đề xuất độ ẩm từ các giá trị đó.

Quy tắc này không sửa hàng SQL nguồn, giờ hoặc cảnh báo đã lưu, cũng không tính lại báo cáo cũ khi mở. Đọc `GhiChu` và nội dung của đúng bản đang xem; số bản ghi tổng không cho biết từng chỉ số có đủ dữ liệu để tính thống kê hay chưa.

## Có báo cáo trong lịch sử nhưng không mở được

Danh sách lịch sử đọc thông tin tóm tắt; thao tác **Mở** đọc JSON trong `dbo.BaoCaoMT.NoiDung`. Vì vậy danh sách có thể tải được dù nội dung của một bản bị hỏng.

| Phản hồi khi mở | Ý nghĩa |
|---|---|
| 404, `Không tìm thấy báo cáo đã lưu.` | Không có ID ở địa điểm đang chọn, hoặc ID nằm ngoài khoảng `1–2147483647`. |
| 503, `Không đọc được nội dung báo cáo đã lưu. Hãy thử lại sau.` | Có bản ghi nhưng JSON không đọc được, không phải object, chứa số không hữu hạn hoặc có `DiaDiem` sai cấu trúc/khác mã địa điểm của bản ghi SQL. |
| 503, `Không đọc hoặc lưu được báo cáo trong SQL Server. Hãy thử lại.` | Thao tác SQL gặp lỗi; cần kiểm tra kết nối/quyền/schema riêng. |

Khi gặp lỗi nội dung, ghi lại mã báo cáo, địa điểm và thông báo để kiểm tra bản lưu. **Tải lại lịch sử** chỉ đọc lại danh sách; **Tạo & lưu báo cáo** tạo bản mới theo dữ liệu trong kỳ, không sửa hay khôi phục JSON của bản cũ. API không tự tính lại hoặc ghi đè bản lỗi khi mở. Nếu trước đó đang xem một báo cáo khác, mở lỗi vẫn giữ nội dung cũ; kiểm tra mã đang hiển thị trước khi xuất CSV hoặc in.

Bản cũ chưa có trường `DiaDiem` vẫn được mở theo địa điểm của truy vấn SQL. Nếu trường này đã có thì phải là object có `MaDiaDiem` khớp. Các giá trị thiếu và thời gian đã lưu được giữ nguyên; không lấy số liệu mới để điền vào bản cũ. Kết quả `/api/health` là 200 cũng không xác nhận JSON báo cáo còn đọc được.

## Kiểm tra bằng dữ liệu giả lập

Chạy từ thư mục gốc repo. Bài Edge cần Python, `requirements-dev.txt` và Microsoft Edge; bài unittest cần thư viện trong `requirements.txt`:

```powershell
.\.venv\Scripts\python.exe -B tests/browser/check_report_pagination.py
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_environment_reports.py -v
```

Bài Edge tự mở server tĩnh ở cổng trống, giả lập mọi API, chặn HTTPS ngoài và chỉ gửi GET đến API mock. Không cần ứng dụng ở cổng 5000, SQL Server hoặc model. Kết quả mong đợi là mã thoát 0 và `.runtime/test-results/report-pagination-check.json` có `api: "mock"`, các mục sau đều `true` ở 1280, 390 và 320 px:

| Mục kết quả | Đã kiểm tra |
|---|---|
| `keyboard_paging` | Enter tải thêm, focus vào bản đầu vừa thêm |
| `last_page_focus` | Trang cuối ít mục hoặc rỗng vẫn có focus đúng |
| `error_retry_offset` | Giữ danh sách và thử lại đúng vị trí sau lỗi |
| `retry_focus` | Lỗi đưa focus đến nút tải lại; tải lại từ trang đầu |
| `late_response_keeps_focus` | Không giành lại focus khi người dùng đã chuyển chỗ |
| `no_overflow` | Trang không tràn ngang ở các chiều rộng đã thử |

Ảnh `report-pagination-1280.png`, `report-pagination-390.png` và `report-pagination-320.png` nằm cùng thư mục kết quả. Trong `test_environment_reports.py`, `ReportAnalysisTests` dùng dữ liệu cố định để kiểm tra mẫu số thống kê, bụi âm/độ ẩm sai thành thiếu, biên 0/100, giữ nhiệt độ âm và không tạo đề xuất từ độ ẩm sai. `ReportRouteTests` thay repository bằng mock. `StoredReportTests` chạy mã đọc repository thật với kết nối/hàng SQL giả và chặn chuẩn bị schema: kiểm tra JSON hỏng, số không hữu hạn, sai địa điểm, đóng kết nối, bản cũ thiếu địa điểm và giữ nguyên số liệu/giờ đã lưu. Nhóm route còn kiểm tra ID ngoài khoảng SQL không gọi repository. Lệnh cần kết thúc với `OK`; ghi riêng lỗi hoặc skip nếu có.

Hai bài không xác nhận SQL thật đã lưu được báo cáo khi mất kết nối. Bài phân trang không bấm tạo, tải CSV hoặc mở hộp thoại in; các thao tác đó được mô tả theo [static/reports.js](../static/reports.js), không tính là đã thử chỉ vì bài phân trang qua. Xem [cách ghi kết quả của lần chạy](kiem-thu-trinh-duyet.md#đọc-và-ghi-kết-quả).
