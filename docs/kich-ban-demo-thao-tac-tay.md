# KỊCH BẢN DEMO THAO TÁC TAY TRÌNH DIỄN (CHI TIẾT TỪNG BƯỚC)
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn
**Học phần:** Chuyên đề tốt nghiệp KT CNTT 1 · Đại học Nguyễn Tất Thành  
**Thời lượng đề xuất:** 10 – 12 phút  
**Giao diện thực hiện:** Trình duyệt Web (Swagger UI `http://localhost:8000/docs`) & Cửa sổ PowerShell

---

## 0. CHUẨN BỊ TRƯỚC KHI BƯỚC LÊN BÀN THUYẾT TRÌNH

### Bước chuẩn bị trên máy tính (Làm trước khi cắm dây máy chiếu):
1. **Khởi động Docker:**
   - Mở cửa sổ PowerShell tại thư mục dự án `c:\Users\ADMIN\Desktop\cdtn1`:
     ```powershell
     docker compose up -d
     docker compose ps
     ```
   - *Xác nhận:* Cả 4 container (`net_mgmt_api`, `router_r1`, `router_r2`, `router_r3`) đều hiển thị trạng thái `Up (healthy)`.
2. **Mở sẵn tài liệu & công cụ:**
   - Mở sẵn 1 tab trình duyệt Chrome: `http://localhost:8000/docs` (Swagger UI).
   - Giữ nguyên 1 cửa sổ PowerShell tại thư mục dự án để sẵn sàng chạy test tự động.
   - Mở sẵn tab VS Code trỏ vào thư mục `deploy/k8s/` để phòng khi Hội đồng hỏi về Kubernetes.
   - Khi cắm dây máy chiếu: Nhấn tổ hợp phím `Windows + P` $\rightarrow$ chọn **Duplicate** (nhân bản màn hình).

### Danh sách tài khoản ghi nhớ để gõ:
| Tài khoản | Mật khẩu | Quyền hạn chính |
|---|---|---|
| **`viewer`** | `viewer123` | Chỉ xem thông tin cơ bản (`show version`, `show ip interface brief`) |
| **`operator`** | `operator123` | Vận hành & định tuyến (`show ip route`) |
| **`admin`** | `admin123` | Toàn quyền cấu hình (`show running-config`, quản lý TOTP, Audit) |

---

## PHẦN TRÌNH DIỄN THAO TÁC TAY (CHI TIẾT TỪNG BƯỚC)

---

### BƯỚC 1: KHỞI ĐỘNG & KIỂM TRA HỆ THỐNG HEALTH CHECK (1 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Kính thưa Quý Thầy Cô trong Hội đồng, sau đây em xin phép bắt đầu phần demo thực tế hệ thống API Quản Trị Thiết Bị Mạng An Toàn.*  
  > *Hệ thống hiện đang vận hành trên hạ tầng Docker với API Gateway cô lập và 3 router Cisco ảo R1, R2, R3. Đầu tiên, em xin kiểm tra trạng thái toàn vẹn của toàn bộ hệ thống thông qua endpoint `/health`."*

- **Thao tác tay trên Swagger UI:**
  1. Tìm nhóm **General**, click mở rộng `GET /health`.
  2. Bấm nút **Try it out** $\rightarrow$ bấm **Execute** màu xanh dương.

- **Chỉ tay vào màn hình giải thích:**
  - *"Hệ thống phản hồi HTTP `200 OK`. Nội dung trả về `status: "ok"` chứng minh API Gateway đã sẵn sàng tiếp nhận yêu cầu."*

---

### BƯỚC 2: PHÂN QUYỀN THEO VAI TRÒ (JEA) — VIEWER VS ADMIN (3 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Điểm cốt lõi đầu tiên của đồ án là mô hình Just Enough Administration (JEA) — phân quyền tối thiểu theo vai trò. Em sẽ chứng minh điều này bằng tài khoản `viewer` trước, sau đó là tài khoản `admin`."*

#### 2.1. Thao tác với tài khoản `viewer`:
1. **Đăng nhập lấy Token:**
   - Trong nhóm **Authentication**, mở `POST /auth/login` $\rightarrow$ bấm **Try it out**.
   - Điền thông tin vào Request body:
     ```json
     {
       "username": "viewer",
       "password": "viewer123"
     }
     ```
   - Bấm **Execute** $\rightarrow$ Trả về HTTP `200 OK`.
   - Dùng chuột bôi đen và **Copy chuỗi token** trong `"access_token": "..."` (không lấy dấu ngoặc kép).

2. **Gắn Token vào Swagger UI:**
   - Cuộn lên đầu trang Swagger UI, bấm vào nút màu xanh lá cây **Authorize** (hình ổ khóa).
   - Dán token vừa copy vào ô **Value** $\rightarrow$ bấm **Authorize** $\rightarrow$ bấm **Close**.

3. **Xem danh mục lệnh được phép (`GET /commands/allowed`):**
   - Mở nhóm **Commands**, click `GET /commands/allowed` $\rightarrow$ **Try it out** $\rightarrow$ **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống liệt kê chính xác các lệnh mà role VIEWER được phép chạy: `show ip interface brief`, `show version`."*

4. **Thực thi lệnh trong quyền cho phép (`show version` trên R1):**
   - Trong nhóm **Device Management**, mở `POST /devices/{device_id}/commands` $\rightarrow$ bấm **Try it out**.
   - Điền tham số:
     - **`device_id`**: `r1`
     - **Request body**:
       ```json
       {
         "command": "show version"
       }
       ```
   - Bấm **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống trả về HTTP `200 OK`. Router R1 phản hồi banner Cisco IOS Software bản quyền, uptime và thông tin phần cứng qua kết nối SSH nội bộ."*

5. **Thực thi lệnh vượt quyền bị chặn tức thì (`show running-config`):**
   - Vẫn tại mục `POST /devices/{device_id}/commands`, giữ nguyên `device_id`: `r1`, sửa `command` thành:
     ```json
     {
       "command": "show running-config"
     }
     ```
   - Bấm **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống chặn ngay lập tức với mã lỗi HTTP `403 Forbidden` kèm thông báo tiếng Việt: `Vai trò 'viewer' không được cấp quyền thực thi lệnh 'show running-config'`. Lệnh nhạy cảm này bị triệt tiêu từ Gateway, không hề chạm tới router."*

#### 2.2. Nâng quyền với tài khoản `admin`:
- **Lời thoại nói với Hội đồng:**
  > *"Bây giờ em sẽ đăng nhập tài khoản Quản trị viên `admin` để thực hiện lại chính câu lệnh cấu hình này."*
- **Thao tác:**
  1. Quay lại `POST /auth/login`, đổi `username: "admin"`, `password: "admin123"` $\rightarrow$ bấm **Execute**.
  2. Copy `access_token` mới của admin.
  3. Bấm nút **Authorize** trên đầu trang $\rightarrow$ bấm **Logout** token cũ $\rightarrow$ dán token admin mới vào $\rightarrow$ bấm **Authorize** $\rightarrow$ **Close**.
  4. Quay lại `POST /devices/{device_id}/commands`, giữ nguyên `device_id: "r1"` và lệnh `show running-config` $\rightarrow$ bấm **Execute**.
  5. *Chỉ vào màn hình:* *"Lần này hệ thống trả về HTTP `200 OK`. Toàn bộ file cấu hình running-config của Router R1 bao gồm interfaces, password và routing được trích xuất an toàn."*

---

### BƯỚC 3: PHÒNG THỦ CHỐNG COMMAND INJECTION (2 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Khi quản trị mạng tự động hóa, lỗ hổng nguy hiểm nhất là Command Injection — kẻ xấu chèn ký tự điều khiển shell như dấu chấm phẩy hay dấu pipe để phá hoại router. Hệ thống áp dụng bộ lọc Whitelist hằng số tuyệt đối, loại trừ 100% rủi ro nối chuỗi."*

- **Thao tác tay trên màn hình:**
  1. Tại mục `POST /devices/{device_id}/commands` (`device_id: "r1"`), thử gửi payload chèn lệnh phá hoại:
     ```json
     {
       "command": "show version; reload"
     }
     ```
  2. Bấm **Execute**.
  3. *Chỉ vào màn hình:* *"Hệ thống từ chối ngay tại tầng Validation với mã lỗi HTTP `422 Unprocessable Content`: `Lệnh chứa ký tự điều khiển nguy hiểm bị cấm: ';'`. Ký tự độc hại bị triệt tiêu trước khi vào Netmiko."*
  4. Thử thêm một payload chèn toán tử pipe:
     ```json
     {
       "command": "show version | include Cisco"
     }
     ```
  5. Bấm **Execute**.
  6. *Chỉ vào màn hình:* *"Tiếp tục bị chặn bằng HTTP `422`. Điều này chứng minh bất kể kẻ tấn công gửi chuỗi injection tinh vi đến đâu, hệ thống chỉ chấp nhận đúng các hằng số được duyệt trước."*

---

### BƯỚC 4: GIA CỐ BẢO MẬT NÂNG CAO (PHASE 6) — TOTP 2FA & ACCOUNT LOCKOUT (3 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Để gia cố an ninh Gateway theo Phase 6, hệ thống triển khai: (1) Xác thực đa yếu tố TOTP 2FA theo chuẩn RFC 6238 và (2) Khóa tài khoản lũy tiến Account Lockout chống tấn công dò mật khẩu tự động."*

#### 4.1. Demo Xác thực 2 bước TOTP 2FA (RFC 6238):
1. **Khởi tạo Secret 2FA (`POST /auth/totp/setup`):**
   - Đảm bảo Swagger UI đang Authorize bằng tài khoản `admin`.
   - Tìm mục `POST /auth/totp/setup` trong nhóm **Authentication** $\rightarrow$ bấm **Try it out** $\rightarrow$ **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống sinh khóa bí mật Base32 ngẫu nhiên (160-bit entropy) và chuỗi URI provisioning tương thích ứng dụng Google/Microsoft Authenticator."*
   - Copy chuỗi trong trường `"secret": "..."` (ví dụ: `JBSWY3DPEHPK3PXP`).

2. **Kích hoạt an toàn (`POST /auth/totp/verify`):**
   - Mở mục `POST /auth/totp/verify` $\rightarrow$ bấm **Try it out**.
   - *Cách 1 (Dùng điện thoại):* Mở Google Authenticator $\rightarrow$ bấm dấu `+` $\rightarrow$ chọn *Nhập khóa thiết lập* $\rightarrow$ dán secret vào lấy mã 6 số.
   - *Cách 2 (Thao tác nhanh trên laptop):* Mở PowerShell gõ 1 dòng:
     ```powershell
     python -c "import pyotp; print(pyotp.TOTP('DÁN_SECRET_VÀO_ĐÂY').now())"
     ```
   - Nhập mã 6 số nhận được vào ô `code`:
     ```json
     {
       "code": "123456"
     }
     ```
   - Bấm **Execute** $\rightarrow$ Hệ thống phản hồi HTTP `200 OK`: *"Kích hoạt xác thực 2 bước (TOTP 2FA) thành công."*. Cờ `is_totp_enabled` trong CSDL được bật sang `1`.

3. **Thách thức đăng nhập bắt buộc có OTP:**
   - Mở `POST /auth/login`, nhập `username: "admin"`, `password: "admin123"`, để trống trường `otp` $\rightarrow$ bấm **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống từ chối đăng nhập với HTTP `401 Unauthorized` vì tài khoản đã bật bảo vệ 2FA nhưng thiếu mã OTP."*
   - Lấy mã OTP mới và điền vào ô `"otp": "..."` $\rightarrow$ bấm **Execute**.
   - *Chỉ vào màn hình:* *"Khi có đủ cả 2 yếu tố (mật khẩu tĩnh + mã OTP thời gian thực), hệ thống mới cấp phát access token JWT."*

4. **Tắt 2FA để trả về trạng thái mặc định (`POST /auth/totp/disable`):**
   - Mở mục `POST /auth/totp/disable` $\rightarrow$ nhập:
     ```json
     {
       "password": "admin123"
     }
     ```
   - Bấm **Execute** $\rightarrow$ HTTP `200 OK` xác nhận đã tắt 2FA an toàn.

#### 4.2. Demo Khóa tài khoản chống Brute-Force (Account Lockout):
1. **Cố tình nhập sai mật khẩu 5 lần:**
   - Mở lại mục `POST /auth/login`.
   - Điền: `username: "viewer"`, `password: "saimatkhaur"`.
   - Bấm **Execute** lần lượt:
     - *Lần 1, 2, 3, 4:* Hệ thống trả về HTTP `401 Unauthorized`: `Tên đăng nhập hoặc mật khẩu không chính xác.`
     - *Lần 5:* Hệ thống kích hoạt cơ chế khóa và trả về mã lỗi đặc thù:
       ```json
       HTTP 423 Locked
       {
         "detail": "Tài khoản đã bị tạm khóa do nhập sai quá 5 lần liên tiếp. Vui lòng thử lại sau 15 phút."
       }
       ```
2. **Kiểm tra cơ chế phòng thủ DoS CPU:**
   - Thử gõ lại đúng mật khẩu `viewer123` và bấm **Execute**:
   - *Chỉ vào màn hình:* *"Dù lúc này gõ đúng mật khẩu thật, hệ thống vẫn kiên quyết từ chối với HTTP `423 Locked`. Đồng thời, hệ thống tự động bỏ qua thuật toán băm Bcrypt tốn CPU khi tài khoản đang bị khóa, triệt tiêu nguy cơ tấn công từ chối dịch vụ CPU Exhaustion."*

3. **Giải thích tác dụng phụ — Defense-in-Depth thực chiến (nếu Hội đồng hỏi):**
   - *Lời thoại chủ động hoặc khi được hỏi:*
     > *"Thưa Thầy/Cô, hệ thống vừa demo ở bước này đã phát huy đúng tác dụng thiết kế: không chỉ khóa tài khoản `viewer` trong cơ sở dữ liệu, mà còn ghi nhận địa chỉ IP của máy demo vào bộ nhớ RAM như một mối đe dọa. Đây là cơ chế **Defense-in-Depth 2 tầng**: Tầng 1 khóa cấp tài khoản (SQLite), Tầng 2 khóa cấp địa chỉ IP (In-Memory). Vì vậy, trước khi chạy kiểm thử tự động Bước 7, em cần reset trạng thái bảo mật về điểm ban đầu — giống như một môi trường kiểm thử sạch. Đây là thao tác chuẩn trong quy trình kiểm thử bảo mật chuyên nghiệp."*

4. **Reset trạng thái bảo mật chuẩn bị cho Bước 7** *(Thực hiện trên cửa sổ PowerShell)*:
   ```powershell
   docker-compose exec -T api python -c "from src.api.rate_limiter import limiter; limiter.reset(); from src.api.auth import reset_failed_logins; reset_failed_logins('viewer')"
   ```
   - *Chỉ vào màn hình:* *"Lệnh này đồng thời xóa IP lockout khỏi RAM và mở khóa tài khoản `viewer` trong CSDL. Hệ thống trở về trạng thái sạch, sẵn sàng cho bài kiểm thử tự động toàn diện."*

---

### BƯỚC 5: KIỂM TOÁN BẤT BIẾN & XÁC THỰC CHUỖI BĂM SHA-256 (2 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Theo chuẩn bảo mật AAA, mọi thao tác của người dùng từ đăng nhập thất bại, tài khoản bị khóa, lệnh bị cấm đến lệnh thành công đều được ghi nhận bất biến. Đồ án xây dựng cơ chế Cryptographic Hash Chain kết hợp SQLite Trigger cấm sửa xóa."*

- **Thao tác tay trên màn hình:**
  1. Đảm bảo Swagger UI đang Authorize bằng tài khoản `admin`.
  2. Trong nhóm **Audit & Accounting**, mở `GET /audit/logs` $\rightarrow$ bấm **Try it out** $\rightarrow$ bấm **Execute**.
  3. *Chỉ vào màn hình giải thích:*
     - *"Đây là nhật ký kiểm toán. Thầy Cô có thể thấy rõ các bản ghi mà em vừa thao tác: sự kiện `LOGIN_FAIL`, `ACCOUNT_LOCKED` của user viewer, sự kiện `DENIED` khi viewer cố chạy lệnh cấu hình, và sự kiện `ALLOWED` của admin."*
     - *"Mỗi dòng đều chứa trường `prev_hash` và `record_hash` được tính toán bằng hàm băm mật mã SHA-256, liên kết chặt chẽ bản ghi hiện tại với bản ghi trước đó như một cuốn sổ cái blockchain."*
  4. Mở mục `POST /audit/verify` $\rightarrow$ bấm **Try it out** $\rightarrow$ bấm **Execute**.
  5. *Chỉ vào màn hình:* *"Hệ thống duyệt toàn bộ chuỗi băm và phản hồi `is_valid: true` kèm thông báo: `Chuỗi băm nhật ký kiểm toán hoàn toàn nguyên vẹn và hợp lệ.`. Nếu bất kỳ ai can thiệp trực tiếp vào file CSDL SQLite để sửa đổi hay xóa dấu vết, hàm xác thực này sẽ lập tức báo `is_valid: false` và chỉ ra chính xác dòng bị giả mạo."*

---

### BƯỚC 6: KIẾN TRÚC CLOUD-NATIVE KUBERNETES — PHASE 7 (1 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Để nâng cấp hệ thống lên quy mô Cloud-Native theo Phase 7, toàn bộ giải pháp đã được đóng gói thành các manifest Kubernetes chuẩn doanh nghiệp."*

- **Thao tác mở nhanh trên VS Code / Màn hình:**
  1. Mở thư mục `deploy/k8s/` và chỉ vào 3 điểm cốt lõi:
     - **`03-pvc.yaml` & `05-api.yaml`**: Cấu hình Stateful Safety cho SQLite WAL (`replicas: 1`, `strategy: Recreate`) kèm PersistentVolumeClaim, triệt tiêu xung đột file lock.
     - **`05-api.yaml` (InitContainer)**: Tự động khởi tạo bảng, trigger và seed tài khoản trước khi Pod API nhận request.
     - **`06-networkpolicy.yaml`**: Bảo mật Zero-Trust — chặn toàn bộ truy cập SSH từ ngoài namespace, chỉ Pod API Gateway mới được phép kết nối TCP 22 tới các router R1, R2, R3.

---

### BƯỚC 7: CHẠY KIỂM THỬ TỰ ĐỘNG CHỐT KẾT QUẢ (1 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Để chứng minh toàn bộ 14 tiêu chí kỹ thuật đều vận hành tự động và ổn định, em xin phép chạy kịch bản kiểm thử tích hợp tự động hóa qua PowerShell."*

- **Thao tác tay trên màn hình:**
  1. Chuyển sang cửa sổ PowerShell đã mở sẵn tại thư mục dự án.
  2. Gõ lệnh:
     ```powershell
     powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
     ```
  3. Nhấn **Enter** và để script tự động thực thi.
  4. Màn hình lần lượt in ra màu xanh từ T1 đến T12:
     - `T1: Health Check`
     - `T2: Login Viewer / Operator / Admin`
     - `T3 - T4: Phân quyền JEA & Chặn vượt quyền`
     - `T5: Chống Command Injection 5 payloads`
     - `T6 - T7: Lệnh Operator & Admin`
     - `T8 - T9: Audit Log & Hash Chain Verification`
     - `T10: Chặn Token giả mạo`
     - `T11: TOTP 2FA`
     - `T12: Khóa tài khoản 5 lần`
  5. Dòng tổng kết cuối cùng hiện lên:
     ```text
     ==================================================================
     KET QUA DEMO: 14 PASSED / 14 TOTAL
     ==================================================================
     ```

---

### BƯỚC 8: LỜI KẾT & MỜI HỘI ĐỒNG ĐẶT CÂU HỎI

- **Lời kết tự tin:**
  > *"Kính thưa Quý Thầy Cô trong Hội đồng, phần trình diễn vừa rồi đã chứng minh hệ thống hoàn thành 100% các mục tiêu đồ án đề ra từ kiến trúc mạng cô lập, phân quyền JEA 2 lớp, chống Command Injection, kiểm toán chuỗi băm bất biến và các tính năng gia cố bảo mật nâng cao TOTP 2FA, Account Lockout trên cả Docker lẫn Kubernetes.*  
  > *Em xin trân trọng cảm ơn Thầy Cô đã chú ý lắng nghe và em rất mong nhận được những câu hỏi, góp ý từ Hội đồng. Em xin cảm ơn!"*
