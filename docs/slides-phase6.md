# BÁO CÁO KỸ THUẬT & OUTLINE SLIDE THUYẾT TRÌNH (PHASE 6)
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn

---

## PHẦN 1: OUTLINE 6 SLIDE BÁO CÁO TIẾN ĐỘ & BẢO VỆ

### Slide 1: Đề tài & Mục tiêu dự án
- **Tên đề tài**: API quản trị thiết bị mạng an toàn: Xác thực đa yếu tố, phân quyền theo vai trò (JEA), kiểm toán chuỗi băm và gia cố bảo mật.
- **Học phần**: Chuyên đề tốt nghiệp KT CNTT 1 - Đại học Nguyễn Tất Thành.
- **Vấn đề thực tế**:
  - Quản trị thiết bị mạng qua SSH truyền thống tiềm ẩn nguy cơ lộ lọt tài khoản đặc quyền, tấn công dò mật khẩu (Brute-Force), thiếu xác thực 2 bước và không có cơ chế kiểm toán bất biến.
- **Giải pháp đề xuất**:
  - Xây dựng tầng API Gateway trung gian áp dụng mô hình **AAA**, nguyên lý đặc quyền tối thiểu **JEA (Just Enough Administration)**.
  - Gia cố bảo mật nâng cao (**Security Hardening**): Xác thực 2 yếu tố TOTP (RFC 6238), cơ chế khóa tài khoản lũy tiến và kiểm soát tần suất truy cập Rate Limiting.

---

### Slide 2: Kiến trúc hệ thống & Mạng cô lập Docker Compose
- **Mô hình kiến trúc tổng thể**:
  - `Client` (Swagger UI / CLI / Admin) $\rightarrow$ `REST API Gateway (FastAPI)` $\rightarrow$ `Cụm Router Cisco (R1, R2, R3)`.
- **Hạ tầng mạng container (`172.20.0.0/24`)**:
  - API Gateway (`172.20.0.10`): Mở cổng duy nhất `8000:8000` ra máy chủ host. Chạy non-root (UID 10001), dữ liệu SQLite lưu trên named volume an toàn.
  - Cụm Router giả lập R1 (`.11`), R2 (`.12`), R3 (`.13`): Chạy dịch vụ SSHv2 nội bộ, **không mở cổng ra host**, ngăn chặn hoàn toàn việc SSH trực tiếp từ bên ngoài.

---

### Slide 3: Gia cố bảo mật nâng cao (Phase 6 Security Hardening)
- **1. Xác thực 2 yếu tố TOTP (RFC 6238)**:
  - Tích hợp HMAC-SHA1 6 chữ số, chu kỳ 30 giây, tương thích Google/Microsoft Authenticator.
  - Luồng kích hoạt 2 bước an toàn (Setup $\rightarrow$ Verify trước khi bật flag).
  - Thách thức đăng nhập: Chặn các đăng nhập thiếu mã OTP bằng mã lỗi `HTTP 401`.
- **2. Chống dò quét & Khóa tài khoản (Account Lockout)**:
  - Ngưỡng kích hoạt: Nhập sai mật khẩu hoặc OTP $\ge 5$ lần liên tiếp.
  - Tự động khóa tài khoản trong **15 phút**, phản hồi mã chuẩn `HTTP 423 Locked`.
  - Giảm thiểu triệt để tải CPU cho server (bỏ qua bước tính toán Bcrypt khi tài khoản đang bị khóa).
- **3. Kiểm soát tần suất truy cập (Rate Limiting Engine)**:
  - Sliding Window in-memory kiểm soát lưu lượng theo IP người gọi:
    - Login: **15 requests/phút/IP** (ngăn chặn brute-force tự động).
    - Toàn hệ thống: **120 requests/phút/IP** (ngăn ngừa spam và cạn kiệt tài nguyên).
    - Phản hồi mã lỗi `HTTP 429 Too Many Requests`.

---

### Slide 4: Phân quyền JEA 2 lớp & Chống Command Injection
- **Phòng thủ 2 lớp (Defense in Depth)**:
  - *Lớp 1 (Gateway)*: Chuẩn hóa lệnh, kiểm tra Whitelist tĩnh theo vai trò (Viewer, Operator, Admin).
  - *Lớp 2 (Router)*: Ánh xạ vai trò sang Cisco Privilege Level 1, 5, 15 qua Netmiko SSH.
- **Ma trận quyền hạn**:
  - `Viewer` (Priv 1): `show version`, `show ip interface brief`.
  - `Operator` (Priv 5): Thêm `show ip route`, `show interfaces`.
  - `Admin` (Priv 15): Thêm `show running-config` (Toàn quyền quản trị).
- **Triệt tiêu Command Injection**:
  - Bộ lọc Regex chặn 100% toán tử shell (`;`, `&&`, `|`, `` ` ``, `$()`, `\n`) bằng mã phản hồi `HTTP 422 Unprocessable Content`.

---

### Slide 5: Accounting Bất Biến & Chuỗi Băm SHA-256
- **Append-Only SQLite Triggers**:
  - Hai trigger `prevent_audit_update` và `prevent_audit_delete` cấm vĩnh viễn mọi hành vi sửa/xóa dữ liệu kiểm toán tại tầng cơ sở dữ liệu.
- **Chuỗi băm liên kết (SHA-256 Hash Chain)**:
  - Mỗi bản ghi liên kết mật mã với bản ghi liền trước thông qua `prev_hash`:
    $$\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \parallel \text{Timestamp} \parallel \text{User} \parallel \text{Role} \parallel \text{IP} \parallel \text{Device} \parallel \text{Cmd} \parallel \text{Status} \parallel \text{Output})$$
  - Bất kỳ can thiệp trực tiếp vào file database đều phá vỡ chuỗi băm và bị phát hiện ngay lập tức qua API `POST /audit/verify`.

---

### Slide 6: Kết quả kiểm thử & Kế hoạch Phase 7 (Kubernetes)
- **Kết quả nghiệm thu Phase 6**:
  - Bộ kiểm thử tự động **Pytest**: `33/33 tests PASSED` (100% xanh).
  - Kịch bản thực tế **demo.ps1**: `14/14 tests PASSED` (Bao quát trọn vẹn T1 đến T12).
- **Kế hoạch triển khai Phase 7**:
  - Xây dựng cụm Kubernetes (Kind/Minikube) với đầy đủ Manifests: `Deployment`, `Service`, `Secret`, `ConfigMap`, `PVC` (SQLite WAL mode).
  - Thiết lập `NetworkPolicy` zero-trust cô lập cụm fake routers.

---

## PHẦN 2: KỊCH BẢN DEMO THỰC TẾ 10 PHÚT (TỪNG PHÚT)

| Thời gian | Nội dung trình bày | Thao tác trên màn hình / Lệnh thực hiện | Mục tiêu đạt được |
|---|---|---|---|
| **Phút 0 - 2** | Giới thiệu đề tài, mô hình mạng cô lập và kiến trúc AAA/JEA | - Trình chiếu Slide 1 & Slide 2.<br>- Mở file `docker-compose.yml` giải thích mạng bridge `172.20.0.0/24` và việc cô lập 3 router. | Giảng viên nắm được bài toán, giải pháp và kiến trúc mạng an toàn. |
| **Phút 2 - 3** | Khởi động hệ thống và kiểm tra Swagger UI | - Lệnh: `docker compose ps` (Cả 4 container đều `healthy` và `running`).<br>- Mở trình duyệt: `http://localhost:8000/docs`.<br>- Thử gọi `GET /health` $\rightarrow$ Trả về `HTTP 200` và 3 router sẵn sàng. | Chứng minh hệ thống sẵn sàng và vận hành ổn định trên Docker. |
| **Phút 3 - 5** | Demo JEA & Phân quyền 2 lớp (Viewer vs Admin) | - Đăng nhập `viewer_user` $\rightarrow$ Nhận JWT Token.<br>- Gửi lệnh `show version` trên R1 $\rightarrow$ `HTTP 200` OK.<br>- Dùng token Viewer gửi `show running-config` $\rightarrow$ Nhận `HTTP 403 Forbidden`.<br>- Đổi sang token `admin_user` gửi lại $\rightarrow$ Nhận cấu hình `HTTP 200`. | Thể hiện cơ chế phân quyền RBAC/JEA hoạt động chuẩn xác theo vai trò. |
| **Phút 5 - 6** | Demo Chống Command Injection triệt để | - Gửi payload nguy hiểm: `show version; reload` hoặc `show version | include test`.<br>- Hệ thống từ chối ngay lập tức với mã lỗi `HTTP 422 Unprocessable Content`. | Chứng minh bộ lọc Whitelist triệt tiêu hoàn toàn nguy cơ chèn lệnh. |
| **Phút 6 - 8** | Demo Tính năng mới Phase 6: TOTP 2FA & Khóa tài khoản 5 lần | - Gọi `POST /auth/totp/setup` $\rightarrow$ Nhận secret Base32.<br>- Gọi `POST /auth/totp/verify` kích hoạt 2FA.<br>- Thử đăng nhập không có mã OTP $\rightarrow$ Nhận `HTTP 401` yêu cầu OTP.<br>- Nhập sai mật khẩu liên tiếp 5 lần $\rightarrow$ Nhận mã lỗi `HTTP 423 Locked`. | Điểm nhấn kỹ thuật Phase 6: Bảo vệ tài khoản tối đa trước brute-force. |
| **Phút 8 - 9** | Demo Kiểm toán Append-Only & Toàn vẹn chuỗi băm SHA-256 | - Gọi `GET /audit/logs` bằng tài khoản Admin: Chỉ rõ các vết `LOGIN_FAIL`, `ACCOUNT_LOCKED`, `DENIED`, `ALLOWED`.<br>- Gọi `POST /audit/verify` $\rightarrow$ Phản hồi `is_valid: true`, quét toàn bộ bản ghi toàn vẹn. | Thuyết phục về tính bất biến và khả năng phát hiện sửa đổi dữ liệu. |
| **Phút 9 - 10** | Chạy Script Tự động hóa Toàn diện `demo.ps1` & Tổng kết | - Terminal: `powershell -ExecutionPolicy Bypass -File scripts/demo.ps1`.<br>- Quan sát 14 bài test T1 - T12 lần lượt chạy và hiện `[PASS]` màu xanh.<br>- Kết luận và định hướng triển khai Kubernetes (Phase 7). | Thể hiện tính tự động hóa cao, mã nguồn kiểm thử chặt chẽ 100%. |
