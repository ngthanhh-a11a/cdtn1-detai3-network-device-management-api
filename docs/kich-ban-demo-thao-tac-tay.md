# KỊCH BẢN DEMO THAO TÁC TAY
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn
**Thời lượng:** 10 – 12 phút | **Giao diện:** Swagger UI `http://localhost:8000/docs` & PowerShell

---

## 0. CHUẨN BỊ (Làm trước khi lên bàn thuyết trình)

```powershell
docker compose up -d
docker compose ps   # Xác nhận 4 container đều "Up (healthy)"
```

**Mở sẵn 2 tab trình duyệt Chrome tại cùng địa chỉ:**
- **Tab 1 — Viewer:** `http://localhost:8000/docs` → Authorize bằng `viewer / viewer123`
- **Tab 2 — Admin:** `http://localhost:8000/docs` → Authorize bằng `admin / admin123`

> Mỗi tab giữ token riêng biệt — không ảnh hưởng nhau. Chuyển tài khoản chỉ cần **Alt+Tab**.

Mở thêm: **Cửa sổ PowerShell** tại thư mục dự án · **VS Code** trỏ vào `deploy/k8s/`

Khi cắm máy chiếu: `Windows + P` → **Duplicate**

### Tài khoản demo:
| Tab | Tài khoản | Mật khẩu | Quyền |
|---|---|---|---|
| **Tab 1** | `viewer` | `viewer123` | Chỉ xem: `show version`, `show ip interface brief` |
| **Tab 2** | `admin` | `admin123` | Toàn quyền: `show running-config`, Audit, TOTP |
| *(script)* | `operator` | `operator123` | Vận hành: `show ip route` *(tự động trong demo.ps1)* |

**Cách Authorize cho mỗi tab:**
1. `POST /auth/login` → điền username/password → **Execute** → copy `access_token`
2. Bấm nút **Authorize** (hình ổ khóa) → dán token → **Authorize** → **Close**

---

## BƯỚC 1: HEALTH CHECK (1 phút)

> *"Em bắt đầu bằng kiểm tra trạng thái hệ thống qua endpoint `/health`."*

**Thao tác** *(bất kỳ tab nào)*: `GET /health` → **Try it out** → **Execute**

> *"HTTP 200 OK — `status: ok`, `version: 1.0.0`. API Gateway đã sẵn sàng (3 router ảo R1, R2, R3 được kiểm tra qua `docker compose ps`)."*

---

## BƯỚC 2: PHÂN QUYỀN JEA — VIEWER vs ADMIN (3 phút)

> *"Em sẽ chứng minh mô hình Just Enough Administration: mỗi vai trò chỉ được làm đúng việc của mình."*

### 2.1. Tài khoản `viewer` — **[Tab 1]**

**Xem lệnh được phép:**
- `GET /commands/allowed` → **Try it out** → **Execute**

> *"Viewer chỉ được phép 2 lệnh: `show version` và `show ip interface brief`."*

**Chạy lệnh hợp lệ:**
- `POST /devices/{device_id}/commands` — `device_id: r1`
```json
{ "command": "show version" }
```
→ **Execute**

> *"HTTP 200 — Router R1 trả về banner Cisco IOS qua SSH nội bộ."*

**Cố chạy lệnh vượt quyền:**
- Đổi command thành `show running-config` → **Execute**

> *"HTTP 403 Forbidden — Hệ thống chặn ngay tại Gateway, lệnh không hề chạm tới router."*

---

### 2.2. Tài khoản `admin` — **[Tab 2]** *(Alt+Tab chuyển sang)*

> *"Giờ em dùng tab admin để thực hiện lại đúng lệnh đó."*

- `POST /devices/{device_id}/commands` — `device_id: r1`
```json
{ "command": "show running-config" }
```
→ **Execute**

> *"HTTP 200 — Toàn bộ cấu hình router được trích xuất. Cùng một lệnh, kết quả khác nhau vì đúng vai trò."*

---

## BƯỚC 3: CHỐNG COMMAND INJECTION (2 phút)

**[Tab 2 — Admin]**

> *"Lỗ hổng nguy hiểm nhất khi quản trị mạng tự động là Command Injection. Hệ thống dùng Whitelist hằng số để chặn hoàn toàn."*

Payload 1 — `POST /devices/r1/commands`:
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

### 4.1. TOTP 2FA — **[Tab 2 — Admin]**

> *"Em bật 2FA cho tài khoản admin để demo."*

1. `POST /auth/totp/setup` → **Execute** → copy `secret`
   > **Nếu trả về `409`** (2FA còn bật từ lần demo trước): gọi `POST /auth/totp/disable` với `{ "password": "<mật khẩu admin>" }`, rồi gọi lại `setup`. Nếu token đã hết hạn thì đăng nhập lại (kèm `otp`) trước.
2. Lấy mã OTP *(chọn 1 cách)*:
   - **Điện thoại:** Google Authenticator → `+` → Nhập khóa → dán secret → lấy mã 6 số
   - **PowerShell:**
     ```powershell
     .\.venv\Scripts\python -c "import pyotp; print(pyotp.TOTP('DÁN_SECRET').now())"
     ```
3. `POST /auth/totp/verify` → `{ "code": "123456" }` → **Execute**

> *"Kích hoạt 2FA thành công."*

4. `POST /auth/login` → `{ "username": "admin", "password": "admin123" }` *(bỏ trống otp)* → **Execute**

> *"HTTP 401 — Mật khẩu đúng nhưng thiếu OTP, hệ thống vẫn từ chối bằng thông báo chung để không làm lộ tài khoản có bật 2FA hay không."*

5. Thêm mã OTP mới → **Execute**

> *"HTTP 200 — Chỉ khi có đủ 2 yếu tố mới được cấp JWT."*

6. `POST /auth/totp/disable` → `{ "password": "admin123" }` → **Execute**

> *"Tắt 2FA, trả về trạng thái mặc định."*

---

### 4.2. Account Lockout — **[Tab 1 — Viewer]** *(Alt+Tab chuyển sang)*

> *"Em demo cơ chế khóa tài khoản sau 5 lần sai liên tiếp."*

`POST /auth/login` → `{ "username": "viewer", "password": "saimatkhaur" }` → bấm **Execute 5 lần**:
- Lần 1→4: HTTP `401` — sai mật khẩu
- Lần 5: HTTP `423 Locked`

Thử lại đúng mật khẩu `viewer123` → **Execute**:

> *"Dù gõ đúng mật khẩu, hệ thống vẫn từ chối 423. Ngoài ra hệ thống bỏ qua bước băm Bcrypt để tránh tấn công CPU Exhaustion."*

> *(Nếu Hội đồng hỏi):* *"Hệ thống khóa 2 tầng: cấp tài khoản trong SQLite và cấp địa chỉ IP trong RAM — đây là Defense-in-Depth. Trước khi chạy kiểm thử tự động, em reset về trạng thái sạch như quy trình kiểm thử chuẩn."*

**Reset trạng thái trước Bước 7** *(PowerShell)*:
```powershell
docker compose restart api
docker compose exec -T api python scripts/seed_users.py
```
> *"Lệnh 1 restart container xóa IP lockout khỏi RAM. Lệnh 2 mở khóa tài khoản trong SQLite. Hệ thống sạch, sẵn sàng kiểm thử."*

---

## BƯỚC 5: KIỂM TOÁN & XÁC THỰC CHUỖI BĂM SHA-256 (2 phút)

**[Tab 2 — Admin]** *(Alt+Tab chuyển sang)*

> *"Mọi thao tác đều được ghi nhật ký bất biến theo chuẩn AAA, kết hợp SHA-256 Hash Chain và SQLite Trigger cấm sửa xóa."*

1. `GET /audit/logs` → **Execute**

> *"Thấy rõ toàn bộ dấu vết: LOGIN_FAIL, ACCOUNT_LOCKED của viewer, DENIED khi vượt quyền, ALLOWED khi admin thực thi. Mỗi dòng có `prev_hash` và `hash` SHA-256 liên kết nhau như blockchain."*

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

*(Chuyển sang cửa sổ PowerShell)*
```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
```

```
==================================================================
KET QUA DEMO: 14 PASSED / 14 TOTAL
==================================================================
```

> *"14/14 — tất cả tiêu chí kỹ thuật đều vận hành chính xác và ổn định."*

---

## BƯỚC 8: LỜI KẾT

> *"Phần demo đã chứng minh hệ thống đáp ứng đầy đủ các mục tiêu: mạng cô lập Docker, phân quyền JEA, chống Command Injection, kiểm toán SHA-256 bất biến, TOTP 2FA, Account Lockout — và sẵn sàng Kubernetes. Em xin cảm ơn Thầy Cô và mong nhận được câu hỏi từ Hội đồng."*
