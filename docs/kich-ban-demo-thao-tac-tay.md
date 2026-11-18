# KỊCH BẢN DEMO THAO TÁC TAY
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn
**Thời lượng:** 10 – 12 phút | **Giao diện:** Swagger UI `http://localhost:8000/docs` & PowerShell

---

## 0. CHUẨN BỊ (Làm trước khi lên bàn thuyết trình)

```powershell
docker compose up -d
docker compose ps   # Xác nhận 4 container đều "Up (healthy)"
```

Mở sẵn: **Tab Chrome** `http://localhost:8000/docs` · **Cửa sổ PowerShell** tại thư mục dự án · **VS Code** trỏ vào `deploy/k8s/`

Khi cắm máy chiếu: `Windows + P` → **Duplicate**

### Tài khoản demo:
| Tài khoản | Mật khẩu | Quyền |
|---|---|---|
| `viewer` | `viewer123` | Chỉ xem: `show version`, `show ip interface brief` |
| `operator` | `operator123` | Vận hành: `show ip route` |
| `admin` | `admin123` | Toàn quyền: `show running-config`, Audit, TOTP |

---

## BƯỚC 1: HEALTH CHECK (1 phút)

> *"Em bắt đầu bằng kiểm tra trạng thái hệ thống qua endpoint `/health`."*

**Thao tác:** `GET /health` → **Try it out** → **Execute**

> *"HTTP 200 OK — `status: ok`. API Gateway và 3 router ảo R1, R2, R3 đã sẵn sàng."*

---

## BƯỚC 2: PHÂN QUYỀN JEA — VIEWER vs ADMIN (3 phút)

> *"Em sẽ chứng minh mô hình Just Enough Administration: mỗi vai trò chỉ được làm đúng việc của mình."*

### 2.1. Tài khoản `viewer`

**Đăng nhập:**
- `POST /auth/login` → **Try it out** → điền body → **Execute**
```json
{ "username": "viewer", "password": "viewer123" }
```
- Copy `access_token` → bấm **Authorize** → dán vào → **Authorize** → **Close**

**Xem lệnh được phép:**
- `GET /commands/allowed` → **Execute**

> *"Viewer chỉ được phép 2 lệnh: `show version` và `show ip interface brief`."*

**Chạy lệnh hợp lệ:**
- `POST /devices/{device_id}/commands` — `device_id: r1` — body: `{ "command": "show version" }` → **Execute**

> *"HTTP 200 — Router R1 trả về banner Cisco IOS qua SSH nội bộ."*

**Cố chạy lệnh vượt quyền:**
- Đổi command thành `show running-config` → **Execute**

> *"HTTP 403 Forbidden — Hệ thống chặn ngay tại Gateway, lệnh không hề chạm tới router."*

---

### 2.2. Tài khoản `admin`

> *"Giờ em đăng nhập admin để thực hiện lại đúng lệnh đó."*

**Thao tác:**
1. `POST /auth/login` → `{ "username": "admin", "password": "admin123" }` → **Execute** → copy token
2. **Authorize** → **Logout** → dán token admin → **Authorize** → **Close**
3. `POST /devices/r1/commands` — `show running-config` → **Execute**

> *"HTTP 200 — Toàn bộ cấu hình router được trích xuất. Cùng một lệnh, kết quả hoàn toàn khác nhau vì đúng vai trò."*

---

## BƯỚC 3: CHỐNG COMMAND INJECTION (2 phút)

> *"Lỗ hổng nguy hiểm nhất khi quản trị mạng tự động là Command Injection. Hệ thống dùng Whitelist hằng số để chặn hoàn toàn."*

**Thao tác:** `POST /devices/r1/commands`

Payload 1:
```json
{ "command": "show version; reload" }
```
> *"HTTP 422 — Phát hiện ký tự `;` nguy hiểm, chặn trước khi vào Netmiko."*

Payload 2:
```json
{ "command": "show version | include Cisco" }
```
> *"HTTP 422 — Toán tử pipe `|` cũng bị chặn. Hệ thống chỉ chấp nhận đúng các hằng số được duyệt sẵn."*

---

## BƯỚC 4: BẢO MẬT NÂNG CAO — TOTP 2FA & ACCOUNT LOCKOUT (3 phút)

> *"Phase 6 bổ sung 2 lớp bảo vệ: xác thực 2 yếu tố TOTP và khóa tài khoản chống dò mật khẩu."*

### 4.1. TOTP 2FA (RFC 6238)

> *"Token admin đang dùng. Em bật 2FA lên để demo."*

1. `POST /auth/totp/setup` → **Execute** → copy `secret`
2. Lấy mã OTP *(chọn 1 cách)*:
   - **Điện thoại:** Google Authenticator → `+` → Nhập khóa → dán secret → lấy mã 6 số
   - **PowerShell nhanh:**
     ```powershell
     .\.venv\Scripts\python -c "import pyotp; print(pyotp.TOTP('DÁN_SECRET').now())"
     ```
3. `POST /auth/totp/verify` → `{ "code": "123456" }` → **Execute**

> *"Kích hoạt 2FA thành công. Giờ thử đăng nhập thiếu OTP."*

4. `POST /auth/login` → `{ "username": "admin", "password": "admin123" }` *(bỏ trống otp)* → **Execute**

> *"HTTP 401 — Hệ thống yêu cầu mã OTP. Mật khẩu đúng nhưng vẫn chưa đủ."*

5. Thêm mã OTP vào body → **Execute**

> *"HTTP 200 — Chỉ khi có đủ 2 yếu tố mới được cấp JWT token."*

6. `POST /auth/totp/disable` → `{ "password": "admin123" }` → **Execute** *(tắt 2FA, trả về trạng thái ban đầu)*

---

### 4.2. Account Lockout — Chống Brute-Force

> *"Tiếp theo em demo cơ chế khóa tài khoản sau 5 lần sai liên tiếp."*

`POST /auth/login` → `{ "username": "viewer", "password": "saimatkhaur" }` → bấm **Execute 5 lần**:
- Lần 1→4: HTTP `401` — sai mật khẩu
- Lần 5: HTTP `423 Locked` — tài khoản bị khóa 15 phút

Thử lại đúng mật khẩu `viewer123` → **Execute**:

> *"Dù gõ đúng mật khẩu, hệ thống vẫn từ chối 423. Ngoài ra hệ thống bỏ qua bước băm Bcrypt để tránh tấn công CPU Exhaustion."*

> *(Nếu Hội đồng hỏi):* *"Hệ thống khóa 2 tầng: cấp tài khoản trong SQLite và cấp địa chỉ IP trong RAM — đây là Defense-in-Depth. Trước khi chạy kiểm thử tự động, em reset về trạng thái sạch như quy trình kiểm thử chuẩn."*

**Reset trạng thái trước Bước 7** *(PowerShell)*:
```powershell
docker-compose restart api
docker-compose exec -T api python scripts/seed_users.py
```

---

## BƯỚC 5: KIỂM TOÁN & XÁC THỰC CHUỖI BĂM SHA-256 (2 phút)

> *"Mọi thao tác đều được ghi nhật ký bất biến theo chuẩn AAA, kết hợp SHA-256 Hash Chain và SQLite Trigger cấm sửa xóa."*

**Đảm bảo đang Authorize bằng token `admin`.**

1. `GET /audit/logs` → **Execute**

> *"Thấy rõ toàn bộ dấu vết: LOGIN_FAIL, ACCOUNT_LOCKED của viewer, DENIED khi vượt quyền, ALLOWED khi admin thực thi. Mỗi dòng có `prev_hash` và `record_hash` SHA-256 liên kết nhau như blockchain."*

2. `POST /audit/verify` → **Execute**

> *"`is_valid: true` — Chuỗi băm toàn vẹn. Nếu ai sửa thẳng vào SQLite, hàm này báo `false` và chỉ chính xác dòng bị giả mạo."*

---

## BƯỚC 6: KIẾN TRÚC KUBERNETES (1 phút)

> *"Toàn bộ hệ thống đã được đóng gói Kubernetes manifest sẵn sàng Cloud-Native."*

Mở thư mục `deploy/k8s/` trong VS Code, chỉ 3 điểm:
- **`03-pvc.yaml` + `05-api.yaml`**: SQLite WAL — `replicas: 1`, `strategy: Recreate`, PVC bền vững
- **`05-api.yaml` (InitContainer)**: Tự động init DB và seed tài khoản trước khi Pod nhận request
- **`06-networkpolicy.yaml`**: Zero-Trust — chỉ Pod API mới được SSH tới R1, R2, R3

---

## BƯỚC 7: KIỂM THỬ TỰ ĐỘNG 14/14 (1 phút)

> *"Em chạy script kiểm thử tích hợp để chốt kết quả toàn bộ 14 tiêu chí."*

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
```

Màn hình in xanh lần lượt T1 → T12:

```
==================================================================
KET QUA DEMO: 14 PASSED / 14 TOTAL
==================================================================
```

> *"14/14 — tất cả tiêu chí kỹ thuật đều vận hành chính xác và ổn định."*

---

## BƯỚC 8: LỜI KẾT

> *"Phần demo đã chứng minh hệ thống đáp ứng đầy đủ các mục tiêu: mạng cô lập Docker, phân quyền JEA, chống Command Injection, kiểm toán SHA-256 bất biến, TOTP 2FA, Account Lockout — và sẵn sàng Kubernetes. Em xin cảm ơn Thầy Cô và mong nhận được câu hỏi từ Hội đồng."*
