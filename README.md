# CP Stress-Tester

Ứng dụng Web chạy local hỗ trợ kiểm thử (stress-test) lời giải Lập trình thi đấu (Competitive Programming) bằng cách đối chiếu kết quả giữa **Code Brute Force** (code trâu) và **Code Solution** (code cần kiểm tra).

## Tính năng chính

- **Giao diện tối giản (Vercel / Linear style):** Hỗ trợ Dark/Light mode, tích hợp **Monaco Editor** cho cả 2 khung code.
- **Tự động nhận diện ngôn ngữ:** Hỗ trợ **C++20** (`g++ -O2 -std=c++20`) và **Python 3** (`py_compile`), hiển thị badge và cho phép chọn thủ công.
- **2 chế độ sinh test:**
  - **Rule-based (không cần API):** Mảng 1 chiều, Ma trận 2D, Chuỗi ký tự, Cây, Đồ thị với tuỳ chỉnh `N_min`, `N_max`, `Val_min`, `Val_max`.
  - **AI Generator (tuỳ chọn):** Sử dụng Gemini API Key (lưu an toàn tại `localStorage` của trình duyệt) để sinh script Python tạo test bám sát mô tả & ràng buộc đề bài.
- **Thực thi an toàn & chính xác:**
  - Kiểm tra biên dịch/cú pháp trước khi chạy, báo rõ **Compile Error** kèm nguyên văn log lỗi.
  - Chạy từng test trong thư mục tạm (`tempfile`), đo thời gian thực thi (ms), tự động ngắt khi vượt Time Limit (**TLE**), bắt lỗi runtime (**RTE**), so sánh output bỏ qua khoảng trắng thừa cuối dòng (**AC** / **WA**).
- **Phân tích lỗi trực quan:** Popup so sánh 3 cột cạnh nhau (**Input gây lỗi** | **Expected (Brute Force)** | **Actual (Solution)**) kèm nút copy nhanh.

## Cài đặt & Chạy

```bash
# 1. Tạo và kích hoạt môi trường ảo
python3 -m venv .venv
source .venv/bin/activate

# 2. Cài đặt thư viện
pip install -r requirements.txt

# 3. Khởi động server (mặc định http://127.0.0.1:8000)
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Sau khi chạy lệnh trên, mở trình duyệt tại `http://127.0.0.1:8000`.

## Yêu cầu hệ thống

- Python 3.10+
- `g++` (hỗ trợ `-std=c++20`) để biên dịch và chạy code C++.

## Cấu trúc thư mục

```text
cp-stress-tester/
├── app/
│   ├── __init__.py
│   ├── main.py         # FastAPI app & API routes + serve static frontend
│   ├── runner.py       # Nhận diện ngôn ngữ, biên dịch, chạy & chấm testcase
│   └── generator.py    # Sinh test Rule-based & AI Generator (Gemini API)
├── static/
│   └── index.html      # Giao diện Web (Tailwind CSS + Monaco Editor)
├── requirements.txt
├── .gitignore
├── GEMINI.md
└── README.md
```
