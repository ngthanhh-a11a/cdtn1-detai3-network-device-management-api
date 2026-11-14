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
   - Mở sẵn 1 tab trình duyệt Chrome: `http://localhost:8000/docs`.
   - Giữ nguyên 1 cửa sổ PowerShell tại thư mục dự án để sẵn sàng chạy test tự động ở bước cuối.
   - Khi cắm dây máy chiếu: Nhấn tổ hợp phím `Windows + P` $\rightarrow$ chọn **Duplicate** (nhân bản màn hình) để thao tác trên laptop trùng khớp hoàn toàn với màn hình chiếu.

### Danh sách tài khoản ghi nhớ để gõ:
- **Viewer:** `viewer` / `viewer123` *(Chỉ xem `show version`)*
- **Admin:** `admin` / `admin123` *(Toàn quyền, cấu hình & kiểm toán)*

---

## PHẦN TRÌNH DIỄN THAO TÁC TAY (TỪNG PHÚT)

---

### BƯỚC 1: KHỞI ĐỘNG & KIỂM TRA HỆ THỐNG HEALTH CHECK (1 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Kính thưa Thầy Cô và Hội đồng, sau đây em xin phép bắt đầu phần demo thực tế hệ thống API Quản Trị Thiết Bị Mạng An Toàn.*  
  > *Hệ thống của em hiện đang vận hành trên cụm Docker với API Gateway cô lập và 3 router Cisco ảo R1, R2, R3. Đầu tiên, em xin kiểm tra trạng thái toàn vẹn của toàn bộ hệ thống thông qua endpoint `/health`."*

- **Thao tác tay trên màn hình:**
  1. Trên Swagger UI (`http://localhost:8000/docs`), tìm nhóm **Health Check**, click mở rộng `GET /health`.
  2. Bấm nút **Try it out**.
  3. Bấm nút **Execute** màu xanh dương.

- **Chỉ tay vào màn hình giải thích:**
  - *"Hệ thống trả về HTTP `200 OK`. Trong nội dung JSON, trường `status: ok` và cả 3 thiết bị `r1`, `r2`, `r3` đều có trạng thái `healthy: true` với độ trễ phản hồi dưới 10ms. Điều này chứng minh API Gateway đã kết nối SSH sẵn sàng tới toàn bộ các router nội bộ."*

---

### BƯỚC 2: PHÂN QUYỀN THEO VAI TRÒ (JEA) — VIEWER VS ADMIN (3 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Điểm cốt lõi đầu tiên của đồ án là mô hình Just Enough Administration (JEA). Người dùng chỉ được cấp quyền tối thiểu đúng với vai trò của mình. Em sẽ chứng minh điều này bằng cách đăng nhập tài khoản `viewer` trước, sau đó là tài khoản `admin`."*

#### 2.1. Thao tác với tài khoản `viewer`:
1. **Đăng nhập lấy Token:**
   - Tìm mục `POST /auth/login`, click mở rộng $\rightarrow$ bấm **Try it out**.
   - Điền thông tin vào Request body:
     ```json
     {
       "username": "viewer",
       "password": "viewer123"
     }
     ```
   - Bấm **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống trả về HTTP `200 OK` kèm access token JWT ký bằng thuật toán HS256."*
   - Dùng chuột bôi đen và Copy toàn bộ chuỗi trong `"access_token": "..."` (không copy dấu ngoặc kép).

2. **Gắn Token vào phiên làm việc:**
   - Cuộn lên đầu trang Swagger UI, bấm vào nút màu xanh lá cây **Authorize** (có hình ổ khóa).
   - Dán token vừa copy vào ô **Value** $\rightarrow$ bấm nút **Authorize** $\rightarrow$ bấm **Close**.

3. **Thực thi lệnh trong quyền cho phép (`show version`):**
   - Cuộn xuống mục **Device Operations**, mở `POST /execute` $\rightarrow$ bấm **Try it out**.
   - Điền Request body:
     ```json
     {
       "device": "r1",
       "command": "show version"
     }
     ```
   - Bấm **Execute**.
   - *Chỉ vào màn hình:* *"Tài khoản viewer có quyền xem thông tin cơ bản. Router R1 phản hồi mã HTTP `200 OK` hiển thị đầy đủ banner Cisco IOS Software bản quyền và cấu hình phần cứng."*

4. **Thực thi lệnh vượt quyền bị chặn (`show running-config`):**
   - Vẫn tại mục `POST /execute`, sửa `command` thành `show running-config`:
     ```json
     {
       "device": "r1",
       "command": "show running-config"
     }
     ```
   - Bấm **Execute**.
   - *Chỉ vào màn hình:* *"Ngay lập tức, hệ thống từ chối yêu cầu và trả về mã lỗi HTTP `403 Forbidden` kèm thông báo: `Vai trò 'viewer' không được cấp quyền thực thi lệnh 'show running-config'`. Lệnh nhạy cảm này hoàn toàn không được gửi đến router."*

#### 2.2. Thao tác nâng quyền với `admin`:
- **Lời thoại nói với Hội đồng:**
  > *"Bây giờ, em sẽ đăng nhập bằng tài khoản Quản trị viên `admin` để thực hiện lại chính câu lệnh cấu hình này."*
- **Thao tác:**
  1. Quay lại `POST /auth/login`, sửa `username` thành `admin`, `password` thành `admin123` $\rightarrow$ bấm **Execute**.
  2. Copy chuỗi `access_token` mới của admin.
  3. Bấm lại nút **Authorize** trên đầu trang $\rightarrow$ bấm **Logout** token cũ $\rightarrow$ dán token admin mới vào $\rightarrow$ bấm **Authorize** $\rightarrow$ **Close**.
  4. Quay lại `POST /execute`, giữ nguyên lệnh `show running-config` trên `r1` $\rightarrow$ bấm **Execute**.
  5. *Chỉ vào màn hình:* *"Lần này hệ thống trả về HTTP `200 OK`. Toàn bộ file cấu hình chạy của Router R1 bao gồm interfaces, hostname, routing được trích xuất an toàn."*

---

### BƯỚC 3: PHÒNG THỦ CHỐNG COMMAND INJECTION (2 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Khi quản trị mạng bằng phần mềm, lỗ hổng nguy hiểm nhất là Command Injection — kẻ xấu chèn ký tự điều khiển shell như dấu chấm phẩy hay dấu gạch đứng để nối lệnh phá hoại. Hệ thống của em áp dụng phương pháp Defense-in-Depth với danh sách Whitelist hằng số tuyệt đối, loại trừ hoàn toàn nguy cơ nối chuỗi."*

- **Thao tác tay trên màn hình:**
  1. Tại mục `POST /execute`, thử gửi payload chèn lệnh phá hoại:
     ```json
     {
       "device": "r1",
       "command": "show version; reload"
     }
     ```
  2. Bấm **Execute**.
  3. *Chỉ vào màn hình:* *"Hệ thống chặn ngay từ tầng Pydantic Validation và trả về HTTP `422 Unprocessable Content`. Ký tự `; reload` bị từ chối trước khi kịp chạm tới tầng kết nối SSH."*
  4. Thử thêm một payload chèn toán tử pipe:
     ```json
     {
       "device": "r1",
       "command": "show version | include Cisco"
     }
     ```
  5. Bấm **Execute**.
  6. *Chỉ vào màn hình:* *"Tiếp tục bị chặn bằng HTTP `422`. Điều này chứng minh bất kể kẻ tấn công gửi chuỗi injection tinh vi đến đâu, hệ thống chỉ chấp nhận đúng các hằng số được duyệt trước."*

---

### BƯỚC 4: GIA CỐ BẢO MẬT NÂNG CAO (PHASE 6) — TOTP 2FA & ACCOUNT LOCKOUT (3 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Để đạt điểm xuất sắc cho 2 mục bảo mật nâng cao của Phase 6, hệ thống triển khai: (1) Xác thực đa yếu tố TOTP 2FA theo chuẩn RFC 6238 và (2) Cơ chế khóa tài khoản tự động Account Lockout chống tấn công dò mật khẩu Brute-Force."*

#### 4.1. Demo Xác thực 2 bước TOTP 2FA (RFC 6238):
1. **Khởi tạo Secret 2FA (`POST /auth/totp/setup`):**
   - Đảm bảo Swagger UI đang Authorize bằng tài khoản `admin`.
   - Tìm mục `POST /auth/totp/setup` $\rightarrow$ bấm **Try it out** $\rightarrow$ bấm **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống sinh khóa bí mật Base32 ngẫu nhiên (160-bit entropy) và URI chuẩn `otpauth://` tương thích Google Authenticator / Microsoft Authenticator."*
   - Copy chuỗi trong trường `"secret": "..."` (ví dụ: `JBSWY3DPEHPK3PXP`).

2. **Kích hoạt an toàn (`POST /auth/totp/verify`):**
   - Mở mục `POST /auth/totp/verify` $\rightarrow$ bấm **Try it out**.
   - Mở nhanh 1 cửa sổ PowerShell phụ gõ lệnh lấy mã 6 số tức thì từ secret:
     ```powershell
     python -c "import pyotp; print(pyotp.TOTP('DÁN_SECRET_VÀO_ĐÂY').now())"
     ```
   - Nhập mã 6 số nhận được vào Request body `{"code": "123456"}` $\rightarrow$ bấm **Execute**.
   - *Chỉ vào màn hình:* *"Hệ thống phản hồi HTTP `200 OK`: `Kích hoạt xác thực 2 bước (TOTP 2FA) thành công.`. Cờ `is_totp_enabled` trong CSDL được bật sang 1."*

3. **Thách thức đăng nhập bắt buộc có OTP:**
   - Mở lại mục `POST /auth/login`, nhập `username: "admin"`, `password: "admin123"`, để trống trường `otp` $\rightarrow$ bấm **Execute**.
   - *Chỉ vào màn hình:* *"Ngay lập tức, hệ thống từ chối đăng nhập với HTTP `401 Unauthorized` vì tài khoản đã bật bảo vệ 2FA nhưng không có mã OTP."*
   - Lấy mã OTP mới và điền vào ô `"otp": "..."` $\rightarrow$ bấm **Execute**.
   - *Chỉ vào màn hình:* *"Khi có đủ cả 2 yếu tố (mật khẩu tĩnh + mã OTP thời gian thực), hệ thống mới cấp phát access token JWT thành công."*

4. **Tắt 2FA để trả về trạng thái ban đầu (`POST /auth/totp/disable`):**
   - Mở mục `POST /auth/totp/disable` $\rightarrow$ nhập `{"password": "admin123"}` $\rightarrow$ bấm **Execute** $\rightarrow$ HTTP `200 OK` đã tắt 2FA an toàn.

#### 4.2. Demo Khóa tài khoản chống Brute-Force (Account Lockout):
1. **Thao tác cố tình nhập sai mật khẩu 5 lần:**
   - Mở lại mục `POST /auth/login`.
   - Điền: `username: "viewer"`, `password: "saimatkhaur"`.
   - Bấm **Execute** lần lượt:
     - *Lần 1, 2, 3, 4:* Hệ thống trả về `401 Unauthorized` kèm thông báo `Tên đăng nhập hoặc mật khẩu không chính xác.`
     - *Lần 5:* Hệ thống kích hoạt cơ chế khóa và trả về mã lỗi đặc thù:
       ```json
       HTTP 423 Locked
       {
         "detail": "Tài khoản đã bị tạm khóa do nhập sai quá 5 lần liên tiếp. Vui lòng thử lại sau 15 phút."
       }
       ```
2. **Kiểm tra cơ chế phòng thủ DoS CPU:**
   - Thử gõ lại đúng mật khẩu `viewer123` và bấm **Execute**:
   - *Chỉ vào màn hình:* *"Dù người dùng lúc này có gõ đúng mật khẩu thật, hệ thống vẫn kiên quyết từ chối với HTTP `423 Locked`. Đồng thời, hệ thống tự động bỏ qua thuật toán băm Bcrypt tốn CPU khi tài khoản đang bị khóa, triệt tiêu nguy cơ tấn công từ chối dịch vụ CPU Exhaustion."*

---

### BƯỚC 5: KIỂM TOÁN BẤT BIẾN & XÁC THỰC CHUỖI BĂM SHA-256 (2 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Theo chuẩn bảo mật AAA, mọi thao tác của người dùng từ đăng nhập thất bại, tài khoản bị khóa, lệnh bị cấm đến lệnh thành công đều phải được kiểm toán. Đồ án xây dựng cơ chế Cryptographic Hash Chain kết hợp SQLite Trigger cấm sửa xóa, đảm bảo tính toàn vẹn bất biến của nhật ký."*

- **Thao tác tay trên màn hình:**
  1. Đảm bảo Swagger UI đang Authorize bằng tài khoản `admin`.
  2. Mở mục **Audit Logs**, click `GET /audit/logs` $\rightarrow$ bấm **Try it out** $\rightarrow$ bấm **Execute**.
  3. *Chỉ vào màn hình giải thích:*
     - *"Đây là nhật ký kiểm toán. Thầy Cô có thể thấy rõ các bản ghi mà em vừa thao tác: sự kiện `LOGIN_FAIL`, `ACCOUNT_LOCKED` của user viewer, sự kiện `DENIED` khi viewer cố chạy lệnh cấu hình, và sự kiện `ALLOWED` của admin."*
     - *"Mỗi dòng đều chứa trường `prev_hash` và `record_hash` được tính toán bằng hàm băm mật mã SHA-256, liên kết chặt chẽ bản ghi hiện tại với bản ghi trước đó như một cuốn sổ cái blockchain."*
  4. Mở mục `POST /audit/verify` $\rightarrow$ bấm **Try it out** $\rightarrow$ bấm **Execute**.
  5. *Chỉ vào màn hình:* *"Hệ thống duyệt toàn bộ chuỗi băm và phản hồi `is_valid: true` kèm thông báo: `Chuỗi băm nhật ký kiểm toán hoàn toàn nguyên vẹn và hợp lệ.`. Nếu bất kỳ ai can thiệp trực tiếp vào file CSDL SQLite để sửa đổi hay xóa dấu vết, hàm xác thực này sẽ lập tức báo `is_valid: false` và chỉ ra chính xác dòng bị giả mạo."*

---

### BƯỚC 6: CHẠY KIỂM THỬ TỰ ĐỘNG CHỐT BẢO VỆ (1 Phút)

- **Lời thoại nói với Hội đồng:**
  > *"Để chứng minh toàn bộ các tiêu chí kỹ thuật đều vận hành tự động và ổn định, em xin phép chạy kịch bản kiểm thử tích hợp tự động hóa qua PowerShell."*

- **Thao tác tay trên màn hình:**
  1. Chuyển sang cửa sổ PowerShell đã mở sẵn.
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

### BƯỚC 7: LỜI KẾT & KÍNH MỜI HỘI ĐỒNG ĐẶT CÂU HỎI

- **Lời kết tự tin:**
  > *"Kính thưa Quý Thầy Cô trong Hội đồng, phần trình diễn vừa rồi đã chứng minh hệ thống hoàn thành 100% các mục tiêu đồ án đề ra từ kiến trúc mạng cô lập, phân quyền JEA 2 lớp, chống Command Injection, kiểm toán chuỗi băm bất biến và các tính năng gia cố bảo mật nâng cao TOTP 2FA, Account Lockout.*  
  > *Em xin trân trọng cảm ơn Thầy Cô đã chú ý lắng nghe và em rất mong nhận được những câu hỏi, góp ý từ Hội đồng để hoàn thiện đồ án tốt hơn nữa. Em xin cảm ơn!"*

