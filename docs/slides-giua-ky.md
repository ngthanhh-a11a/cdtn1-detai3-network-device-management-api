# BÁO CÁO TIẾN ĐỘ & DEMO GIỮA KỲ (TUẦN 4)
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn

---

## PHẦN 1: OUTLINE 5 SLIDE THUYẾT TRÌNH

### Slide 1: Đề tài & Mục tiêu dự án
- **Tên đề tài**: API quản trị thiết bị mạng an toàn: Xác thực, phân quyền theo vai trò (JEA) và kiểm toán hoạt động.
- **Học phần**: Chuyên đề tốt nghiệp KT CNTT 1 - Đại học Nguyễn Tất Thành.
- **Bối cảnh vấn đề**:
  - Quản trị thiết bị mạng truyền thống qua SSH trực tiếp đối mặt với rủi ro lộ credential, khó kiểm soát đặc quyền cấp phát vượt mức, và thiếu vết kiểm toán tập trung.
- **Mục tiêu cốt lõi**:
  - Triển khai mô hình **AAA** (Authentication, Authorization, Accounting) kết hợp nguyên lý **Just Enough Administration (JEA)**.
  - Thay thế SSH thủ công bằng dịch vụ REST API tập trung, bảo vệ 2 lớp: kiểm soát whitelist tại Gateway và privilege level trên router.
- **Thành viên thực hiện**: [Tên sinh viên] (Mã số SV: ...).

---

### Slide 2: Kiến trúc giải pháp & Mô hình mạng
- **Mô hình kiến trúc tổng thể**:
  - `Client` (Swagger UI / PowerShell / cURL) $\rightarrow$ `REST API Gateway (FastAPI)` $\rightarrow$ `Mạng thiết bị (Cisco IOS SSHv2)`.
- **Thành phần công nghệ**:
  - **Dịch vụ API**: Python 3.12, FastAPI, PyJWT, Pydantic, Bcrypt, Netmiko.
  - **Cơ sở dữ liệu**: SQLite WAL mode, bảng `audit_log` append-only, SQLite Triggers chống sửa/xóa, chuỗi băm SHA-256.
  - **Môi trường hạ tầng**: Docker Compose đóng gói hệ thống trên dải mạng bridge nội bộ `172.20.0.0/24`:
    - API Gateway (`172.20.0.10`) mở cổng 8000 duy nhất ra máy chủ host.
    - Cụm router R1 (`172.20.0.11`), R2 (`172.20.0.12`), R3 (`172.20.0.13`) nằm ẩn trong mạng cô lập (không publish port ra ngoài).

---

### Slide 3: Phân quyền 2 lớp & Whitelist chống Command Injection
- **Phòng thủ chiều sâu 2 lớp (Defense in Depth)**:
  - *Lớp 1 (API Gateway)*: Chuẩn hóa chuỗi, lọc tuyệt đối ký tự điều khiển/toán tử shell, so khớp chính xác với whitelist hằng số theo vai trò.
  - *Lớp 2 (Router)*: Ánh xạ vai trò API sang tài khoản SSH có Privilege Level tương ứng (`viewer` $\rightarrow$ Priv 1, `operator` $\rightarrow$ Priv 5, `admin` $\rightarrow$ Priv 15). Thiết bị tự chặn lệnh vượt cấp bằng `% Invalid input detected at '^' marker.`.
- **Ma trận vai trò $\rightarrow$ Lệnh duyệt trước**:
  | Lệnh đã duyệt | Viewer (Level 1) | Operator (Level 5) | Admin (Level 15) |
  |---|:---:|:---:|:---:|
  | `show version` | ✅ | ✅ | ✅ |
  | `show ip interface brief` | ✅ | ✅ | ✅ |
  | `show ip route` | ❌ | ✅ | ✅ |
  | `show interfaces` | ❌ | ✅ | ✅ |
  | `show running-config` | ❌ | ❌ | ✅ |
- **Chống Command Injection triệt để**:
  - Chặn ngay lập tức chuỗi có độ dài > 64 ký tự hoặc chứa các ký tự: `;`, `|`, `&`, `` ` ``, `$`, `>`, `<`, `\n`, `\r`, `\x00` (HTTP 422).
  - Chuỗi gửi tới thiết bị được lấy từ hằng số hệ thống, không nối chuỗi input của người dùng.

---

### Slide 4: Accounting Append-Only & Kịch bản kiểm thử T1 - T10
- **Cơ chế Accounting bất biến (Append-Only)**:
  - Trigger SQLite `BEFORE UPDATE` và `BEFORE DELETE` cưỡng chế cấm mọi hành vi sửa/xóa log.
  - Chuỗi băm SHA-256: Bản ghi sau liên kết mật mã với bản ghi trước (`prev_hash`). Bất kỳ sự sửa đổi trực tiếp vào file CSDL đều bị script `verify_chain` phát hiện tức thì.
  - Ghi vết 100% sự kiện: `LOGIN_OK`, `LOGIN_FAIL`, `ALLOWED`, `DENIED`, `ERROR`.
- **Bộ 10 kịch bản kiểm thử tự động (T1 - T10)**:
  - T1: Health check 200 OK.
  - T2: Xác thực JWT (login đúng trả về token, sai trả về 401).
  - T3: Viewer chạy lệnh hợp lệ `show version`.
  - T4: Viewer chạy lệnh cấm `show running-config` $\rightarrow$ 403 Forbidden.
  - T5: Chèn lệnh nguy hiểm (Injection) $\rightarrow$ 422 Unprocessable Content.
  - T6: Operator chạy `show ip route` trên R2.
  - T7: Admin chạy `show running-config` trên R3.
  - T8: Tra cứu `/audit/logs` (Admin thấy toàn bộ, Viewer chỉ thấy lịch sử cá nhân).
  - T9: Thử nghiệm sửa/xóa log bị trigger chặn và kiểm tra tính toàn vẹn chuỗi băm.
  - T10: Token giả mạo chữ ký hoặc hết hạn bị từ chối với HTTP 401.

---

### Slide 5: Tiến độ thực tế & Kế hoạch 3 tuần cuối
- **Kết quả đạt được tại mốc Giữa kỳ (Tuần 4)**:
  - Đạt 100% yêu cầu kỹ thuật giai đoạn 1: REST API FastAPI, Netmiko SSHv2, Fake IOS 3 router, Whitelist chống Injection, Accounting append-only với SHA-256 chain.
  - Đóng gói hoàn chỉnh Docker Compose với non-root container, named volume an toàn và mạng cô lập.
  - Bộ kiểm thử tự động Pytest (29 test) và PowerShell script `demo.ps1` đạt 100% xanh.
- **Kế hoạch Tuần 5 - Tuần 7**:
  - *Tuần 5*: Triển khai lên cụm **Kubernetes (kind)** với Deployment, Service, Secret, PVC; Tích hợp 2 tính năng nâng cao: **Xác thực 2 yếu tố TOTP (2FA)** và **Rate Limiting / Khóa tài khoản khi login sai $\ge$ 5 lần**.
  - *Tuần 6*: Quét an toàn mã nguồn (`bandit`, `pip-audit`) và bảo mật container image (`Trivy`); Hoàn thiện dự thảo báo cáo kỹ thuật.
  - *Tuần 7*: Hoàn tất sản phẩm cuối, video dự phòng và bảo vệ đồ án tốt nghiệp.

---

## PHẦN 2: KỊCH BẢN DEMO GIỮA KỲ 10 PHÚT (TỪNG PHÚT)

| Thời gian | Nội dung trình bày | Thao tác trên màn hình / Lệnh thực hiện | Mục tiêu đạt được |
|---|---|---|---|
| **Phút 0 - 2** | Giới thiệu đề tài, kiến trúc hệ thống và mô hình phân quyền JEA | Trình chiếu Slide 1 & Slide 2. Mở file `docker-compose.yml` chỉ rõ mạng bridge nội bộ `172.20.0.0/24` và các container. | Giảng viên nắm được bài toán, giải pháp và mô hình mạng cô lập. |
| **Phút 2 - 3** | Khởi chạy hệ thống và kiểm tra tính sẵn sàng | Chạy lệnh: `docker compose up -d`<br>Kiểm tra container: `docker compose ps`<br>Mở Swagger UI: `http://localhost:8000/docs` | Chứng minh hệ thống triển khai nhanh gọn, các dịch vụ hoạt động đồng bộ. |
| **Phút 3 - 5** | Demo Đăng nhập, Xác thực JWT và Phân quyền Viewer vs Admin | - Thực hiện trên Swagger UI hoặc PowerShell: Đăng nhập sai mật khẩu $\rightarrow$ HTTP 401.<br>- Đăng nhập `viewer_user` lấy Token $\rightarrow$ Chạy `show version` $\rightarrow$ 200 OK.<br>- Dùng token Viewer chạy `show running-config` $\rightarrow$ HTTP 403 Forbidden. | Thể hiện cơ chế xác thực JWT chuẩn chỉ và phân quyền RBAC có hiệu lực. |
| **Phút 5 - 7** | Demo Chống Command Injection & Phòng thủ chiều sâu | - Thử chèn lệnh: `show version; reload`, `show version | include x` $\rightarrow$ Bị chặn ngay với HTTP 422.<br>- Chuyển sang tài khoản `operator_user` chạy `show ip route` $\rightarrow$ 200 OK.<br>- Chuyển sang `admin_user` chạy `show running-config` $\rightarrow$ 200 OK. | Chứng minh bộ lọc Whitelist triệt tiêu hoàn toàn rủi ro Command Injection. |
| **Phút 7 - 8.5** | Demo Tính năng Kiểm toán Append-Only & Toàn vẹn chuỗi băm | - Dùng quyền Admin gọi `GET /audit/logs`: Chỉ rõ các vết `LOGIN_FAIL`, `DENIED`, `ALLOWED` được ghi nhận đầy đủ.<br>- Chạy script: `python scripts/verify_chain.py` $\rightarrow$ Báo toàn vẹn 100%.<br>- Thử thực hiện lệnh SQL `DELETE FROM audit_log` trong container $\rightarrow$ Bị SQLite Trigger chặn đứng. | Thuyết phục tuyệt đối về tính toàn vẹn và bất biến của dữ liệu kiểm toán. |
| **Phút 8.5 - 9.5** | Chạy Script Tự động hóa Toàn diện `demo.ps1` | Chạy lệnh trong terminal: `powershell -File scripts/demo.ps1`<br>Cả 10 kịch bản T1 - T10 lần lượt hiện `[PASS]` màu xanh. | Chứng minh tính ổn định, tự động hóa cao và độ tin cậy của mã nguồn. |
| **Phút 9.5 - 10** | Tóm tắt kết quả, định hướng giai đoạn tiếp theo và giải đáp câu hỏi | Trình chiếu Slide 5. Lắng nghe nhận xét và trả lời câu hỏi của Hội đồng/Giảng viên. | Chốt mốc giữa kỳ đạt loại Xuất sắc. |

