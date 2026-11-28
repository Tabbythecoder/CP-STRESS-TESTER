# CP Stress-Tester

Công cụ sinh test và đối chiếu kết quả tự động cho lập trình thi đấu (C++), giúp so sánh trực tiếp giữa code vét cạn (Brute Force) và code tối ưu (Solution) để tìm testcase gây lỗi WA, TLE hoặc RTE.

## Tính năng chính

- **Trình soạn thảo code:** Tích hợp Monaco Editor hỗ trợ C++, giao diện sáng/tối gọn gàng, có sẵn nút nạp ví dụ mẫu và cửa sổ đối chiếu 3 cột (`Input` | `Output chuẩn` | `Output của bạn`) cho từng testcase lỗi.
- **Hai chế độ sinh test:**
  - **AI Generator (`gemini-3.8-flash`):** Tự động viết script sinh test sát với ràng buộc và trường hợp biên từ mô tả đề bài.
  - **Rule-based (Offline):** Sinh test trực tiếp trên máy cho mảng, ma trận, chuỗi, cây và đồ thị mà không cần mạng hay API Key.
- **Quản lý API Key linh hoạt:** Tự động đọc `GEMINI_API_KEY` từ tệp `.env` hoặc nhập trực tiếp trên giao diện.

## Cài đặt và sử dụng

### Yêu cầu trước khi chạy
Máy tính cần cài sẵn trình biên dịch C++ (`g++`) và đã thêm vào biến môi trường `PATH`:
- **Windows:** Cài qua MinGW-w64 hoặc MSYS2.
- **Linux:** Cài gói `gcc` / `g++` qua trình quản lý gói của hệ thống.

### Tải ứng dụng
Truy cập trang **[Releases](https://github.com/Tabbythecoder/CP-STRESS-TESTER/releases)** và tải tệp cài đặt tương ứng:

- **Windows:** Tải `CP-Stress-Tester-Windows.exe` và mở trực tiếp để sử dụng.
- **Linux:** Tải `CP-Stress-Tester-Linux`, cấp quyền thực thi và chạy:
  ```bash
  chmod +x CP-Stress-Tester-Linux
  ./CP-Stress-Tester-Linux
  ```

Ứng dụng sẽ tự động mở giao diện làm việc trên trình duyệt mặc định.

## Chạy từ mã nguồn

Dành cho việc chỉnh sửa hoặc phát triển thêm:

```bash
git clone [https://github.com/Tabbythecoder/CP-STRESS-TESTER.git](https://github.com/Tabbythecoder/CP-STRESS-TESTER.git)
cd CP-STRESS-TESTER

python -m venv .venv
source .venv/bin/activate        # Trên Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Tùy chọn: lưu sẵn API Key để không phải nhập lại trên giao diện
echo 'GEMINI_API_KEY="YOUR_API_KEY"' > .env

python app/main.py
```

## Cấu trúc dự án

```text
├── .github/workflows/release.yml   # Tự động đóng gói bản phát hành Windows & Linux
├── app/
│   ├── main.py                     # Khởi chạy ứng dụng và điều phối API
│   ├── generator.py                # Sinh test bằng Gemini AI và Rule-based
│   └── runner.py                   # Biên dịch g++ và đối chiếu kết quả
├── static/index.html               # Giao diện người dùng
└── requirements.txt                # Thư viện Python cần thiết
```
