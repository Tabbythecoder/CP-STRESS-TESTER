# GEMINI.md — Quy tắc dự án CP Stress-Tester

## Quy trình Git bắt buộc sau mỗi thay đổi
Sau mỗi lần hoàn thành một tính năng mới hoặc sửa lỗi và đã kiểm tra ứng dụng hoạt động ổn định, Agent **bắt buộc** phải thực hiện tự động các bước sau:

1. **Kiểm tra trạng thái repository:**
   - Chạy `git status` và `git diff` để kiểm tra toàn bộ các file thay đổi.
   - Đảm bảo tuyệt đối **không** dính file rác (`.venv/`, `__pycache__/`, file tạm, binary `.out`/`.exe`) và **không** chứa API key hay thông tin nhạy cảm bị lưu cứng trong mã nguồn.
2. **Stage thay đổi:**
   - Chạy `git add .`
3. **Commit với thông điệp rõ ràng:**
   - Chạy `git commit -m "<type>: <mô tả ngắn gọn, rõ ràng>"` (ví dụ: `feat: ...`, `fix: ...`, `docs: ...`).
4. **Đẩy code lên GitHub:**
   - Chạy `git push -u origin main` (hoặc `git push origin main`).

## Quy tắc bảo mật & chất lượng mã nguồn
- Tuyệt đối không hardcode Gemini API Key hay bất kỳ secret nào trong backend hoặc frontend; API Key chỉ được lưu ở `localStorage` phía trình duyệt.
- Mọi tiến trình biên dịch và chạy code thí sinh phải thực hiện trong thư mục tạm (`tempfile`) và được dọn dẹp tự động sau khi chạy xong.
- Đảm bảo kiểm tra server khởi động và các endpoint chính hoạt động bình thường trước khi commit & push.
