# Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn

Hệ thống REST API quản trị thiết bị mạng Cisco theo mô hình **AAA** (Authentication, Authorization, Accounting), nguyên lý **Just Enough Administration (JEA)** và phòng thủ chiều sâu **Security Hardening** (Phase 6).

Hệ thống tích hợp xác thực 2 yếu tố **TOTP 2FA (RFC 6238)**, bảo vệ chống brute-force bằng **Account Lockout (Khóa tài khoản sau 5 lần sai)**, kiểm soát tần suất truy cập **Rate Limiting theo IP**, phân quyền 3 vai trò (RBAC), whitelist chống **Command Injection** triệt để, và cơ chế kiểm toán bất biến (**Append-Only Audit Log**) được bảo vệ bằng SQLite Triggers và chuỗi băm mật mã **SHA-256**.

---

## Kiến trúc triển khai (Docker Compose)

Hệ thống được đóng gói hoàn toàn trong container và vận hành trên mạng bridge nội bộ cô lập `172.20.0.0/24`:
- **`api` (`172.20.0.10`)**: REST API Gateway (FastAPI, non-root user UID 10001, named volume SQLite), mở cổng duy nhất `8000:8000` ra máy chủ host.
- **`r1` (`172.20.0.11`)**: Router Cisco giả lập R1 (SSH v2, Privilege 1/5/15).
- **`r2` (`172.20.0.12`)**: Router Cisco giả lập R2 (SSH v2, Privilege 1/5/15).
- **`r3` (`172.20.0.13`)**: Router Cisco giả lập R3 (SSH v2, Privilege 1/5/15).
*(Các router nằm ẩn hoàn toàn trong mạng nội bộ, không mở cổng trực tiếp ra host để đảm bảo mọi truy cập bắt buộc phải đi qua API Gateway).*

---

## Khởi chạy nhanh trong 5 lệnh (Từ máy sạch)

```powershell
# 1. Tạo file cấu hình môi trường từ mẫu an toàn
Copy-Item configs/.env.example .env

# 2. Xây dựng và khởi chạy cụm container (API + 3 Router)
docker compose up --build -d

# 3. Khởi tạo dữ liệu người dùng ban đầu vào SQLite
docker compose exec api python scripts/seed_users.py

# 4. Chạy kịch bản kiểm thử và demo tự động toàn diện (T1 - T12, 14 bài kiểm tra)
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1

# 5. Mở giao diện Swagger UI để tương tác trực tiếp
Start-Process "http://localhost:8000/docs"
```

---

## Cấu trúc thư mục dự án

```
chuyende3/
├─ docs/            # Báo cáo kỹ thuật, slide thuyết trình và kịch bản demo
│  ├─ slides-thuyet-trinh.md        # Slide thuyết trình toàn diện 8 trang & kịch bản demo 15 phút
│  ├─ phase6-security-hardening.md  # Đặc tả kiến trúc gia cố bảo mật (TOTP, Lockout, Rate Limit)
│  └─ phase7-kubernetes.md          # Tài liệu kỹ thuật triển khai Kubernetes
├─ src/
│  ├─ api/          # FastAPI app (main.py, auth.py, rbac.py, whitelist.py, device.py, audit.py, database.py, rate_limiter.py)
│  ├─ fake_ios/     # SSH Server giả lập Cisco IOS đa thiết bị (Paramiko)
│  └─ tests/        # Bộ kiểm thử tự động toàn diện (33 tests pytest)
├─ deploy/          # Dockerfile.api, Dockerfile.fake_ios, docker-compose.yml, k8s/ manifests
├─ configs/         # File cấu hình mẫu an toàn .env.example
├─ scripts/         # Script seed_users.py, verify_chain.py, demo.ps1, netmiko_smoke.py
├─ docker-compose.yml
├─ requirements.txt
└─ README.md
```

---

## Thông tin tài khoản mặc định

| Người dùng API | Mật khẩu mẫu | Vai trò API | Privilege Cisco tương ứng | Lệnh được phép (JEA) |
|---|---|---|:---:|---|
| `viewer_user` | `viewer123` | **Viewer** | Level 1 | `show version`, `show ip interface brief` |
| `operator_user` | `operator123` | **Operator** | Level 5 | + `show ip route`, `show interfaces` |
| `admin_user` | `admin123` | **Admin** | Level 15 | + `show running-config` (Toàn quyền quản trị) |

---

## Tính năng bảo mật nâng cao (Phase 6)

### 1. Xác thực 2 yếu tố TOTP (RFC 6238)
- Sử dụng thuật toán HMAC-SHA1 với cửa sổ thời gian 30 giây chuẩn RFC 6238.
- Cung cấp chuỗi URI `otpauth://` tương thích 100% với Google Authenticator, Microsoft Authenticator.
- Quy trình 2 bước:
  - Bật: `POST /auth/totp/setup` $\rightarrow$ `POST /auth/totp/verify` (kiểm tra mã OTP hợp lệ trước khi kích hoạt `is_totp_enabled = 1`).
  - Đăng nhập: Khi tài khoản đã bật TOTP, API từ chối login thiếu mã bằng mã lỗi `HTTP 401 Unauthorized` (`"TOTP 2FA code required for this account."`).
  - Tắt: `POST /auth/totp/disable` yêu cầu mật khẩu hiện tại của người dùng.

### 2. Chống Brute-Force & Khóa tài khoản (Account Lockout)
- Đếm số lần đăng nhập sai liên tiếp trên mỗi tài khoản (`failed_logins`).
- **Ngưỡng kích hoạt**: Đăng nhập sai $\ge 5$ lần $\rightarrow$ Khóa tài khoản trong **15 phút**.
- Khi bị khóa, API trả về mã lỗi chuẩn `HTTP 423 Locked`.
- Mọi lần đăng nhập sai và sự kiện khóa tài khoản đều được ghi nhận vào `audit_log` với trạng thái `DENIED` và cờ `LOGIN (ACCOUNT_LOCKED)`.

### 3. Kiểm soát tần suất truy cập (IP Rate Limiting)
- Triển khai cơ chế Sliding Window in-memory kiểm soát lưu lượng theo IP người gọi:
  - **Login Rate Limit**: Tối đa **15 requests/phút/IP** trên endpoint `POST /auth/login` nhằm ngăn chặn tấn công từ điển phân tán.
  - **Global Rate Limit**: Tối đa **120 requests/phút/IP** cho toàn bộ API Gateway.
- Khi vượt ngưỡng, hệ thống trả về mã lỗi `HTTP 429 Too Many Requests`.

---

## Danh mục REST API Endpoints

| Nhóm chức năng | Phương thức | URI Endpoint | Phân quyền | Mô tả chi tiết |
|---|:---:|---|:---:|---|
| **Hệ thống** | `GET` | `/health` | Public | Kiểm tra tính sẵn sàng của API và kết nối 3 router |
| | `GET` | `/docs` | Public | Tài liệu tương tác Swagger UI |
| **Xác thực** | `POST` | `/auth/login` | Public (Rate Limited) | Đăng nhập lấy JWT Bearer token (hỗ trợ trường `otp`) |
| | `GET` | `/me` | Authenticated | Lấy thông tin tài khoản và vai trò của người dùng hiện tại |
| | `POST` | `/auth/totp/setup` | Authenticated | Khởi tạo Secret TOTP và link Authenticator |
| | `POST` | `/auth/totp/verify` | Authenticated | Kiểm tra mã OTP 6 số và kích hoạt 2FA |
| | `POST` | `/auth/totp/disable` | Authenticated | Tắt tính năng 2FA bằng cách nhập mật khẩu |
| **Phân quyền & JEA**| `GET` | `/commands/allowed` | Authenticated | Liệt kê danh sách lệnh được phép thực thi theo vai trò |
| **Thiết bị mạng** | `POST` | `/devices/{device_id}/commands` | RBAC + JEA | Thực thi lệnh mạng qua Netmiko SSH (kiểm tra Whitelist) |
| **Kiểm toán (Audit)**| `GET` | `/audit/logs` | Admin / Self | Tra cứu nhật ký (Admin xem toàn bộ; Viewer/Operator xem log cá nhân) |
| | `POST` | `/audit/verify` | Admin Only | Xác thực tính toàn vẹn chuỗi băm SHA-256 trên CSDL |

---

## Kịch bản kiểm thử tự động (14 bài kiểm tra trong `demo.ps1`)

| Mã bài test | Tên kịch bản | Kỳ vọng kết quả |
|---|---|---|
| **T1** | Health Check (`GET /health`) | `HTTP 200`, `status: ok`, cấu hình đủ 3 router |
| **T2.1** | Đăng nhập đúng Viewer | `HTTP 200`, nhận JWT token hợp lệ |
| **T2.2** | Đăng nhập Operator & Admin | `HTTP 200`, nhận token cho cả 3 vai trò |
| **T2.3** | Đăng nhập sai mật khẩu | `HTTP 401 Unauthorized` |
| **T3** | Viewer chạy `show version` trên R1 | `HTTP 200`, nhận banner Cisco IOS |
| **T4** | Viewer chạy `show running-config` | `HTTP 403 Forbidden` (vượt quyền) |
| **T5** | Chống Command Injection (5 payloads) | `HTTP 422 Unprocessable Content` (chặn 100%) |
| **T6** | Operator chạy `show ip route` trên R2 | `HTTP 200`, nhận bảng định tuyến |
| **T7** | Admin chạy `show running-config` trên R3 | `HTTP 200`, trích xuất cấu hình đầy đủ |
| **T8** | Admin tra cứu Audit Log (`GET /audit/logs`) | `HTTP 200`, ghi nhận đủ `LOGIN_FAIL`, `DENIED`, `ALLOWED` |
| **T9** | Xác thực chuỗi băm SHA-256 (`POST /audit/verify`) | `HTTP 200`, `is_valid: true`, toàn vẹn 100% |
| **T10** | Token giả mạo chữ ký hoặc hết hạn | `HTTP 401 Unauthorized` |
| **T11** | Chu trình TOTP 2FA hoàn chỉnh | Setup $\rightarrow$ Verify $\rightarrow$ Chặn thiếu OTP (401) $\rightarrow$ Login có OTP (200) $\rightarrow$ Disable |
| **T12** | Khóa tài khoản khi sai liên tiếp $\ge 5$ lần | `HTTP 423 Locked`, ghi vết khóa tài khoản vào audit log |
