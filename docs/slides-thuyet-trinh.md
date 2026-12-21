# BÁO CÁO THUYẾT TRÌNH & KỊCH BẢN DEMO TOÀN DIỆN
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn
**Học phần:** Chuyên đề tốt nghiệp KT CNTT 1 · Đại học Nguyễn Tất Thành

---

## PHẦN 1: OUTLINE 8 SLIDE BÁO CÁO ĐỒ ÁN

### Slide 1: Đề tài & Mục tiêu dự án
- **Tên đề tài**: API quản trị thiết bị mạng an toàn: Xác thực đa yếu tố, phân quyền theo vai trò (JEA), kiểm toán chuỗi băm và gia cố bảo mật.
- **Bối cảnh thực tế**:
  - Quản trị thiết bị mạng qua SSH truyền thống tiềm ẩn nguy cơ lộ credential đặc quyền, khó kiểm soát lệnh nguy hiểm, thiếu xác thực 2 bước và không có cơ chế kiểm toán bất biến.
- **Mục tiêu cốt lõi**:
  - Triển khai mô hình **AAA** (Authentication, Authorization, Accounting) kết hợp nguyên lý đặc quyền tối thiểu **Just Enough Administration (JEA)**.
  - Gia cố bảo mật nâng cao (**Security Hardening**): Xác thực 2 yếu tố TOTP (RFC 6238), cơ chế khóa tài khoản lũy tiến và kiểm soát tần suất truy cập Rate Limiting.
  - Đóng gói chuẩn doanh nghiệp trên hạ tầng **Docker Compose** và **Kubernetes (Cloud-Native)**.

---

### Slide 2: Kiến trúc giải pháp & Hạ tầng mạng cô lập
- **Mô hình kiến trúc tổng thể**:
  - `Client` (Swagger UI / PowerShell / CLI) $\rightarrow$ `REST API Gateway (FastAPI)` $\rightarrow$ `Cụm Router Cisco (R1, R2, R3)`.
- **Hạ tầng mạng cô lập (Docker Compose & Kubernetes)**:
  - **API Gateway**: Cổng duy nhất mở ra máy chủ host (Cổng 8000 trên Docker / NodePort 30080 trên K8s), chạy non-root user (UID 10001).
  - **Cụm 3 Router giả lập (R1, R2, R3)**: Chạy dịch vụ SSHv2 nội bộ, **hoàn toàn không mở cổng ra bên ngoài host**, ngăn chặn triệt để mọi hành vi bypass API Gateway.

---

### Slide 3: Phân quyền JEA 2 lớp & Chống Command Injection
- **Phòng thủ chiều sâu 2 lớp (Defense in Depth)**:
  - *Lớp 1 (API Gateway)*: Chuẩn hóa chuỗi, lọc ký tự điều khiển, so khớp chính xác với whitelist hằng số theo vai trò người dùng.
  - *Lớp 2 (Thiết bị Router)*: Ánh xạ vai trò API sang tài khoản SSH có Privilege Level tương ứng (`viewer` $\rightarrow$ Priv 1, `operator` $\rightarrow$ Priv 5, `admin` $\rightarrow$ Priv 15). Thiết bị tự từ chối lệnh vượt cấp bằng `% Invalid input detected at '^' marker.`.
- **Ma trận vai trò $\rightarrow$ Lệnh duyệt trước**:
  | Lệnh được phép | Viewer (Level 1) | Operator (Level 5) | Admin (Level 15) |
  |---|:---:|:---:|:---:|
  | `show version` | ✅ | ✅ | ✅ |
  | `show ip interface brief` | ✅ | ✅ | ✅ |
  | `show ip route` | ❌ | ✅ | ✅ |
  | `show interfaces` | ❌ | ✅ | ✅ |
  | `show running-config` | ❌ | ❌ | ✅ |
- **Triệt tiêu Command Injection**:
  - Chặn 100% toán tử shell (`;`, `&&`, `|`, `` ` ``, `$()`, `\n`) bằng mã phản hồi `HTTP 422 Unprocessable Content`. Chuỗi gửi tới thiết bị lấy từ hằng số whitelist, không nối chuỗi input của người dùng.

---

### Slide 4: Accounting Bất Biến & Chuỗi Băm Mật Mã SHA-256
- **Append-Only SQLite Triggers**:
  - Hai trigger `trg_audit_log_no_update` và `trg_audit_log_no_delete` cấm vĩnh viễn mọi hành vi sửa/xóa log tại tầng cơ sở dữ liệu.
- **Chuỗi băm liên kết (Cryptographic Hash Chain)**:
  - Mỗi bản ghi liên kết mật mã với bản ghi liền trước thông qua `prev_hash`:
    $$\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \parallel \text{Timestamp} \parallel \text{User} \parallel \text{Role} \parallel \text{IP} \parallel \text{Device} \parallel \text{Cmd} \parallel \text{Status} \parallel \text{Output})$$
  - Bất kỳ sự can thiệp trực tiếp nào vào file CSDL đều phá vỡ chuỗi băm và bị phát hiện tức thì qua API `POST /audit/verify`.

---

### Slide 5: Gia Cố Bảo Mật Nâng Cao (Security Hardening)
- **1. Xác thực 2 yếu tố TOTP (RFC 6238)**:
  - Thuật toán HMAC-SHA1 6 chữ số, chu kỳ 30 giây, tương thích Google/Microsoft Authenticator.
  - Kích hoạt 2 bước an toàn (Setup $\rightarrow$ Verify trước khi bật flag).
  - Đăng nhập: Chặn các yêu cầu thiếu hoặc sai mã OTP bằng `HTTP 401 Unauthorized` kèm thông báo chung để chống lộ trạng thái 2FA.
- **2. Chống dò quét & Khóa tài khoản (Account Lockout)**:
  - Nhập sai mật khẩu hoặc OTP $\ge 5$ lần liên tiếp $\rightarrow$ Tự động khóa tài khoản trong **15 phút**, trả về `HTTP 423 Locked`.
  - Tự động bỏ qua băm Bcrypt khi tài khoản đang bị khóa, triệt tiêu rủi ro CPU Exhaustion DoS.
- **3. Kiểm soát tần suất truy cập (IP Rate Limiting)**:
  - Sliding Window in-memory kiểm soát lưu lượng theo IP người gọi:
    - Login: **15 requests/phút/IP** (ngăn chặn brute-force tự động).
    - Toàn Gateway: **120 requests/phút/IP** (ngăn ngừa spam DoS).
    - Phản hồi mã lỗi `HTTP 429 Too Many Requests`.

---

### Slide 6: Triển Khai Cloud-Native Kubernetes (Phase 7)
- **Kiến trúc trên cụm Kubernetes (Namespace: `netsec`)**:
  - **Stateful Safety cho SQLite WAL**: API Deployment cấu hình `replicas: 1` và chiến lược `strategy: Recreate` kết hợp PersistentVolumeClaim 1Gi (`ReadWriteOnce`), loại trừ hoàn toàn nguy cơ tranh chấp khóa file SQLite.
  - **Zero-Touch Bootstrapping**: Sử dụng `initContainers` tự động cài đặt SQLite Triggers và seed tài khoản với mật khẩu đọc từ `Secret`.
  - **Bảo mật mạng Zero-Trust (NetworkPolicy)**: Cấm toàn bộ truy cập SSH từ ngoài namespace hoặc từ các Pod khác, chỉ Pod mang nhãn `app: netsec-api` mới được phép kết nối TCP 22 tới router.
  - **Dịch vụ CoreDNS**: API kết nối router qua tên miền nội bộ `router-r1:22`, `router-r2:22`, `router-r3:22`.

---

### Slide 7: Kết Quả Kiểm Thử Toàn Diện & Đánh Giá
- **Kiểm thử tự động mã nguồn (Pytest)**:
  - Đạt **33/33 tests PASSED** (100% xanh).
  - Bao phủ: Authentication, RBAC, Whitelist, Command Injection (11 payload biến thể + 1 lệnh lạ), SQLite Triggers, Hash Chain Tamper Detection, Fake IOS privilege, TOTP 2FA, Account Lockout, Rate Limiting.
- **Kịch bản nghiệm thu thực tế (`demo.ps1`)**:
  - Đạt **14/14 tests PASSED** (T1 đến T12 chạy thực tế trên container).
- **So sánh giải pháp**:
  - Bảo mật vượt trội so với SSH trực tiếp: Có kiểm soát tập trung, whitelist triệt tiêu injection, audit log bất biến, bảo vệ 2FA và lockout tự động.

---

### Slide 8: Định Hướng Phát Triển & Tổng Kết
- **Đóng góp của đồ án**:
  - Xây dựng thành công hệ thống API Quản trị Thiết bị Mạng An Toàn đạt chuẩn AAA và JEA.
  - Hoàn thành 100% yêu cầu bắt buộc và cả 2 mục nâng cao (TOTP 2FA + Rate Limiting / Account Lockout).
  - Đóng gói hoàn chỉnh hạ tầng Docker Compose và Kubernetes manifests.
- **Hướng mở rộng**:
  - Kết nối trực tiếp vào hạ tầng router thật hoặc Cisco vIOS trong GNS3/EVE-NG.
  - Tích hợp chuẩn xác thực tập trung RADIUS / TACACS+ cho doanh nghiệp lớn.

---

## PHẦN 2: KỊCH BẢN DEMO THỰC TẾ 10 - 15 PHÚT (TỪNG PHÚT)
> [!TIP]
> Bản hướng dẫn chi tiết từng câu nói, từng cú click chuột và vị trí chỉ tay trên màn hình: Xem tại [kich-ban-demo-thao-tac-tay.md](file:///c:/Users/ADMIN/Desktop/cdtn1/docs/kich-ban-demo-thao-tac-tay.md).

| Thời gian | Nội dung trình bày | Thao tác trên màn hình / Lệnh thực hiện | Mục tiêu đạt được |
|---|---|---|---|
| **Phút 0 - 2** | Giới thiệu đề tài, kiến trúc AAA/JEA và mô hình mạng cô lập | - Trình chiếu Slide 1 & Slide 2.<br>- Mở file `docker-compose.yml` giải thích mạng bridge `172.20.0.0/24` và việc cô lập 3 router. | Hội đồng nắm được bài toán, giải pháp và mô hình mạng an toàn. |
| **Phút 2 - 3** | Khởi động hệ thống và kiểm tra Swagger UI | - Terminal: `docker compose ps` (Cả 4 container đều `Up` / `healthy`).<br>- Mở trình duyệt: `http://localhost:8000/docs`.<br>- Gọi `GET /health` $\rightarrow$ Trả về `HTTP 200` (`status: ok`, `version: 1.0.0`). | Chứng minh API Gateway sẵn sàng và cụm 4 container đang chạy ổn định trên Docker. |
| **Phút 3 - 5** | Demo JEA & Phân quyền 2 lớp (Viewer vs Admin) | - Đăng nhập `viewer` $\rightarrow$ Nhận JWT Token.<br>- Gửi lệnh `show version` trên R1 $\rightarrow$ `HTTP 200` OK.<br>- Dùng token Viewer gửi `show running-config` $\rightarrow$ Nhận `HTTP 403 Forbidden`.<br>- Đổi sang token `admin` gửi lại $\rightarrow$ Nhận cấu hình `HTTP 200`. | Thể hiện cơ chế phân quyền RBAC/JEA hoạt động chuẩn xác theo vai trò. |
| **Phút 5 - 7** | Demo Chống Command Injection triệt để | - Gửi payload nguy hiểm: `show version; reload` hoặc `show version | include x`.<br>- Hệ thống từ chối ngay lập tức với mã lỗi `HTTP 422 Unprocessable Content`. | Chứng minh bộ lọc Whitelist triệt tiêu hoàn toàn nguy cơ chèn lệnh. |
| **Phút 7 - 9** | Demo Gia cố bảo mật Phase 6: TOTP 2FA & Khóa tài khoản 5 lần | - Gọi `POST /auth/totp/setup` $\rightarrow$ Nhận secret Base32.<br>- Gọi `POST /auth/totp/verify` kích hoạt 2FA.<br>- Thử đăng nhập không có mã OTP $\rightarrow$ Nhận `HTTP 401` (thông báo chung chống lộ 2FA).<br>- Nhập sai mật khẩu liên tiếp 5 lần $\rightarrow$ Nhận mã lỗi `HTTP 423 Locked`. | Điểm nhấn kỹ thuật Phase 6: Bảo vệ tài khoản tối đa trước brute-force. |
| **Phút 9 - 11** | Demo Kiểm toán Append-Only & Toàn vẹn chuỗi băm SHA-256 | - Gọi `GET /audit/logs` bằng tài khoản Admin: Chỉ rõ các vết `LOGIN_FAIL`, `ACCOUNT_LOCKED`, `DENIED`, `ALLOWED`.<br>- Gọi `POST /audit/verify` $\rightarrow$ Phản hồi `is_valid: true`, quét toàn bộ bản ghi toàn vẹn. | Thuyết phục về tính bất biến và khả năng phát hiện sửa đổi dữ liệu. |
| **Phút 11 - 13** | Demo Triển khai Kubernetes (Phase 7) & NetworkPolicy | - Mở thư mục `deploy/k8s/` giải thích cấu trúc manifests (`00` - `07`).<br>- Trình diễn NetworkPolicy cô lập router SSH và giải pháp `replicas: 1` cho SQLite WAL. | Chứng minh năng lực triển khai Cloud-Native chuẩn đồ án chuyên đề. |
| **Phút 13 - 15** | Chạy Script Tự động hóa `demo.ps1` & Trả lời câu hỏi | - Terminal: `powershell -ExecutionPolicy Bypass -File scripts/demo.ps1`.<br>- 14 bài test T1 - T12 lần lượt hiện `[PASS]` màu xanh.<br>- Lắng nghe và giải đáp câu hỏi của Hội đồng/Giảng viên. | Chốt buổi bảo vệ đạt loại Xuất sắc. |

