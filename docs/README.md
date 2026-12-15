# Tài liệu dự án

[Về trang giới thiệu](../README.md)

## Cài đặt và sử dụng

| Tài liệu | Nội dung |
|---|---|
| [Hướng dẫn chi tiết](huong-dan-chi-tiet.md) | Cài đặt, biến môi trường, API, bản đồ, báo cáo và kiểm thử |
| [Chẩn đoán môi trường](chan-doan-moi-truong.md) | Kiểm tra interpreter, driver, file thiếu và con trỏ LFS trước khi chạy |
| [API hiện có](api-hien-co.md) | Tham số, phân trang, mã lỗi và những route có thể ghi SQL |
| [Menu điều hướng](dieu-huong-menu.md) | Vòng Tab, đóng menu, Quay lại/Tiến và focus khi đổi kích thước màn hình |
| [Tìm địa điểm và thử lại danh mục](tim-dia-diem.md) | Tìm không dấu, chọn bằng bàn phím và khôi phục sau lỗi tải danh mục |
| [Định vị gần nhất](dinh-vi-gan-nhat.md) | Quyền vị trí, khoảng cách tham chiếu, chọn thủ công và bài Edge trên server tĩnh riêng |
| [Dashboard khi tải lỗi](dashboard-khi-tai-loi.md) | Giữ số liệu cũ, lỗi riêng từng phần, thử lại và hủy khi đổi địa điểm |
| [Lớp màu bản đồ AQI](ban-do-khong-khi.md) | Lưới lỗi, lớp cũ, ô thiếu/giá trị 0 và kiểm tra canvas bằng API mock |
| [Lịch sử báo cáo](lich-su-bao-cao.md) | Phân trang, focus bàn phím, giờ Việt Nam/CSV và kiểm tra tình trạng lưu sau lỗi |
| [Thống kê báo cáo](thong-ke-bao-cao.md) | Kỳ lùi, trung bình theo bản ghi, hai mẫu số cảnh báo và giới hạn mức ưu tiên |
| [Xuất CSV và in báo cáo](xuat-bao-cao.md) | 17 cột CSV, dữ liệu thiếu, nháy kép/công thức và phạm vi bản đang mở |
| [Kiểm tra offline](kiem-thu-offline.md) | Chọn nhóm mock, chạy Edge trên server tĩnh và hiểu giới hạn kết quả |
| [Kết nối và giao dịch SQL](kiem-thu-ket-noi-sql.md) | Đóng kết nối khi lỗi, thử lại schema và cache sau commit bằng mock |
| [Dữ liệu nguồn và cache](kiem-thu-du-lieu-nguon.md) | Snapshot SQL hỏng, giờ tương lai, lô AQI lỗi và giữ cache tiếng ồn cũ |
| [Trạng thái Random Forest](phan-loai-random-forest.md) | Năm đầu vào, nhãn RF độc lập với US AQI và kiểm tra thiếu dữ liệu khi không có model |
| [Tiếng ồn NoiseCapture](tieng-on-noisecapture.md) | Lọc ô theo địa điểm, metadata lịch sử, tổng hợp năng lượng và cache khi tải lỗi |
| [Xu hướng PM2.5](xu-huong-pm25.md) | Điểm lịch sử, khoảng cách bản ghi, nhãn tăng/giảm và kiểm tra giờ bằng mock |
| [Cảnh báo và lịch sử](canh-bao.md) | Số trên chuông, phạm vi bản lưu, ngưỡng vận hành và fixture không ghi SQL |
| [Kiểm tra trình duyệt](kiem-thu-trinh-duyet.md) | Chọn script theo server, mạng và nơi ghi dữ liệu; đọc ảnh/JSON kết quả |
| [Đóng góp mã nguồn](../CONTRIBUTING.md) | Nhánh thành viên, cách kiểm tra và mở PR |
| [Phân tích và thiết kế hệ thống](system-analysis-design/BAO_CAO_TONG_HOP.md) | Chức năng, kiến trúc, dữ liệu và sơ đồ hệ thống |

## Xanh Non

| Tài liệu | Nội dung |
|---|---|
| [Giao tiếp chat](giao-tiep-chat.md) | JSON/SSE, giới hạn lịch sử, trạng thái và cách xử lý lỗi giữa luồng |
| [Dữ liệu và LoRA](../data/xanhnon/README.md) | Nguồn hội thoại, kiến thức tham chiếu và chuẩn bị dữ liệu |
| [Tiêu chí Xanh Non](tieu-chi-xanhnon.md) | Mục tiêu hội thoại và điều kiện đánh giá |
| [Học từ góp ý](hoc-tu-gop-y.md) | Ghi nhận, duyệt và sử dụng góp ý |
| [Học từ câu hỏi mới](tu-hoc-tu-cau-hoi.md) | Câu hỏi có nguồn và câu hỏi chờ bổ sung dữ liệu |
| [Huấn luyện dữ liệu cảm biến](huan-luyen-du-lieu-cam-bien.md) | Chuẩn bị dữ liệu và kiểm tra mô hình thử nghiệm |

## Tài liệu lịch sử

[Thư mục archive](archive/README.md) lưu các báo cáo phục hồi, kết quả kiểm thử và kế hoạch cũ. Các con số trong đó thuộc lần kiểm tra được ghi trong tài liệu.

Các file ảnh/PDF phục vụ kiểm tra dàn trang ở `system-analysis-design/qa/` là bản xuất của báo cáo. Mã dựng báo cáo và sơ đồ nằm trong `system-analysis-design/`; chúng không tham gia chạy ứng dụng web.
