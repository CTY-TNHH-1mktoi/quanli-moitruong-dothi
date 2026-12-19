# Đóng góp mã nguồn

## Nhánh làm việc

Dùng lại nhánh của thành viên, mở PR vào `main`:

| Tài khoản | Nhánh |
|---|---|
| `trkiennn` | `member/trinh-kien` |
| `tadangduong1504-art` | `member/tadangduong1504-art` |
| `247480201033-code` | `member/247480201033-code` |
| `trxyan` | `member/trxyan` |

Trước khi sửa, kiểm tra `git status`, fetch remote rồi merge nhánh remote tương ứng và `origin/main` vào nhánh đang làm. Giữ commit đã có; nếu có xung đột thì xử lý và kiểm tra lại trước khi push.

## Commit và pull request

- Mỗi commit giải quyết một phần việc cụ thể, ghi rõ phần thay đổi và lý do.
- Chỉ stage file thuộc phần việc đang làm; đọc lại diff trước khi commit.
- Dùng lại PR đang mở của nhánh nếu vẫn cùng phần việc.
- Mô tả PR ngắn: đã sửa gì, đã kiểm tra thế nào, còn phần nào chưa thử.
- Review dựa trên diff và HEAD hiện tại. Nếu HEAD đổi sau khi đồng bộ, kiểm tra lại bản mới trước khi duyệt.
- Merge xong đồng bộ `main` về cả bốn nhánh member, giữ các commit riêng còn chưa merge.

## Kiểm tra trước khi gửi PR

Chạy nhóm kiểm thử liên quan đến phần sửa. Ví dụ với API và báo cáo:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_health.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_locations.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_environment_reports.py -v
```

Các nhóm Python trên dùng SQL giả lập. [Hướng dẫn kiểm tra offline](docs/kiem-thu-offline.md) ghi yêu cầu và phần được giả lập của từng nhóm Python/Node.js. Với giao diện, dùng [bảng chọn bài trình duyệt](docs/kiem-thu-trinh-duyet.md#server-mạng-và-lưu-trữ) để chọn script theo phần sửa và xác định script dùng server tĩnh, API thật hay nơi lưu tạm.

Sau khi fetch và trước khi push, kiểm tra lỗi khoảng trắng trên cả diff PR vào `main` và hai phần thay đổi chưa commit:

```powershell
git diff --check origin/main...HEAD
git diff --cached --check
git diff --check
```

## File và dữ liệu

- Tài liệu sử dụng nằm trong `docs/`; báo cáo cũ nằm trong `docs/archive/`.
- Giữ log, cache, môi trường Python, bản sao lưu SQL và thông tin đăng nhập ngoài Git.
- Các file mô hình đã khai báo trong `.gitattributes` dùng Git LFS. Giữ giấy phép và thông tin nguồn đi kèm khi cập nhật tài sản bên thứ ba.
- Với thay đổi dữ liệu môi trường, giữ đúng địa điểm, đơn vị và thời gian nguồn. Không điền số liệu của nơi khác vào dữ liệu đang thiếu.
