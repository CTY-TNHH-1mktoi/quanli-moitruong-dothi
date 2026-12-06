# Gửi và nhận hội thoại Xanh Non

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Hợp đồng dưới đây theo [route chat](../app.py), [validate_chat và stream_reply](../chatbot.py) và [client trình duyệt](../static/chat.js). Các phản hồi mẫu là dữ liệu minh họa giao thức, không phải kết quả từ model thật.

## Yêu cầu JSON

Gửi `POST /api/chat` với `Content-Type: application/json`:

```json
{
  "message": "PM2.5 là gì?",
  "location": "hanoi",
  "history": [],
  "stream": true
}
```

| Trường | Cách xử lý |
|---|---|
| `message` | Chuỗi có nội dung, tối đa 8000 ký tự trước khi bỏ khoảng trắng đầu/cuối |
| `history` | Có thể bỏ để dùng `[]`; phải là mảng tối đa 16 mục, tức 8 lượt hỏi đáp hoàn chỉnh |
| Mỗi mục lịch sử | Object có `role`, `content`; bắt đầu bằng `user`, xen kẽ `assistant`; nội dung không rỗng, tối đa 32768 ký tự mỗi mục |
| `location` | Mã trong `locations.json`; bỏ trường thì dùng `hanoi`; không tự lấy địa điểm từ bộ chọn của một client khác |
| `stream` | Chỉ boolean `true` chọn SSE; thiếu hoặc giá trị khác đi theo phản hồi JSON |
| `learn_from_chat` | Boolean `true` cho phép luồng tích lũy câu hỏi; client web hiện gửi cờ này |

`history: null`, lịch sử lẻ mục hoặc bắt đầu bằng `assistant` đều không hợp lệ. Tổng nội dung yêu cầu vượt 2 MiB theo `Content-Length` trả 413. Giới hạn ký tự nhận vào khác giới hạn token của model; không suy ra toàn bộ lịch sử luôn được đưa vào prompt.

Giao diện giữ tối đa 16 mục lịch sử theo từng địa điểm trong bộ nhớ trang. Tải lại trang mất các lịch sử đó; đóng khung chat chỉ thu gọn. Kho câu hỏi tự học và góp ý lưu riêng ở SQLite tại máy, nên xóa hội thoại trên giao diện không đồng nghĩa với xóa dữ liệu đã gửi vào các kho này. Xem [tự tích lũy câu hỏi](tu-hoc-tu-cau-hoi.md) và [góp ý](hoc-tu-gop-y.md).

Không truyền `learn_from_chat` không phải chế độ tắt mọi lưu trữ: tin nhắn đánh giá như “hữu ích” vẫn có luồng ghi góp ý riêng. Cờ tích lũy không bắt đầu train hoặc đổi trọng số ngay trong yêu cầu chat. Các luồng tích lũy/đánh giá kiểm tra `Origin`; origin ngoài trang đang mở nhận 403.

## JSON và SSE

Với JSON, phản hồi thành công có `reply` và `truncated`. `truncated: true` nghĩa là phần sinh chưa kết thúc tự nhiên; giao diện cho phép viết tiếp bằng lịch sử vừa nhận.

Với SSE, đọc `Content-Type: text/event-stream`. Mỗi khối kết thúc bằng một dòng trống; dữ liệu JSON nằm sau `data:`. Loại sự kiện nằm trong trường JSON `type`, không dùng tên sự kiện SSE `event: delta`. Ví dụ luồng giả lập:

```text
data: {"type":"status","text":"Đang chuẩn bị phản hồi kiểm thử…"}

data: {"type":"delta","text":"Phản hồi kiểm thử."}

data: {"type":"done","reply":"Phản hồi kiểm thử.","truncated":false}

```

| `type` | Client xử lý |
|---|---|
| `status` | Hiện trạng thái từ `text`; không nối vào câu trả lời |
| `delta` | Nối `text` theo thứ tự nhận |
| `done` | Lấy `reply` đầy đủ và `truncated`, kết thúc lượt; không nối thêm `reply` lần nữa |
| `error` | Hiện `loi`, kết thúc lượt lỗi; không coi phần đã nhận là câu trả lời hoàn chỉnh |

Không phải luồng nào cũng có `status`. Bỏ qua dòng chú thích như `: keepalive`. Một khối SSE hoặc một ký tự UTF-8 có thể bị chia giữa các chunk mạng; cần decoder có bộ đệm và chỉ parse JSON sau khi nhận đủ khối. Kết nối đóng mà chưa có `done` hoặc `error` là luồng chưa hoàn tất.

Kiểm tra HTTP trước khi đọc SSE. Sai đầu vào trả 400, đang bận có thể trả 429 trước khi gửi header. JSON thiếu file/thư viện có thể trả 503, lỗi sinh khác trả 500. Nếu lỗi xảy ra sau khi stream đã bắt đầu, HTTP có thể vẫn là 200 và lỗi nằm trong sự kiện `error`; không chờ mã HTTP đổi thành 500. Khi người dùng dừng hoặc ngắt kết nối, server nhận tín hiệu hủy phần sinh còn lại.

## Trạng thái và kiểm tra

`GET /api/chat/status` trả `state`: `cold`, `loading`, `ready`, `error` hoặc `training`. Khi cho phép trò chuyện trong lúc train nền, phản hồi có thể giữ trạng thái runtime kèm `background_training: true`. Đây là trạng thái chatbot, không kiểm tra SQL; `cold` không chứng minh trọng số đã sẵn sàng và `ready` không xác nhận chất lượng câu trả lời.

Chạy `test_chat_stream.py` theo [hướng dẫn offline](kiem-thu-offline.md): kiểm tra tiếng Việt, JSON/SSE, cờ viết tiếp, lỗi, bận và hủy bằng hàm sinh hoặc model/tokenizer giả. Bài Transformers dùng tensor PyTorch nhưng không nạp trọng số. Các kiểm tra giờ nguồn và dự báo là nhóm riêng; chúng không thay cho việc đánh giá câu trả lời từ model thật.
