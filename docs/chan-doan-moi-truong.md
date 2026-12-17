# Chẩn đoán môi trường trước khi chạy

[Về README](../README.md) · [Mục lục tài liệu](README.md)

Chạy từ thư mục gốc repo. Các lệnh dưới đây chỉ đọc thông tin cài đặt và file; không import ứng dụng, mở SQL, tải dữ liệu hay nạp trọng số.

## Chọn đúng yêu cầu

| Việc cần làm | Cần chuẩn bị |
|---|---|
| Đọc, sửa tài liệu | Mã nguồn; không cần trọng số hoặc dịch vụ |
| Chạy unittest bằng mock | Python và `requirements.txt`; chọn nhóm trong [hướng dẫn offline](kiem-thu-offline.md) |
| Kiểm tra JavaScript | Node.js cho màu AQI, cấu trúc lưới và giờ hiển thị (`tests/test_*.cjs`) |
| Kiểm tra giao diện bằng mock | Thêm `requirements-dev.txt` và Microsoft Edge |
| Chạy đầy đủ ứng dụng | SQL Server, driver ODBC, schema, model/RF, runtime phù hợp và Internet |

Repo đã được kiểm tra với Python 3.13. Không suy ra các phiên bản Python khác đều tương thích chỉ từ việc tạo được `.venv`. Dùng cùng một interpreter cho cài gói, kiểm tra và chạy; không cần activate môi trường nếu gọi thẳng đường dẫn Python.

Với môi trường Python đặt ngoài checkout, vẫn chạy lệnh tại gốc repo cần kiểm tra. Xem [cách chuẩn bị nhóm offline](kiem-thu-offline.md#chuẩn-bị-đúng-môi-trường-và-thư-mục) để phân biệt thư viện ứng dụng với Playwright và tránh chạy nhầm toàn bộ các bài cần model.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python --version
& $python -m pip check
& $python -B -c "import pyodbc; print(pyodbc.drivers())"
```

`pip check` chỉ kiểm tra quan hệ phụ thuộc của những gói đã cài. Kết quả sạch không chứng minh đã cài đủ `requirements.txt`, kết nối được SQL hoặc chạy được model. `pyodbc.drivers()` liệt kê driver trên máy, không kiểm tra quyền đăng nhập.

## Kiểm tra cách xác thực SQL

Trong cửa sổ PowerShell sẽ dùng để chạy ứng dụng, kiểm tra chế độ xác thực mà tiến trình mới sẽ đọc. Lệnh chỉ in tên chế độ:

```powershell
if ($env:DB_USER) { 'SQL Authentication' } else { 'Windows Authentication' }
```

- **Windows Authentication.** Xóa `DB_USER` và `DB_PASSWORD` như trong [lệnh chạy ở README](../README.md#4-khởi-động). Python kết nối bằng tài khoản Windows chạy tiến trình. Nếu SSMS được mở bằng tài khoản khác, kết nối thành công trong SSMS chưa xác nhận quyền của tài khoản chạy Python.
- **SQL Authentication.** Đặt cả `DB_USER` và `DB_PASSWORD` trong cùng cửa sổ trước khi chạy. Chỉ cần `DB_USER` còn giá trị, kể cả khi `DB_PASSWORD` đang trống, ứng dụng vẫn chọn đăng nhập SQL. Đối chiếu cả `DB_SERVER` và `DB_NAME` với nơi tài khoản đó được cấp quyền.

Lệnh kiểm tra trên chỉ đọc cấu hình của cửa sổ hiện tại. Nếu cổng 5000 đã có tiến trình, xem [cách nhận biết ứng dụng đang chạy](huong-dan-chi-tiet.md#khi-cổng-5000-đã-có-ứng-dụng) trước khi đối chiếu trạng thái health.

## Phân biệt file thiếu và con trỏ LFS

```powershell
git sparse-checkout list
git lfs ls-files
@'
from pathlib import Path
paths = (
    'environment_rf.joblib',
    'models/xanhnon-active.json',
    'models/xanhnon-f16.gguf',
    'models/xanhnon-style-v2-f16.gguf',
    '.runtime/llama-bin/llama-server.exe',
)
for name in paths:
    path = Path(name)
    if not path.is_file():
        print(f'{name}: thieu trong checkout')
        continue
    with path.open('rb') as handle:
        pointer = handle.read(128).startswith(b'version https://git-lfs.github.com/spec/v1')
    print(f'{name}: {"con tro LFS" if pointer else "co file"}, {path.stat().st_size} byte')
'@ | & $python -B -
```

`git sparse-checkout list` có thể báo repo không dùng sparse checkout; đó không phải lỗi model. File bị loại khỏi checkout sẽ không xuất hiện chỉ nhờ `git lfs pull`. File có phần đầu `version https://git-lfs.github.com/spec/v1` là con trỏ, chưa phải trọng số. Có file cũng chưa xác nhận checksum hoặc khả năng suy luận.

Danh sách trên gồm hai lựa chọn GGUF để chẩn đoán, không yêu cầu nạp cả hai. `run_project.cmd` chọn bản Style-v2; khi chạy `app.py`, biến môi trường và manifest quyết định đường dẫn. Xem [cách chọn model](huong-dan-chi-tiet.md#kiểm-tra-trước-khi-chạy). Với checkout chỉ có mã, tiếp tục dùng mock thay vì tải thêm model để kiểm tra tài liệu.

## Khoanh vùng lỗi

| Biểu hiện | Kiểm tra tiếp |
|---|---|
| `ModuleNotFoundError` | Interpreter đang dùng và gói trong `requirements.txt`; cài bằng chính `$python -m pip` |
| Có `pyodbc` nhưng thiếu tên driver | Cài driver hệ điều hành riêng; đối chiếu tên chính xác với `DB_DRIVER` |
| `ValueError` ngay khi import | Kiểm tra biến số như `DB_CONNECT_TIMEOUT`, `NOISE_RADIUS_KM`, các giới hạn token; giá trị không chuyển được sang số làm import thất bại |
| Lỗi `CHATBOT_PROMPT_PROFILE` | Chỉ nhận `legacy`, `grounded-v15` hoặc `grounded-v16` |
| `/api/health` trả 503 | Kiểm tra server/instance, database, driver và cách xác thực; endpoint không công khai chi tiết kết nối. Xem [status, HEAD và timeout của health](huong-dan-chi-tiet.md#kiểm-tra-flask-và-sql) |
| Health qua nhưng chat lỗi | Kiểm tra riêng file model, backend và runtime; health không nạp chatbot |
| Đã đổi biến nhưng ứng dụng vẫn dùng giá trị cũ | Module đọc cấu hình khi import; xem [cách kiểm tra tiến trình đang giữ cổng 5000](huong-dan-chi-tiet.md#khi-cổng-5000-đã-có-ứng-dụng) nếu lệnh chạy mở lại bản cũ |

Không in mật khẩu hoặc toàn bộ biến môi trường vào log/PR để chẩn đoán. Repo không tự nạp `.env` trước bước đọc cấu hình. `CHATBOT_PRELOAD=0` hoãn nạp model, còn `PORT` không đổi cổng Flask hiện được cố định tại 5000. Không mở thêm ứng dụng khi chỉ cần chạy mock.
