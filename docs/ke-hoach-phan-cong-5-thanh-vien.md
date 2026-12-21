# KẾ HOẠCH PHÂN CÔNG NHIỆM VỤ ĐỀ TÀI (5 THÀNH VIÊN)
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn
**Học phần:** Chuyên đề tốt nghiệp KT CNTT 1 · Đại học Nguyễn Tất Thành  
**Phạm vi tài liệu phân công:** Hạ tầng Docker Compose, REST API Gateway, AAA/JEA, Whitelist Injection, Cryptographic Hash Chain, Security Hardening *(Lưu ý: repo vẫn có sẵn manifest Kubernetes trong `deploy/k8s/`; nhóm cần thống nhất có đưa K8s vào báo cáo hay không và đối chiếu đóng góp thực tế với `git log` khi nộp bài)*.

---

## 1. MA TRẬN PHÂN CÔNG CÔNG VIỆC TỔNG THỂ

| STT | Thành viên | Vai trò phụ trách | Module & Công việc chính | Sản phẩm đầu ra |
|:---:|---|---|---|---|
| **1** | **Thành viên 1**<br>*(Trưởng nhóm)* | **Kiến trúc Hệ thống & API Gateway Core** | • Thiết kế kiến trúc tổng thể, hạ tầng mạng cô lập Docker Compose.<br>• Xây dựng khung ứng dụng FastAPI Gateway (`src/api/main.py`, `config.py`).<br>• Lập trình driver Netmiko SSHv2 bất đồng bộ (`src/api/device.py`).<br>• Quản trị tiến độ chung và tổng hợp báo cáo. | • `docker-compose.yml`<br>• `deploy/Dockerfile.api`<br>• `src/api/main.py`<br>• `src/api/device.py` |
| **2** | **Thành viên 2** | **Xác thực AAA & Phân quyền JEA (RBAC)** | • Thiết kế mô hình JEA phân quyền 2 lớp (`src/api/rbac.py`).<br>• Xây dựng hệ thống tài khoản, băm mật khẩu Bcrypt, cấp phát JWT HS256 (`src/api/auth.py`).<br>• Ánh xạ vai trò (Viewer, Operator, Admin) sang Privilege Level SSH Cisco (Level 1, 5, 15).<br>• Xây dựng script khởi tạo dữ liệu (`scripts/seed_users.py`). | • `src/api/rbac.py`<br>• `src/api/auth.py`<br>• `scripts/seed_users.py` |
| **3** | **Thành viên 3** | **Chống Command Injection & Cụm Router Ảo** | • Xây dựng bộ lọc Whitelist hằng số so khớp chính xác (`src/api/whitelist.py`).<br>• Chặn 100% ký tự điều khiển nguy hiểm (`;`, `\|`, `&`, `` ` ``, `$`, `>`, `<`, `\n`, `\r`, `\x00`).<br>• Xây dựng dịch vụ giả lập Cisco IOS CLI Daemon trên 3 container R1, R2, R3.<br>• Kiểm thử các vector tấn công bypass và chèn mã độc vào router. | • `src/api/whitelist.py`<br>• `deploy/Dockerfile.fake_ios`<br>• Fake IOS Daemon |
| **4** | **Thành viên 4** | **Kiểm toán Bất biến & Chuỗi băm SHA-256** | • Thiết kế CSDL SQLite WAL Mode (`src/api/database.py`).<br>• Xây dựng SQLite Triggers cấm sửa/xóa log vĩnh viễn.<br>• Lập trình thuật toán Cryptographic Hash Chain SHA-256 (`src/api/audit.py`).<br>• Xây dựng API tra cứu lịch sử và kiểm định toàn vẹn `POST /audit/verify`. | • `src/api/database.py`<br>• `src/api/audit.py`<br>• CSDL `audit.db` |
| **5** | **Thành viên 5** | **Gia cố Bảo mật Phase 6 & Kiểm thử Demo** | • Triển khai xác thực 2 yếu tố TOTP 2FA (RFC 6238 - `pyotp`).<br>• Triển khai cơ chế Account Lockout (khóa 15p sau 5 lần sai) & Rate Limiting IP (`src/api/rate_limiter.py`).<br>• Xây dựng bộ script kiểm thử tích hợp tự động 14/14 tests (`scripts/demo.ps1`).<br>• Xây dựng kịch bản trình diễn thao tác tay trước Hội đồng. | • `src/api/rate_limiter.py`<br>• `scripts/demo.ps1`<br>• `docs/kich-ban-demo-thao-tac-tay.md` |

---

## 2. CHI TIẾT NHIỆM VỤ & TRÁCH NHIỆM TỪNG THÀNH VIÊN

### Thành viên 1: Trưởng nhóm — Kiến trúc Hạ tầng & API Gateway
- **Mục tiêu:** Đảm bảo toàn bộ hệ thống vận hành ổn định trên hạ tầng Docker, luồng dữ liệu thông suốt từ Client đến các Router.
- **Nhiệm vụ cụ thể:**
  1. Cấu hình mạng Docker `net_management` (Subnet `172.20.0.0/24`), cô lập hoàn toàn port 22 của router bên trong mạng nội bộ.
  2. Viết Dockerfile tối ưu cho API Gateway chạy bằng non-root user (`appuser` UID 10001).
  3. Xây dựng các router endpoints trong `src/api/main.py`: health check, routing lệnh tới thiết bị.
  4. Lập trình module kết nối Netmiko SSHv2 bất đồng bộ (`asyncio.to_thread`), bắt lỗi timeout và xử lý ngắt kết nối SSH.
- **Nội dung thuyết trình trước Hội đồng:** Trình bày Slide Giới thiệu đề tài, Kiến trúc tổng thể hệ thống và Mô hình hạ tầng mạng cô lập Docker.

---

### Thành viên 2: Xác thực AAA & Phân quyền JEA (RBAC)
- **Mục tiêu:** Hiện thực hóa chuẩn AAA và mô hình Just Enough Administration (phân quyền tối thiểu theo vai trò).
- **Nhiệm vụ cụ thể:**
  1. Định nghĩa Enum `Role` (VIEWER, OPERATOR, ADMIN) và cấu trúc phân quyền JEA.
  2. Triển khai băm mật khẩu chuẩn Bcrypt với Salt ngẫu nhiên chống Rainbow Table.
  3. Cấp phát và giải mã JWT Access Token (thuật toán HS256, tự động hết hạn sau 30 phút).
  4. Ánh xạ vai trò API Gateway sang tài khoản SSH tương ứng trên Router:
     - `Viewer` $\rightarrow$ `viewer` (Privilege Level 1).
     - `Operator` $\rightarrow$ `operator` (Privilege Level 5).
     - `Admin` $\rightarrow$ `admin` (Privilege Level 15).
  5. Viết script `seed_users.py` khởi tạo tài khoản an toàn với cơ chế tự động mở khóa khi reset.
- **Nội dung thuyết trình trước Hội đồng:** Trình bày Slide Cơ chế Xác thực JWT và Phân quyền JEA 2 lớp giữa Gateway và Router.

---

### Thành viên 3: Phòng thủ Command Injection & Cụm Router Ảo
- **Mục tiêu:** Bảo vệ thiết bị mạng khỏi 100% các cuộc tấn công chèn lệnh shell độc hại và vận hành cụm Router ảo.
- **Nhiệm vụ cụ thể:**
  1. Xây dựng engine Whitelist trong `src/api/whitelist.py` bằng kiểm tra độ dài ($\le 64$), chuẩn hóa chuỗi và so khớp chính xác (exact match) với hằng số trong `set` (không dùng regex).
  2. Lập danh sách ký tự cấm `FORBIDDEN_CHARS` chặn triệt để: `\n`, `\r`, `\x00`, `;`, `|`, `&`, `` ` ``, `$`, `>`, `<`.
  3. Đảm bảo lệnh gửi xuống thiết bị là chuỗi hằng số được chuẩn hóa (Canonical Command), loại trừ việc nối chuỗi thô từ người dùng.
  4. Xây dựng Dockerfile và cấu hình 3 router Cisco ảo R1, R2, R3 với đầy đủ banner bản quyền, bảng định tuyến và running-config.
- **Nội dung thuyết trình trước Hội đồng:** Trình bày Slide Cơ chế Phòng thủ Command Injection và Demo kịch bản chặn mã độc (Bước 3).

---

### Thành viên 4: Kiểm toán Bất biến (Accounting) & Chuỗi băm SHA-256
- **Mục tiêu:** Đảm bảo mọi hoạt động trên Gateway đều được ghi vết bất biến, không thể chối bỏ (Non-Repudiation) và chống làm giả log.
- **Nhiệm vụ cụ thể:**
  1. Cấu hình CSDL SQLite chạy chế độ WAL (Write-Ahead Logging) tránh xung đột ghi/đọc.
  2. Viết 2 SQLite Triggers: `trg_audit_log_no_update` và `trg_audit_log_no_delete` cấm 100% thao tác can thiệp trực tiếp vào bảng `audit_log`.
  3. Lập trình thuật toán Cryptographic Hash Chain: Mỗi bản ghi mới băm SHA-256 từ `prev_hash` và toàn bộ dữ liệu thao tác.
  4. Xây dựng hàm `verify_hash_chain()` kiểm tra toàn vẹn chuỗi băm từ bản ghi đầu tiên (Genesis Hash) đến hiện tại.
- **Nội dung thuyết trình trước Hội đồng:** Trình bày Slide Kiểm toán Bất biến & Chuỗi băm mật mã SHA-256, Demo tra cứu log và xác thực toàn vẹn (Bước 5).

---

### Thành viên 5: Gia cố Bảo mật Nâng cao & Kiểm thử Tự động hóa
- **Mục tiêu:** Nâng cấp an ninh Gateway đạt chuẩn doanh nghiệp (Phase 6) và chứng minh hệ thống đạt 14/14 tiêu chí kiểm thử.
- **Nhiệm vụ cụ thể:**
  1. Tích hợp thư viện `pyotp`, xây dựng API xác thực đa yếu tố TOTP 2FA (RFC 6238) gồm Setup, Verify và Disable.
  2. Lập trình cơ chế Account Lockout: Tự động khóa tài khoản 15 phút sau 5 lần sai mật khẩu/OTP (HTTP 423), bỏ qua Bcrypt chống DoS CPU.
  3. Xây dựng module In-Memory Rate Limiting (`rate_limiter.py`): 120 req/phút toàn API, 15 req/phút cho đăng nhập (HTTP 429).
  4. Viết kịch bản tự động hóa [scripts/demo.ps1](file:///c:/Users/ADMIN/Desktop/cdtn1/scripts/demo.ps1) kiểm thử tự động toàn diện T1 $\rightarrow$ T12.
  5. Xây dựng và trực tiếp thao tác kịch bản demo tay [docs/kich-ban-demo-thao-tac-tay.md](file:///c:/Users/ADMIN/Desktop/cdtn1/docs/kich-ban-demo-thao-tac-tay.md).
- **Nội dung thuyết trình trước Hội đồng:** Trình bày Slide Gia cố Bảo mật Phase 6 (TOTP, Lockout, Rate Limit) và chạy kịch bản kiểm thử tự động 14/14 PASSED chốt kết quả (Bước 7).

---

## 3. PHÂN CÔNG VAI TRÒ TRONG BUỔI BÁO CÁO & DEMO

```
[BẮT ĐẦU BUỔI BÁO CÁO]
       │
       ├── 1. Thành viên 1: Giới thiệu đề tài, Mục tiêu & Kiến trúc Docker cô lập (Slide 1, 2)
       │
       ├── 2. Thành viên 2: Trình bày Mô hình AAA & Phân quyền JEA 2 lớp (Slide 3)
       │                    Thực hiện Demo Bước 2.1 (Viewer) & Bước 2.2 (Admin)
       │
       ├── 3. Thành viên 3: Trình bày Cơ chế Chống Command Injection (Slide 3)
       │                    Thực hiện Demo Bước 3 (Chặn 2 payload injection nguy hiểm)
       │
       ├── 4. Thành viên 4: Trình bày Accounting Bất biến & Chuỗi băm SHA-256 (Slide 4)
       │                    Thực hiện Demo Bước 5 (Tra cứu log & Xác thực toàn vẹn is_valid: true)
       │
       ├── 5. Thành viên 5: Trình bày Gia cố Bảo mật Phase 6 & Đánh giá kết quả (Slide 5, 7, 8)
       │                    Thực hiện Demo Bước 4 (TOTP 2FA & Lockout 5 lần)
       │                    Thực hiện Demo Bước 7 (Chạy scripts/demo.ps1 đạt 14/14 PASSED)
       │
[KẾT THÚC & VẤN ĐÁP HỘI ĐỒNG - CẢ 5 THÀNH VIÊN CÙNG TRẢ LỜI THEO CHUYÊN MÔN]
```

