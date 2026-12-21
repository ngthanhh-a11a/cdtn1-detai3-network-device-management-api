# ĐẶC TẢ KIẾN TRÚC BẢO MẬT NÂNG CAO (PHASE 6)
## Dự án: API Quản Trị Thiết Bị Mạng An Toàn (Đề tài 3)

---

## 1. Bối cảnh & Mô hình đe dọa (Threat Modeling)

Trong môi trường quản trị mạng tập trung qua REST API, hạ tầng Gateway phải đối mặt với các rủi ro bảo mật đặc thù:

```
[Kẻ tấn công / Scanner] 
       │
       ├── (1) Tấn công dò mật khẩu (Brute-Force & Credential Stuffing) ────► [Bảo vệ: Account Lockout 5 lần + Rate Limit 15 req/m]
       ├── (2) Đánh cắp thông tin đăng nhập tĩnh (Stolen Credentials) ─────► [Bảo vệ: Xác thực 2 yếu tố TOTP RFC 6238]
       ├── (3) Tấn công từ chối dịch vụ tầng ứng dụng (App-layer DoS) ─────► [Bảo vệ: Global Rate Limiting 120 req/m]
       ├── (4) Chèn mã độc điều khiển thiết bị (Command Injection) ────────► [Bảo vệ: Regex Whitelist & Metacharacter Blacklist]
       └── (5) Xóa dấu vết xâm nhập trên Gateway (Tampering Audit Logs) ──► [Bảo vệ: SQLite Triggers & SHA-256 Hash Chain]
```

### Bảng phân tích rủi ro theo tiêu chuẩn STRIDE

| Mối đe dọa (STRIDE) | Vector tấn công thực tế | Cơ chế phòng thủ tại Phase 6 |
|---|---|---|
| **Spoofing (Giả mạo danh tính)** | Dò quét mật khẩu hoặc lộ mật khẩu của kỹ sư mạng | **TOTP 2FA**: Yêu cầu mã xác thực 6 số dùng một lần thay đổi mỗi 30s. |
| **Tampering (Sửa đổi dữ liệu)** | Kẻ tấn công hoặc quản trị viên biến chất sửa lịch sử log | **Append-Only Triggers & SHA-256 Chain**: Phát hiện sai khác toàn vẹn tức thì. |
| **Repudiation (Chối bỏ trách nhiệm)** | Người dùng chối bỏ việc thực thi lệnh nguy hiểm (`reload`) | **Chi tiết Accounting**: Ghi nhận `username`, `role`, `source_ip`, `command`, `output`, `timestamp`. |
| **Information Disclosure (Lộ lọt thông tin)** | Kỹ sư cấp thấp xem cấu hình nhạy cảm (`show running-config`) | **JEA (Just Enough Administration)**: Ánh xạ SSH Privilege Level 1, 5, 15. |
| **Denial of Service (Từ chối dịch vụ)** | Spam API `/auth/login` làm cạn kiệt tài nguyên CPU/Bcrypt | **Sliding Window Rate Limiter**: 15 req/phút/IP cho login; 120 req/phút/IP toàn Gateway. |
| **Elevation of Privilege (Leo thang đặc quyền)** | Chèn chuỗi `; configure terminal` vào lệnh `show version` | **Strict Whitelist Engine**: So khớp chính xác hằng số và chặn 100% ký tự điều khiển nguy hiểm bằng HTTP 422 trước khi chạm Netmiko. |

---

## 2. Xác thực 2 yếu tố TOTP (RFC 6238)

### 2.1. Đặc tả kỹ thuật
- **Thuật toán chuẩn**: HMAC-SHA1 theo đặc tả **RFC 6238**.
- **Độ dài mã OTP**: 6 chữ số (`000000` - `999999`).
- **Cửa sổ thời gian (Time-step window)**: 30 giây.
- **Thư viện triển khai**: `pyotp` (Python 3.12).
- **Mã hóa lưu trữ Secret**: Khóa bí mật Base32 ngẫu nhiên (160-bit entropy) được sinh tự động và lưu trong cột `totp_secret` của bảng `users`. Cờ `is_totp_enabled` (0 hoặc 1) xác định trạng thái kích hoạt.

### 2.2. Sơ đồ luồng trạng thái xác thực 2FA

```mermaid
stateDiagram-v2
    [*] --> Disabled: Tài khoản mặc định (is_totp_enabled = 0)
    
    Disabled --> PendingVerification: POST /auth/totp/setup (Sinh Secret & URI otpauth://)
    PendingVerification --> Enabled: POST /auth/totp/verify (Nhập đúng OTP 6 số)
    PendingVerification --> Disabled: Hủy hoặc không xác thực
    
    Enabled --> Disabled: POST /auth/totp/disable (Xác nhận đúng mật khẩu hiện tại)
    
    state "Đăng nhập với 2FA" as LoginFlow {
        state "POST /auth/login (Chỉ gửi user + pass)" as Step1
        state "Trả về HTTP 401 (Thông báo chung chống lộ 2FA)" as Challenge
        state "POST /auth/login (Gửi user + pass + otp)" as Step2
        state "Trả về HTTP 200 + JWT Token" as TokenSuccess
        
        Step1 --> Challenge
        Challenge --> Step2
        Step2 --> TokenSuccess
    }
```

### 2.3. Quy trình kích hoạt và đăng nhập
1. **Khởi tạo Secret (`POST /auth/totp/setup`)**:
   - Yêu cầu người dùng đã xác thực bằng JWT Bearer token.
   - Trả về khóa bí mật Base32 và chuỗi URI chuẩn:
     `otpauth://totp/NetMgmtSecureAPI:admin?secret=JBSWY3DPEHPK3PXP&issuer=NetMgmtSecureAPI`
2. **Kích hoạt an toàn (`POST /auth/totp/verify`)**:
   - Người dùng quét mã trên ứng dụng Authenticator và gửi mã 6 số lên server.
   - Server kiểm tra `pyotp.TOTP(secret).verify(code, valid_window=1)` (sai số ±30 giây). Nếu thành công, cập nhật `is_totp_enabled = 1`.
   - Nếu mã sai, trả về `HTTP 400 Bad Request` và **không kích hoạt** 2FA để tránh tình trạng người dùng bị khóa ngoài do quét lỗi.
3. **Thách thức đăng nhập (`POST /auth/login`)**:
   - Nếu tài khoản có `is_totp_enabled == 1`:
     - Nếu thiếu `otp` hoặc `otp` không hợp lệ $\rightarrow$ Tăng biến đếm `failed_logins`, tăng bộ đếm lỗi IP, ghi vết `LOGIN_FAIL` (`POST /auth/login (INVALID_OTP)`), trả về `HTTP 401 Unauthorized` kèm thông báo chung `"Tên đăng nhập, mật khẩu hoặc mã xác thực không chính xác."` để tránh lộ trạng thái bật/tắt 2FA.
     - Nếu `otp` khớp chính xác $\rightarrow$ Reset `failed_logins = 0`, reset lỗi IP, ghi vết `LOGIN_OK`, sinh JWT token.

---

## 3. Chính sách Khóa tài khoản lũy tiến (Account Lockout)

### 3.1. Thông số cấu hình hệ thống
- **Ngưỡng thất bại tối đa (`LOCKOUT_MAX_ATTEMPTS`)**: 5 lần.
- **Thời gian khóa tài khoản (`LOCKOUT_DURATION_MINUTES`)**: 15 phút.
- **Mã phản hồi HTTP chuẩn**: `HTTP 423 Locked`.

### 3.2. Cơ chế vận hành
1. **Đếm lỗi độc lập theo người dùng**:
   - Cột `failed_logins` trong bảng `users` được tăng lên 1 mỗi khi:
     - Nhập sai mật khẩu.
     - Nhập sai mã OTP (đối với tài khoản đã bật 2FA).
2. **Kích hoạt trạng thái khóa**:
   - Khi `failed_logins >= 5`, hệ thống tính toán thời điểm mở khóa:
     $$\text{locked\_until} = \text{now\_utc} + 15\text{ phút}$$
   - Cập nhật trường `locked_until` trong CSDL.
   - Ghi nhận ngay 1 bản ghi vào `audit_log`:
     - `status`: `LOGIN_FAIL`
     - `command`: `POST /auth/login (ACCOUNT_LOCKED)`
     - Chuỗi băm SHA-256 được tính toán và liên kết ngay lập tức.
3. **Khóa song song tầng IP (IP Lockout trong RAM)**:
   - Song song với bảng `users`, `rate_limiter.check_ip_lockout()` theo dõi số lần đăng nhập sai từ cùng địa chỉ IP trong 15 phút. Đạt $\ge 5$ lần $\rightarrow$ trả về `HTTP 423 Locked` kèm header `Retry-After`.
4. **Từ chối truy cập tự động**:
   - Trong suốt thời gian khóa, mọi yêu cầu đăng nhập đối với tài khoản này đều bị từ chối với `HTTP 423 Locked` mà không cần tốn chi phí băm Bcrypt, giúp triệt tiêu rủi ro CPU exhaustion.
5. **Tự động phục hồi (Self-Healing)**:
   - Khi hết 15 phút, lần kiểm tra tiếp theo sau khi hết hạn sẽ tự động đặt lại `failed_logins = 0` và `locked_until = NULL`. *(Lưu ý: `seed_users()` chạy trong `lifespan` khi restart API cũng đặt lại bộ đếm khóa về 0).*

---

## 4. Kiểm soát tần suất truy cập (In-Memory Rate Limiting)

### 4.1. Kiến trúc Rate Limiter
Mô-đun `src/api/rate_limiter.py` triển khai thuật toán **Sliding Window in-memory** an toàn đa luồng (`threading.Lock`), trả kèm header `Retry-After` khi vượt ngưỡng:

```python
# Cấu trúc lưu trữ trong bộ nhớ RAM
_requests: Dict[str, List[float]]          # key -> [ts_1, ts_2, ...]
_ip_failed_logins: Dict[str, List[float]]  # client_ip -> [ts_1, ts_2, ...]
```

### 4.2. Phân tầng kiểm soát (Two-Tier Rate Limiting)

| Cấp độ | Phạm vi áp dụng | Hạn mức | Cửa sổ thời gian | Mã phản hồi khi vi phạm |
|---|---|:---:|:---:|:---:|
| **Tier 1: Endpoint `/auth/login`** | Khóa theo IP người gọi (`login:{client_ip}`) | **15 requests** | 60 giây | `HTTP 429 Too Many Requests` |
| **Tier 2: Global API Gateway** | Áp dụng cho mọi API qua HTTP Middleware | **120 requests** | 60 giây | `HTTP 429 Too Many Requests` |

### 4.3. Loại trừ danh sách trắng (Bypass Whitelist)
Middleware Rate Limiter tự động bỏ qua kiểm tra tần suất đối với các tài nguyên tĩnh và kiểm tra sức khỏe hệ thống:
- `/health`: Dành cho Kubernetes liveness/readiness probes.
- `/docs`, `/openapi.json`, `/redoc`: Phục vụ tài liệu Swagger UI.

---

## 5. Ma trận phòng thủ chiều sâu toàn diện (Defense-in-Depth)

Hệ thống thiết lập 6 tầng bảo vệ liên hoàn trước khi một chỉ thị được thực thi trên phần cứng mạng:

```mermaid
flowchart TD
    Req["Yêu cầu HTTP từ Client"] --> L1["Tầng 1: IP Rate Limiting (120 req/m, login 15 req/m)"]
    L1 --> L2["Tầng 2: Xác thực danh tính & Account Lockout (JWT + TOTP 2FA + Khóa 5 lần)"]
    L2 --> L3["Tầng 3: Phân quyền API theo vai trò (RBAC: Viewer, Operator, Admin)"]
    L3 --> L4["Tầng 4: Bộ lọc Whitelist & Chống Command Injection (HTTP 422)"]
    L4 --> L5["Tầng 5: Netmiko SSH Privilege Level trên Router (Priv 1, 5, 15)"]
    L5 --> L6["Tầng 6: Immutable Accounting (SQLite Triggers + SHA-256 Hash Chain)"]
    L6 --> Dev[("Thiết bị Cisco Router Thực thi")]
```

1. **Lớp 1 (Network / Rate Limiting)**: Chặn đứng tấn công DoS và vét cạn băng thông API.
2. **Lớp 2 (Authentication)**: Đảm bảo chỉ người dùng thật có cả mật khẩu và thiết bị vật lý (TOTP) mới nhận được token.
3. **Lớp 3 (RBAC Gateway)**: Kiểm tra quyền gọi API theo vai trò được mã hóa trong chữ ký JWT HS256.
4. **Lớp 4 (JEA Whitelist)**: Chuẩn hóa lệnh thành hằng số tĩnh, triệt tiêu 100% rủi ro chèn ký tự điều khiển shell.
5. **Lớp 5 (Cisco Privilege Level)**: Ngay cả khi Gateway bị chiếm quyền, tài khoản SSH trên Router chỉ có quyền tương ứng với Privilege Level (Router tự từ chối lệnh cấm).
6. **Lớp 6 (Accounting Integrity)**: Mọi thao tác thành công hay thất bại đều được ghi vào chuỗi băm bất biến, không thể bị xóa sửa.

---

## 6. Hướng dẫn kiểm thử và Bằng chứng nghiệm thu

### 6.1. Kiểm thử tự động với Pytest (33/33 tests)
Chạy bộ kiểm thử toàn diện bằng lệnh:
```powershell
.\.venv\Scripts\pytest -v src/tests/
```
- `src/tests/test_advanced_security.py`:
  - `test_t11_totp_setup_verify_and_login_flow`: PASSED
  - `test_t12_account_lockout_after_five_failed_logins`: PASSED
  - `test_t12_login_rate_limiting_exceeded`: PASSED
  - `test_t12_global_rate_limiting_middleware`: PASSED

### 6.2. Kiểm thử thực tế trên cụm Docker Container (`demo.ps1`)
Chạy kịch bản 14 bài kiểm tra thực tế:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
```
Kết quả hiển thị:
- `[PASS] T11: TOTP 2FA (Setup, Verify, thieu/sai/dung OTP, Disable)`
- `[PASS] T12: Khoa tai khoan khi sai >= 5 lan (HTTP 423 Locked)`
- **Tổng kết**: `14 PASSED / 14 TOTAL` *(riêng HTTP 429 được kiểm thử trong `pytest`)*.
