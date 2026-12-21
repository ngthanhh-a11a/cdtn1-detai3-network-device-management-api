# AGENT_BRIEF.md — Hồ Sơ Kỹ Thuật Toàn Diện Dự Án (Nguồn Chuẩn Duy Nhất Cho AI)

> **Mục đích:** File này là bản tổng hợp kỹ thuật đầy đủ, đã đối chiếu trực tiếp với mã nguồn thực tế, dùng cho AI (hoặc người viết) để:
> 1. Viết **báo cáo chuyên đề tốt nghiệp hoàn chỉnh, chính xác, chuyên nghiệp** mà không bịa đặt hoặc copy nhầm thông tin cũ.
> 2. Hiểu ngay toàn bộ kiến trúc, API, CSDL, bảo mật, triển khai, kiểm thử và **các việc còn bỏ dở / lỗi / rủi ro** cần xử lý.
>
> **Cập nhật lần cuối:** 2026-12-21 (đối chiếu tại commit `00b5509` + 3 file untracked trong `docs/`).  
> **Ngôn ngữ giao tiếp/báo cáo:** Tiếng Việt. Tên biến, file, endpoint giữ nguyên tiếng Anh.  
> **Nguyên tắc trung thực khi viết báo cáo:** Tuyệt đối chỉ mô tả đúng hành vi mã nguồn thực tế, ghi rõ đây là **môi trường mô phỏng Fake IOS**, và phân biệt rạch ròi giữa phần **đã kiểm chứng**, phần **đã viết mã nhưng chưa lưu bằng chứng chạy**, và phần **chưa làm**.

---

## 1. Tổng Quan Đề Tài & Bối Cảnh Học Phần

- **Học phần:** Chuyên đề tốt nghiệp KT CNTT 1 — Khoa CNTT, Đại học Nguyễn Tất Thành.
- **Tên đề tài (Đề tài 3):** API quản trị thiết bị mạng an toàn: xác thực, phân quyền theo vai trò (JEA) và kiểm toán hoạt động.
- **Thời lượng học phần:** 7 tuần (nhóm đăng ký 5 sinh viên; Git log thực tế hiện ghi nhận 1 tài khoản thực hiện — xem Mục 10).
- **Mục tiêu cốt lõi:** Thay thế truy cập SSH thủ công bằng REST API Gateway tập trung theo mô hình **AAA** (Authentication, Authorization, Accounting), nguyên lý đặc quyền tối thiểu **Just Enough Administration (JEA)** và gia cố bảo mật (**Security Hardening**).
- **Yêu cầu gốc:**
  - *Bắt buộc:* FastAPI + JWT + 3 vai trò (`Viewer`, `Operator`, `Admin`); ánh xạ Privilege Level Cisco IOS (`1`, `5`, `15`); Netmiko SSHv2 + whitelist 3–5 lệnh chống Command Injection; Accounting append-only + API tra cứu log; Docker + biến môi trường/Secret.
  - *Nâng cao (phải làm cả 2 cho nhóm 5 người):*
    - **A:** Xác thực hai yếu tố **TOTP/2FA (RFC 6238)**.
    - **B:** **Rate limiting** và tự **khóa IP/tài khoản** khi đăng nhập sai liên tiếp.
  - *Yêu cầu chung bổ sung:* Docker Compose, Kubernetes, kiểm thử tự động, quét bảo mật image/mã nguồn (`bandit`, `pip-audit`, `Trivy`), phân tích bảo mật & so sánh giải pháp, cấu trúc `/docs /src /deploy /configs /scripts`.
- **Thang điểm (10.0):**
  - Tiến độ, đề cương, demo giữa kỳ: `1.0`
  - Phân tích yêu cầu, thiết kế kiến trúc: `1.5`
  - Triển khai và kiểm thử (mạng, API, container): `3.5`
  - Phân tích bảo mật, đánh giá, so sánh giải pháp: `2.0`
  - Báo cáo và trình bày: `1.5`
  - Liêm chính học thuật + đóng góp cá nhân (Git log): `0.5`

---

## 2. Trạng Thái Hoàn Thành Theo Từng Giai Đoạn (Phase 0–9)

| Phase | Nội dung | Trạng thái | Ghi chú thực tế |
|---|---|:---:|---|
| Phase 0 | Môi trường phát triển | **Hoàn thành** | Có Python 3.12.4 (`.venv`), Docker CLI, `kubectl.exe`. Chưa cài `bandit`, `pip-audit`, `trivy`, `kind`, `minikube`. |
| Phase 1 | Khung repo & Fake IOS SSH | **Hoàn thành** | Có `src/fake_ios/server.py`, `scripts/netmiko_smoke.py`, GitHub remote `origin/main`. |
| Phase 2 | API lõi (JWT, RBAC, Whitelist, Netmiko) | **Hoàn thành** | Đã triển khai đủ endpoint, Việt hóa thông báo (`b788d31`), `pytest` xanh. |
| Phase 3 | Accounting Append-Only + SHA-256 Chain | **Hoàn thành** | SQLite WAL, 2 trigger cấm UPDATE/DELETE, chuỗi băm SHA-256, `/audit/logs`, `/audit/verify`, `verify_chain.py`. |
| Phase 4 | Docker Compose & Gói demo giữa kỳ | **Xong mã, thiếu video** | Có `docker-compose.yml`, 2 Dockerfile non-root, `scripts/demo.ps1`, slide & kịch bản demo. Chưa có video/ảnh chụp dự phòng trong repo. |
| Phase 5 | Hoàn thiện Fake IOS đa thiết bị (R1, R2, R3) | **Xong một phần** | Có 3 container R1/R2/R3 cô lập, tự kiểm tra priv 1/5/15. **Thiếu:** `configs/R1-running-config.txt`, `docs/simulation-notes.md`, dữ liệu riêng cho từng router, test tự động đa thiết bị R2/R3, ảnh chụp Wireshark/tshark. |
| Phase 6 | Nâng cao A (TOTP 2FA) + B (Rate Limit & Lockout) | **Hoàn thành** | Đã code & pass `pytest` (`T11`, `T12`). Chưa lưu bằng chứng thử bằng app Authenticator điện thoại. |
| Phase 7 | Kubernetes (`deploy/k8s/`) | **Xong mã, chưa lưu bằng chứng** | Có đủ 8 manifest (`00`–`07`), `deploy-k8s.ps1`, `demo-k8s.ps1`, `phase7-kubernetes.md`. Chưa có log/ảnh chụp chạy thật trên cluster; `demo-k8s.ps1` bị dính bug reset DB qua `docker compose` ở T12. |
| Phase 8 | Quét bảo mật & Báo cáo kỹ thuật hoàn chỉnh | **Chưa làm** | Chưa cài/chạy `bandit`, `pip-audit`, `Trivy`; chưa có file báo cáo kỹ thuật đầy đủ theo chương mục. |
| Phase 9 | Chốt repo, kiểm tra liêm chính & Thuyết trình | **Chưa hoàn tất** | Còn 3 file untracked trong `docs/`, Git log chỉ có 1 tài khoản, nhiều sai lệch giữa các file tài liệu và code thực tế. |

---

## 3. Cấu Trúc Thư Mục & Kiểm Kê Toàn Bộ File Thực Tế

```text
cdtn1/
├─ .dockerignore                 # Đã loại trừ .git, .venv, *.db, docs, .env, *.pem, *.key, ssh_host_rsa_key*
├─ .env                          # File env local (được .gitignore bỏ qua, chứa 23 biến)
├─ .gitignore                    # Bỏ qua .env, *.key, ssh_host_rsa_key*, *.db, .venv, .pytest_cache
├─ audit.db                      # File SQLite local ở gốc (được .gitignore bỏ qua)
├─ docker-compose.yml            # Stack 4 container: api, r1, r2, r3 trên mạng 172.20.0.0/24
├─ pytest.ini                    # Cấu hình filterwarnings (đã bỏ option pytest-asyncio thừa)
├─ README.md                     # Tài liệu tổng quan (đã đồng bộ với code 2026-12-21)
├─ requirements.txt              # 13 dependencies Python thực dùng (đã dọn gói thừa, thêm python-dotenv)
├─ configs/
│  └─ .env.example               # Mẫu biến môi trường (36 dòng; thiếu R1-running-config.txt)
├─ deploy/
│  ├─ Dockerfile.api             # python:3.12-slim, curl, non-root UID 10001, healthcheck /health
│  ├─ Dockerfile.fake_ios        # python:3.12-slim, paramiko+cryptography, non-root UID 10002
│  └─ k8s/
│     ├─ 00-namespace.yaml       # Namespace netsec
│     ├─ 01-secret.yaml          # Opaque Secret (plaintext stringData — ĐÃ COMMIT!)
│     ├─ 02-configmap.yaml       # ConfigMap netsec-config
│     ├─ 03-pvc.yaml             # PVC sqlite-pvc 1Gi ReadWriteOnce
│     ├─ 04-routers.yaml         # 3 Deployment + 3 ClusterIP Service (router-r1/r2/r3:22)
│     ├─ 05-api.yaml             # Deployment netsec-api (replicas:1, Recreate, initContainer seed)
│     ├─ 06-networkpolicy.yaml   # Zero-trust Ingress TCP 22 tới tier=router chỉ từ app=netsec-api
│     ├─ 07-service.yaml         # NodePort 30080 -> 8000
│     └─ deploy-k8s.ps1          # Tự build image, load vào Kind (nếu có), apply 00-07, wait Ready
├─ docs/
│  ├─ AGENT_BRIEF.md             # File này (nguồn sự thật duy nhất cho AI)
│  ├─ phase6-security-hardening.md   # Đặc tả Phase 6 (đã đồng bộ với code)
│  ├─ phase7-kubernetes.md       # Đặc tả Phase 7 (đã đồng bộ với code)
│  ├─ slides-thuyet-trinh.md     # Outline 8 slide + bảng kịch bản demo 15 phút (đã đồng bộ)
│  ├─ kich-ban-demo-thao-tac-tay.md  # Kịch bản thao tác tay 2 tab Swagger UI + PowerShell (đã đồng bộ)
│  ├─ ke-hoach-phan-cong-5-thanh-vien.md  # [UNTRACKED] Phân vai 5 TV (đã đồng bộ thông số kỹ thuật)
│  ├─ mo-hinh-trien-khai-hoat-dong.md     # [UNTRACKED] Mô hình triển khai Mermaid (đã đồng bộ)
│  └─ mo-hinh-trien-khai.drawio           # [UNTRACKED] Sơ đồ draw.io (đã đồng bộ)
├─ scripts/
│  ├─ demo.ps1                   # Script kiểm thử tự động T1-T12 (14 checks, hỗ trợ -Mode docker/k8s/auto/none, reset cả RAM & DB)
│  ├─ demo-k8s.ps1               # Dò NodePort 30080 / port 8000 rồi gọi demo.ps1 -Mode k8s
│  ├─ netmiko_smoke.py           # Test Netmiko trực tiếp vào 127.0.0.1:2222 cho 3 tài khoản
│  ├─ seed_users.py              # Seed/upsert viewer, operator, admin (bcrypt) vào SQLite
│  └─ verify_chain.py            # CLI kiểm tra chuỗi băm SHA-256 của audit_log
└─ src/
   ├─ __init__.py
   ├─ api/
   │  ├─ __init__.py
   │  ├─ main.py                 # 474 dòng: FastAPI app, middleware, 10 endpoints, lifespan
   │  ├─ config.py               # 112 dòng: Pydantic Settings & validate secret production
   │  ├─ database.py             # 96 dòng: SQLite WAL, schema users/audit_log, 2 triggers
   │  ├─ models.py               # 84 dòng: 13 Pydantic schemas request/response
   │  ├─ auth.py                 # 239 dòng: bcrypt, JWT HS256, lockout, TOTP 2FA
   │  ├─ rbac.py                 # 48 dòng: Role enum, whitelist 5 lệnh, ROLE_COMMAND_MATRIX
   │  ├─ whitelist.py            # 60 dòng: FORBIDDEN_CHARS, exact match, canonical constant
   │  ├─ device.py               # 94 dòng: ánh xạ role->credential, Netmiko SSH execution
   │  ├─ audit.py                # 175 dòng: SHA-256 hash chain, thread lock, verify
   │  └─ rate_limiter.py         # 87 dòng: Sliding-window rate limit + IP lockout in-memory
   ├─ fake_ios/
   │  ├─ __init__.py
   │  ├─ server.py               # 322 dòng: Paramiko SSH server mô phỏng Cisco IOSv
   │  └─ ssh_host_rsa_key        # Private RSA host key local (.gitignore bỏ qua, .dockerignore KHÔNG bỏ qua!)
   └─ tests/
      ├─ __init__.py
      ├─ conftest.py             # 118 dòng: DB tạm cô lập, reset limiter, Fake IOS thread :2222
      ├─ test_api_core.py        # 235 dòng: 22 tests (T1-T7, T10, 404, 502/504)
      ├─ test_audit.py           # 126 dòng: 4 tests (T8, T9, hash chain verify & tamper)
      ├─ test_advanced_security.py  # 197 dòng: 4 tests (T11, T12 lockout & rate limit)
      └─ test_fake_ios.py        # 94 dòng: 3 tests (direct Netmiko viewer/operator/admin)
```

---

## 4. Kiến Trúc Tổng Thể & Hạ Tầng Triển Khai

### 4.1. Pipeline phòng thủ chiều sâu 6 lớp (Defense-in-Depth)

```mermaid
flowchart TD
    Client["Client (Swagger UI / PowerShell / CLI)"] --> L1["Lớp 1: Rate Limiter & IP Lockout (in-memory)<br/>Global: 120 req/60s | Login: 15 req/60s | IP lockout: 5 fails/15m"]
    L1 --> L2["Lớp 2: Xác thực danh tính & Account Lockout<br/>JWT HS256 (30m) + bcrypt + TOTP 2FA (RFC 6238) + DB Lockout 5 fails/15m"]
    L2 --> L3["Lớp 3: Phân quyền API (RBAC / JEA)<br/>Viewer / Operator / Admin"]
    L3 --> L4["Lớp 4: Whitelist & Anti-Injection<br/>FORBIDDEN_CHARS, len<=64, exact match -> hằng số chuẩn"]
    L4 --> L5["Lớp 5: Netmiko SSHv2 & Privilege Level trên Router<br/>viewer (Priv 1) | operator (Priv 5) | admin (Priv 15)"]
    L5 --> L6["Lớp 6: Append-Only Accounting<br/>SQLite WAL + 2 triggers + SHA-256 hash chain"]
    L6 --> Router["Thiết bị Cisco giả lập R1 / R2 / R3 (SSH nội bộ TCP 22)"]
```

### 4.2. Hạ tầng Docker Compose (`docker-compose.yml`)
- Mạng bridge nội bộ cô lập: `net_management` (`172.20.0.0/24`).
- Volume bền vững: `sqlite_data` (tên Docker: `net_mgmt_sqlite_data`) mount vào `/app/data` chứa `audit.db`.
- 4 container (`restart: unless-stopped`):
  - `net_mgmt_api` (`api`, `172.20.0.10`): chạy user `appuser` (UID/GID `10001`), mở duy nhất cổng `8000:8000` ra host, `ENVIRONMENT=production`, đọc biến nhạy cảm từ `.env`, `depends_on: r1, r2, r3`.
  - `router_r1` (`r1`, `172.20.0.11:22`): `ROUTER_HOSTNAME=R1`, chạy user `routeruser` (UID/GID `10002`), **không mở cổng host**.
  - `router_r2` (`r2`, `172.20.0.12:22`): `ROUTER_HOSTNAME=R2`, **không mở cổng host**.
  - `router_r3` (`r3`, `172.20.0.13:22`): `ROUTER_HOSTNAME=R3`, **không mở cổng host**.
- **Lưu ý Dockerfile:**
  - `Dockerfile.api`: cài `curl` cho `HEALTHCHECK` (`http://localhost:8000/health`, interval 10s, timeout 5s, start-period 5s, retries 3). Chạy `uvicorn src.api.main:app --host 0.0.0.0 --port 8000` (1 worker).
  - `Dockerfile.fake_ios`: chỉ cài `paramiko cryptography`, không cài toàn bộ `requirements.txt`.

### 4.3. Hạ tầng Kubernetes (`deploy/k8s/`, namespace `netsec`)
- `00-namespace.yaml`: Namespace `netsec`.
- `01-secret.yaml`: `netsec-secrets` (`Opaque`) chứa `JWT_SECRET`, `SEED_*_PASSWORD`, `DEVICE_USER_*`, `DEVICE_PASS_*` *(đang để plaintext `stringData` và đã commit Git — cần cảnh báo bảo mật trong báo cáo)*.
- `02-configmap.yaml`: `netsec-config` chứa `ENVIRONMENT=production`, `DATABASE_URL=sqlite:////app/data/audit.db`, `DEVICE_R1_HOST=router-r1`, `DEVICE_R2_HOST=router-r2`, `DEVICE_R3_HOST=router-r3`, các tham số rate limit và lockout.
- `03-pvc.yaml`: `sqlite-pvc`, `1Gi`, `ReadWriteOnce`.
- `04-routers.yaml`: 3 Deployment (`fake-ios-r1`, `fake-ios-r2`, `fake-ios-r3`, `runAsNonRoot: true`, `runAsUser: 10002`, image `cdtn1-fake-ios:latest`, `imagePullPolicy: IfNotPresent`) + 3 Service `ClusterIP` (`router-r1`, `router-r2`, `router-r3`, TCP 22).
- `05-api.yaml`: Deployment `netsec-api`, **`replicas: 1`**, **`strategy: Recreate`** (bắt buộc để tránh multi-writer & lock file SQLite WAL), `runAsUser: 10001`, `fsGroup: 10001`, `initContainers: init-seed-db` chạy `python scripts/seed_users.py`, `livenessProbe` & `readinessProbe` vào `GET /health:8000`.
- `06-networkpolicy.yaml`: `isolate-routers-zero-trust` — áp dụng cho `tier: router`, chỉ cho phép Ingress TCP `22` từ pod có label `app: netsec-api`. *(Lưu ý: chỉ có hiệu lực nếu CNI cluster hỗ trợ NetworkPolicy như Calico/Cilium; Docker Desktop K8s/kindnet mặc định có thể không enforce).*
- `07-service.yaml`: `netsec-api-service`, `NodePort` `30080` → `8000`.

### 4.4. Cấu hình biến môi trường (`configs/.env.example`)
Gồm 23 biến (chỉ liệt kê tên, không chép secret):
- Ứng dụng: `ENVIRONMENT`, `API_HOST`, `API_PORT`, `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `DATABASE_URL`.
- Thiết bị: `DEVICE_TYPE`, `DEVICE_R1_HOST/PORT`, `DEVICE_R2_HOST/PORT`, `DEVICE_R3_HOST/PORT`.
- Tài khoản SSH thiết bị: `DEVICE_USER_VIEWER/OPERATOR/ADMIN`, `DEVICE_PASS_VIEWER/OPERATOR/ADMIN`.
- Mật khẩu seed tài khoản API: `SEED_VIEWER_PASSWORD`, `SEED_OPERATOR_PASSWORD`, `SEED_ADMIN_PASSWORD`.
- Ràng buộc `production`: `config.py` chặn khởi động nếu `JWT_SECRET` chứa `"default-insecure"` hoặc ngắn hơn 32 ký tự; `seed_users.py` chặn nếu thiếu `SEED_*_PASSWORD`. *(Chưa validate `DEVICE_PASS_*` trong production).*

---

## 5. Đặc Tả REST API Chính Xác Theo Mã Nguồn (`src/api/main.py`)

Title Swagger: `"Hệ Thống API Quản Trị Thiết Bị Mạng An Toàn"` · Version: `1.0.0`.

| Nhóm | Method | Path | Quyền | Request / Query | Response / Mã HTTP | Ghi chú chính xác từ code |
|---|---|---|---|---|---|---|
| General | `GET` | `/health` | Public (bỏ qua global rate limit) | — | `200`: `{"status": "ok", "version": "1.0.0"}` | **CHỈ** trả cứng `status="ok"`; **không** kiểm tra kết nối SSH tới R1/R2/R3. |
| Authentication | `POST` | `/auth/login` | Public (Login rate limit 15/60s + IP lockout) | JSON: `{username, password, otp?}` | `200`: `{access_token, token_type:"bearer"}`; `401` (sai user/pass/OTP); `423` (bị khóa TK hoặc IP); `429` (rate limit) | Khi bật 2FA mà thiếu/sai OTP, trả thông báo tiếng Việt chung `"Tên đăng nhập, mật khẩu hoặc mã xác thực không chính xác."` để **chống lộ trạng thái 2FA**. |
| Authentication | `POST` | `/auth/totp/setup` | JWT | — | `200`: `{secret, provisioning_uri, instructions}` | Sinh Base32 secret ngẫu nhiên, đặt `is_totp_enabled = 0` (chưa kích hoạt). Ghi audit `ALLOWED`. |
| Authentication | `POST` | `/auth/totp/verify` | JWT | JSON: `{code}` (đúng 6 ký tự) | `200`: `{status:"ok", detail}`; `400` (mã sai) | Xác thực `valid_window=1` (±30s). Đúng → đặt `is_totp_enabled = 1`, audit `ALLOWED`; sai → audit `DENIED`. |
| Authentication | `POST` | `/auth/totp/disable` | JWT | JSON: `{password}` | `200`: `{status:"ok", detail}`; `401` (sai mật khẩu) | Kiểm tra mật khẩu bcrypt, xóa `totp_secret = NULL`, đặt `is_totp_enabled = 0`. Ghi audit. |
| User | `GET` | `/me` | JWT | — | `200`: `{username, role}` | Lấy từ payload JWT đã đối chiếu user còn `is_active` trong SQLite. |
| Commands | `GET` | `/commands/allowed` | JWT | — | `200`: `{role, allowed_commands}` | Trả danh sách lệnh đã sort theo vai trò. |
| Device Management | `POST` | `/devices/{device_id}/commands` | JWT + RBAC + Whitelist | JSON: `{command}` (1–64 chars) | `200`: `{device_id, command, output}`; `422` (ký tự cấm/độ dài); `403` (ngoài whitelist/vượt quyền); `404` (device lạ); `502`/`504` (lỗi SSH/timeout) | Gọi Netmiko bất đồng bộ qua `asyncio.to_thread` để không block event loop. **Cả 422, 403, 404, 502/504 và 200 đều ghi `audit_log`.** |
| Audit & Accounting | `GET` | `/audit/logs` | JWT | Query: `username?`, `status?`, `start_time?`, `end_time?`, `limit` (1–500, mặc định 100), `offset` (≥0) | `200`: `{total, logs:[...]}` | Non-admin **luôn bị ép lọc `effective_username = caller_username`**. Lưu ý: `total` hiện là `len(logs)` (số dòng trả về sau limit/offset, không phải tổng toàn bảng). |
| Audit & Accounting | `POST` | `/audit/verify` | Admin only | — | `200`: `{is_valid, scanned_records, message}`; `403` (non-admin) | Quét từ `id ASC` từ `GENESIS_HASH` để phát hiện đứt gãy `prev_hash` hoặc sai lệch SHA-256. |

> Middleware `global_rate_limit_middleware` bỏ qua rate limit cho: `/health`, `/docs`, `/openapi.json`, `/redoc`.

---

## 6. Phân Quyền JEA, Whitelist & Chống Command Injection

### 6.1. Ánh xạ vai trò API ↔ Tài khoản SSH thiết bị ↔ Ma trận lệnh

| Tài khoản mặc định | Mật khẩu mẫu (dev/env) | Vai trò API | SSH User trên Router | Privilege Level | Prompt IOS | Lệnh được phép |
|---|---|---|:---:|:---:|:---:|---|
| `viewer` | `viewer123` | `Viewer` | `viewer` | Level 1 | `R1>` | `show version`, `show ip interface brief` |
| `operator` | `operator123` | `Operator` | `operator` | Level 5 | `R1#` | + `show ip route`, `show interfaces` |
| `admin` | `admin123` | `Admin` | `admin` | Level 15 | `R1#` | + `show running-config` |

- Toàn bộ 5 lệnh đều là lệnh **chỉ đọc (`show`)** — hệ thống **không có** lệnh cấu hình/thay đổi trạng thái mạng.
- `device_id` đăng ký trong `settings.registered_devices`: `r1`/`1`, `r2`/`2`, `r3`/`3` (case-insensitive, strip).

### 6.2. Cơ chế chống Command Injection (`src/api/whitelist.py`)
- **KHÔNG dùng regex**; dùng kiểm tra trực tiếp & so khớp chính xác (exact match — an toàn hơn, không ReDoS):
  1. Kiểm tra độ dài: `1 <= len(raw_command) <= 64` (vi phạm → `HTTP 422`).
  2. Kiểm tra tập ký tự cấm `FORBIDDEN_CHARS`: `"\n", "\r", "\x00", ";", "|", "&", "`", "$", ">", "<"` (có bất kỳ ký tự nào → `HTTP 422`).
  3. Chuẩn hóa: `" ".join(raw_command.strip().split()).lower()`.
  4. Kiểm tra thuộc `ALL_WHITELISTED_COMMANDS` (sai → `HTTP 403`).
  5. Kiểm tra thuộc `ROLE_COMMAND_MATRIX[role]` (sai → `HTTP 403`).
  6. Trả về **hằng số chuẩn trong `ALL_WHITELISTED_COMMANDS`**, không bao giờ truyền chuỗi thô của người dùng xuống Netmiko.

### 6.3. Kết nối Netmiko (`src/api/device.py`)
- `device_type = "cisco_ios"`, `fast_cli = False`, `conn_timeout = 5`, `auth_timeout = 5`, `read_timeout = 10`.
- Lỗi xác thực / không kết nối được → `HTTP 502 Bad Gateway`; timeout → `HTTP 504 Gateway Timeout`.
- Mở kết nối SSH mới cho từng request và đóng ngay sau khi nhận output (`conn.disconnect()`).

---

## 7. CSDL SQLite, Bảo Mật Nâng Cao & Kiểm Toán Chuỗi Băm

### 7.1. Schema SQLite (`src/api/database.py`, `PRAGMA journal_mode=WAL;`, `foreign_keys=ON;`)
- **Bảng `users`:** `id`, `username (UNIQUE)`, `password_hash`, `role`, `totp_secret`, `is_totp_enabled (DEFAULT 0)`, `failed_logins (DEFAULT 0)`, `locked_until`, `is_active (DEFAULT 1)`, `created_at`.
  - Có migration tương thích ngược tự động thêm `is_totp_enabled` nếu DB cũ chưa có.
- **Bảng `audit_log`:** `id`, `ts_utc`, `username`, `role`, `source_ip`, `device_id`, `command`, `status`, `device_output`, `prev_hash`, `hash`.
- **SQLite Triggers (tên chính xác):**
  - `trg_audit_log_no_update`: `BEFORE UPDATE ON audit_log` → `RAISE(ABORT, 'audit_log is append-only: UPDATE forbidden')`.
  - `trg_audit_log_no_delete`: `BEFORE DELETE ON audit_log` → `RAISE(ABORT, 'audit_log is append-only: DELETE forbidden')`.
- **Xử lý đường dẫn Windows:** Nếu `os.name == "nt"` và `DATABASE_URL` chứa `/app/data`, tự động fallback về `"audit.db"` cục bộ để tránh lỗi quyền `C:\app\data`.

### 7.2. Thuật toán chuỗi băm SHA-256 (`src/api/audit.py`)
- `GENESIS_HASH = "0" * 64`.
- `MAX_OUTPUT_LENGTH = 4096` (cắt output tối đa 4096 ký tự trước khi băm và lưu).
- Công thức payload chính xác:
  ```text
  f"{prev_hash}|{ts_utc}|{username}|{role}|{source_ip}|{dev}|{cmd}|{status}|{out}"
  ```
  rồi tính `hashlib.sha256(payload.encode("utf-8")).hexdigest()`.
- Đồng bộ đa luồng bằng `_audit_lock = threading.Lock()` *(chỉ bảo vệ trong phạm vi 1 process/worker)*.
- **Giá trị `status` thực tế trong `audit_log`:** `LOGIN_OK`, `LOGIN_FAIL`, `ALLOWED`, `DENIED`, `ERROR`.
- **Chuỗi `command` của các sự kiện xác thực:**
  - `POST /auth/login`
  - `POST /auth/login (ACCOUNT_LOCKED)` *(đi kèm `status = "LOGIN_FAIL"`, không phải `DENIED`)*
  - `POST /auth/login (INVALID_OTP)` *(đi kèm `status = "LOGIN_FAIL"`)*
  - `POST /auth/totp/setup`, `POST /auth/totp/verify (ENABLED)`, `POST /auth/totp/verify (INVALID_CODE)`, `POST /auth/totp/disable`, `POST /auth/totp/disable (INVALID_PASSWORD)`.

### 7.3. Cơ chế Phase 6 (`auth.py`, `rate_limiter.py`)
- **JWT:** `HS256`, mặc định hết hạn **`30` phút** (`ACCESS_TOKEN_EXPIRE_MINUTES = 30`), claim `sub`, `role`, `iat`, `exp`.
- **Bcrypt:** `bcrypt.gensalt()` + `bcrypt.hashpw()` / `bcrypt.checkpw()` trực tiếp.
- **TOTP 2FA (RFC 6238):** `pyotp.random_base32()`, `issuer_name="NetMgmtSecureAPI"`, `valid_window=1`, chu kỳ 30s, mã 6 số.
- **Khóa 2 tầng (Defense-in-Depth):**
  - *Tầng tài khoản (SQLite):* `failed_logins >= 5` (sai mật khẩu hoặc sai OTP) → khóa `15` phút (`HTTP 423`). Kiểm tra `is_account_locked()` trước `verify_password()` để tránh tốn CPU bcrypt. Hết 15 phút tự động reset khi có request kiểm tra.
  - *Tầng IP (RAM — `limiter.check_ip_lockout`):* `>= 5` lần sai trong `15` phút trên cùng IP → `HTTP 423` + header `Retry-After`.
- **Rate Limiting (RAM — Sliding Window, `threading.Lock`):**
  - `login:{client_ip}`: tối đa **15 requests / 60s** → `HTTP 429` + `Retry-After`.
  - `global:{client_ip}`: tối đa **120 requests / 60s** → `HTTP 429` + `Retry-After`.

---

## 8. Thiết Bị Giả Lập Fake Cisco IOS (`src/fake_ios/server.py`)

- Thư viện: `paramiko` (mặc định SSHv2) + `cryptography` sinh/tải RSA 2048-bit host key tại `src/fake_ios/ssh_host_rsa_key`.
- Tài khoản hardcode trong file: `viewer` (priv 1), `operator` (priv 5), `admin` (priv 15) với mật khẩu `viewer123`/`operator123`/`admin123`.
- Hỗ trợ `terminal length ...`, `terminal width ...`, `exit`, `quit`, Backspace (`\x08`/`\x7f`), Ctrl+C (`\x03`).
- Tự thực thi phân quyền độc lập lớp 2:
  - `show privilege` → tất cả (`Current privilege level is {priv}`)
  - `show version`, `show ip interface brief` → tất cả (priv ≥ 1)
  - `show ip route`, `show interfaces` → priv ≥ 5 (thấp hơn trả `% Invalid input detected at '^' marker.`)
  - `show running-config` → priv ≥ 15 (thay `hostname Router` thành `hostname {actual_hostname}`)
  - Lệnh lạ → `% Invalid input detected at '^' marker.`
- **Điểm cần nói rõ là mô phỏng trong báo cáo:**
  - Giao diện giả lập: `GigabitEthernet0/0` (`192.168.1.1/24`), `GigabitEthernet0/1` (`10.0.0.1/24`), `GigabitEthernet0/2-3` (`unassigned`, admin down). Bảng định tuyến chỉ có route `C` và `L` (**không có** OSPF/RIP/Static/Loopback0).
  - R1, R2, R3 dùng **chung** dữ liệu output (chỉ khác hostname trong `show running-config`; `show version` vẫn ghi `Router uptime`).
  - Trong `SHOW_RUNNING_CONFIG` ghi `no aaa new-model`, `no service password-encryption`, và hash mật khẩu minh họa `$1$mERr$...`.

---

## 9. Kết Quả Kiểm Thử & Tình Trạng Git Thực Tế

### 9.1. Kiểm thử tự động `pytest` (Đã chạy xác nhận ngày 2026-12-21)
- Lệnh: `.\.venv\Scripts\pytest -v src/tests/`
- Môi trường: Python `3.12.4`, pytest `9.2.0` (Windows).
- Kết quả: **`33 passed in 32.66s`** (100% pass):
  - `src/tests/test_advanced_security.py` — **4 passed** (`T11`, `T12` account lockout, `T12` login rate limit, `T12` global rate limit).
  - `src/tests/test_api_core.py` — **22 passed** (`T1`, `T2`, `/me` & `/commands/allowed`, `T3`, `T4`, `T5` với **11 payload injection parametrized** + 1 lệnh lạ `reload`, `T6`, `T7`, `T10`, unknown device `404`, device failure `502`/`504`).
  - `src/tests/test_audit.py` — **4 passed** (`T8` visibility RBAC, `T9` triggers UPDATE/DELETE, hash chain verify & RBAC, tampered hash detection).
  - `src/tests/test_fake_ios.py` — **3 passed** (kết nối Netmiko trực tiếp viewer/operator/admin).

### 9.2. Script kiểm thử tích hợp `scripts/demo.ps1` & `scripts/demo-k8s.ps1`
- `demo.ps1` có **14 kiểm tra** (`T1`, `T2.1`, `T2.2`, `T2.3`, `T3`, `T4`, `T5` [5 payloads], `T6`, `T7`, `T8`, `T9`, `T10` [chỉ sai chữ ký], `T11` [setup→verify→thiếu OTP→sai OTP→đúng OTP→disable], `T12` [khóa TK 423 + reset qua `docker compose restart api` hoặc `kubectl rollout restart deployment/netsec-api -n netsec`]).
- *Lưu ý:* Chưa chạy lại trực tiếp trên container/cluster trong phiên 2026-12-21 (cần Docker Compose/K8s đang chạy). `demo.ps1` vẫn chưa kiểm tra `HTTP 429` (rate limit) và token hết hạn (T10) như `pytest`.

### 9.3. Lịch sử Git
- **17 commits** từ `2026-11-12` đến `2026-11-18`, branch `main` đồng bộ `origin/main`.
- Tất cả 17 commits đều thuộc **1 tài khoản duy nhất:** `ngthanhh-a11a`.
- **3 file đang ở trạng thái Untracked:**
  - `docs/ke-hoach-phan-cong-5-thanh-vien.md`
  - `docs/mo-hinh-trien-khai-hoat-dong.md`
  - `docs/mo-hinh-trien-khai.drawio`

---

## 10. Đánh Giá Việc Đang Bỏ Dở, Lỗi & Rủi Ro Bảo Mật (Cần Làm / Cần Nêu Trong Báo Cáo)

### 10.1. Việc đang bỏ dở — Ưu tiên CAO (ảnh hưởng trực tiếp điểm báo cáo & bảo vệ)
1. **Chưa chạy quét bảo mật Phase 8:** `bandit`, `pip-audit`, `trivy` đều **chưa được cài** trên máy và chưa có log/báo cáo quét nào trong `docs/`.
2. **Chưa có file báo cáo kỹ thuật hoàn chỉnh** (Word/PDF/Markdown theo chương mục chuẩn: đặt vấn đề, phân tích yêu cầu, thiết kế, triển khai, thực nghiệm, phân tích bảo mật & so sánh giải pháp, kết luận).
3. **Thiếu bằng chứng thực nghiệm lưu trong `docs/`:** Chưa có ảnh chụp/log thực tế của: `docker compose ps`, Swagger UI (T1–T12), chạy `demo.ps1`, chạy `kubectl get pods,svc,pvc -n netsec` & `demo-k8s.ps1`, thử TOTP trên Google/Microsoft Authenticator, Wireshark/tshark bắt gói SSHv2 mã hóa, video demo dự phòng.
4. **Chưa chốt 3 file `docs/` untracked & mâu thuẫn phạm vi/nhân sự:**
   - `docs/ke-hoach-phan-cong-5-thanh-vien.md` ghi **"Không bao gồm Kubernetes"** và phân vai 5 người, nhưng Git log chỉ có 1 tài khoản `ngthanhh-a11a` và repo lại có đầy đủ `deploy/k8s/`. Cần quyết định thống nhất (có đưa K8s vào báo cáo hay không; ghi nhận đóng góp trung thực đúng rubric liêm chính học thuật 0.5 điểm).
5. **Thiếu tài liệu Phase 5:** Chưa có `configs/R1-running-config.txt` (cấu hình Cisco IOS thật đối chiếu) và `docs/simulation-notes.md` (giải trình chi tiết phần mô phỏng vs thật).
6. **Chưa kiểm chứng thực tế `NetworkPolicy` trên Kubernetes:** Cần xác nhận CNI đang dùng (Calico/Cilium vs kindnet/Docker Desktop) có thực sự chặn truy cập SSH trực tiếp từ pod khác vào router hay không.

### 10.2. Lỗi kỹ thuật & Vấn đề bảo mật thật phát hiện trong code/deploy
| Mức độ | Vị trí | Mô tả ngắn gọn | Trạng thái / Khuyến nghị |
|:---:|---|---|---|
| **Cao** | `deploy/k8s/01-secret.yaml` | `JWT_SECRET` và mật khẩu dạng plaintext `stringData` đã được commit lên Git. | **Còn mở.** Ghi rõ chỉ là dữ liệu lab demo; production phải dùng Sealed Secrets / External Secrets / `kubectl create secret` ngoài Git. |
| ~~Cao~~ | `.dockerignore` + `Dockerfile.fake_ios` | Private key `src/fake_ios/ssh_host_rsa_key` local bị `COPY` vào Docker image. | **Đã sửa (2026-12-21):** Đã loại trừ `.env`, `*.pem`, `*.key`, `src/fake_ios/ssh_host_rsa_key*` trong `.dockerignore`. *(Cần rebuild image `fake_ios` để áp dụng).* |
| ~~Trung bình~~ | `scripts/demo.ps1` & `demo-k8s.ps1` | T12 không reset IP lockout trong RAM và gọi cứng `docker compose exec` khi chạy cho K8s. | **Đã sửa (2026-12-21):** Thêm `-Mode auto/docker/k8s/none`, helper `Reset-ApiLockoutState` restart pod/container, thêm kiểm tra sai OTP ở T11, gỡ dead code `$pyExec`. |
| **Trung bình** | `src/fake_ios/server.py` | Mật khẩu 3 user hardcode (`viewer123`, ...), không đọc từ env `DEVICE_PASS_*` → đổi mật khẩu trong `.env`/Secret thì API mất kết nối SSH. | **Còn mở.** Đọc mật khẩu từ biến môi trường (có fallback dev) hoặc ghi chú rõ trong báo cáo. |
| **Trung bình** | `src/api/main.py` | `CORSMiddleware` bật `allow_origins=["*"]` kèm `allow_credentials=True`. | **Còn mở.** Giới hạn `allow_origins` cụ thể hoặc đặt `allow_credentials=False`. |
| **Trung bình** | `src/api/main.py` (`lifespan`) | Luôn gọi `seed_users()` với `ON CONFLICT ... DO UPDATE SET password_hash=..., failed_logins=0, locked_until=NULL` → mỗi lần restart API sẽ ghi đè mật khẩu về env và tự mở khóa tài khoản đang bị khóa; trên K8s cũng chạy thừa 1 lần sau `init-seed-db`. | **Còn mở.** Chỉ seed khi chưa tồn tại (`DO NOTHING`) hoặc tách biến cờ reset để demo. |
| **Thấp–TB** | `src/api/rate_limiter.py` | Lưu in-memory (mất state khi restart, không scale multi-replica); không dọn key IP cũ định kỳ; `get_client_ip()` chỉ đọc `request.client.host` (chưa xử lý `X-Forwarded-For` khi sau proxy/Ingress). | **Còn mở.** Ghi vào mục Hạn chế & Hướng phát triển (dùng Redis). |
| **Thấp–TB** | `src/api/database.py` & `auth.py` | `totp_secret` lưu plaintext trong SQLite; chưa có HTTPS/TLS; JWT stateless chưa có revoke/blacklist/refresh token; `record_audit` chỉ dùng `threading.Lock` (chỉ an toàn với 1 worker). | **Còn mở.** Ghi rõ trong mục Phân tích bảo mật / Hạn chế / Hướng phát triển. |
| **Thấp** | `src/api/config.py` | `validate_production_secrets()` chưa bắt buộc `DEVICE_PASS_*` khi `ENVIRONMENT=production`. `DEVICE_R1_HOST/PORT` dùng fallback `!= "127.0.0.1"` / `!= 2222` dễ gây nhầm (`test_api_core.py` dựa vào điều kiện ngầm này). | **Còn mở.** Bổ sung validate production và tách rõ fallback. |
| **Thấp** | `src/api/main.py` | `GET /health` không kiểm tra kết nối R1/R2/R3; `GET /audit/logs` trả `total=len(logs)` (số dòng của trang, không phải `COUNT(*)` toàn bảng); `GET /audit/logs` và `POST /audit/verify` không tự ghi log kiểm toán khi có người truy cập log. | **Còn mở.** Sửa hoặc mô tả đúng thực tế trong báo cáo. |
| ~~Thấp~~ | `requirements.txt` & `pytest.ini` | Thừa `slowapi`, `passlib[bcrypt]`, `python-multipart`, `pytest-asyncio`; thiếu `python-dotenv` tường minh. | **Đã sửa (2026-12-21):** Đã gỡ 4 gói thừa và option `asyncio_default_fixture_loop_scope`, bổ sung `python-dotenv>=1.0.0`. |
| **Thấp** | `src/tests/` | Chưa có test tự động kiểm chứng `r2`, `r3` tách biệt cổng/hostname (`conftest.py` trỏ R1/R2/R3 về cùng `127.0.0.1:2222`). | **Còn mở.** Bổ sung nếu muốn chứng minh đa thiết bị bằng pytest. |
| **Thấp** | `src/api/main.py` | Timing side-channel nhỏ ở `/auth/login`: user không tồn tại không chạy bcrypt so với user tồn tại có chạy bcrypt. | **Còn mở.** Ghi chú hướng cải tiến (dummy hash verify). |

---

## 11. Lịch Sử Đồng Bộ Tài Liệu (Đã Khắc Phục Ngày 2026-12-21)

Toàn bộ các điểm lệch kỹ thuật giữa mã nguồn và tài liệu cũ đã được sửa đồng bộ trong các file sau:
- `README.md`: Bỏ `deploy/docker-compose.yml`, cập nhật cây `docs/`, sửa mô tả `/health`, TOTP `401` chống lộ 2FA, `LOGIN_FAIL` / `ACCOUNT_LOCKED`, bổ sung khóa tầng IP, cập nhật T10–T12.
- `docs/phase6-security-hardening.md`: Sửa thông báo TOTP, `status: LOGIN_FAIL`, bổ sung IP lockout (`check_ip_lockout`), `valid_window=1`, `Retry-After`, exact-match whitelist, tên biến `_requests`/`_ip_failed_logins`.
- `docs/phase7-kubernetes.md`: Bổ sung cảnh báo `01-secret.yaml` plaintext, điều kiện CNI cho `NetworkPolicy`, phân giải tên ngắn CoreDNS, cơ chế `-Mode k8s` của `demo-k8s.ps1`.
- `docs/slides-thuyet-trinh.md`: Sửa tên trigger `trg_audit_log_no_update`/`trg_audit_log_no_delete`, số lượng payload T5 (`11` + `1` lệnh lạ), mô tả `/health` và TOTP `401`.
- `docs/kich-ban-demo-thao-tac-tay.md`: Sửa lời dẫn `/health`, trường JSON `hash` (thay `record_hash`), lệnh `docker compose` (v2).
- `docs/ke-hoach-phan-cong-5-thanh-vien.md`: Sửa JWT `30` phút, SSH user `viewer`/`operator`/`admin`, exact-match whitelist + `FORBIDDEN_CHARS`, tên trigger đúng, bổ sung lưu ý về `deploy/k8s/` và `git log`.
- `docs/mo-hinh-trien-khai-hoat-dong.md` & `docs/mo-hinh-trien-khai.drawio`: Sửa SSH user, exact-match whitelist, ghi audit cho cả `422`, làm rõ 5 lệnh chỉ đọc, giao diện `Gi0/0..0/3`, route `C/L`, ghi chú khác biệt cô lập Docker Compose vs Kubernetes `NetworkPolicy`.

---

## 12. Gợi Ý Dàn Ý Báo Cáo Chuyên Đề & Các Bảng So Sánh Cho AI

Khi được yêu cầu viết báo cáo đầy đủ, AI nên bám sát cấu trúc chuẩn sau:
1. **Chương 1 — Mở đầu:** Bối cảnh rủi ro SSH thủ công, lý do chọn đề tài, mục tiêu, phạm vi (ghi rõ dùng Fake IOS mô phỏng + 5 lệnh read-only), cấu trúc báo cáo.
2. **Chương 2 — Cơ sở lý thuyết & Phân tích yêu cầu:** AAA, JEA / Least Privilege, RBAC, Command Injection, JWT (HS256), bcrypt, TOTP (RFC 6238), Rate Limiting & Lockout, Hash Chain SHA-256, Docker/Kubernetes Zero-Trust; bảng yêu cầu chức năng/phi chức năng; mô hình đe dọa STRIDE.
3. **Chương 3 — Thiết kế kiến trúc hệ thống:** Sơ đồ triển khai Docker Compose (`172.20.0.0/24`) & Kubernetes (`netsec`), luồng xử lý sequence 6 bước, ma trận RBAC/JEA 2 lớp, thiết kế schema SQLite & trigger + công thức SHA-256, thiết kế API & mã phản hồi HTTP.
4. **Chương 4 — Triển khai hệ thống:** Giải thích từng module (`src/api/`, `src/fake_ios/`, `scripts/`, `deploy/`), Dockerfile non-root, Kubernetes manifest (đặc biệt giải pháp `replicas: 1` + `Recreate` + PVC `ReadWriteOnce` cho SQLite WAL, `initContainers`, `NetworkPolicy`).
5. **Chương 5 — Kiểm thử & Đánh giá thực nghiệm:** Bảng kết quả `pytest` (`33/33 passed in 32.66s`), kịch bản `demo.ps1` (14 mục T1–T12), vị trí chèn ảnh chụp/log thực tế & hướng dẫn bổ sung `bandit`/`pip-audit`/`Trivy`/Wireshark.
6. **Chương 6 — Phân tích bảo mật, So sánh giải pháp & Hạn chế:**
   - So sánh **API Gateway + Whitelist** vs **SSH trực tiếp**.
   - So sánh **JWT (stateless)** vs **Server-side Session**.
   - So sánh **TOTP (RFC 6238)** vs **RADIUS / TACACS+**.
   - So sánh **Exact-match Whitelist** vs **Regex / Blacklist**.
   - So sánh **SQLite WAL + Trigger + Hash Chain** vs **PostgreSQL / SIEM tập trung**.
   - So sánh **Docker Compose** vs **Kubernetes (k3s/kind/Docker Desktop K8s)**.
   - So sánh **Fake IOS (Paramiko)** vs **Cisco IOS thật / GNS3 / EVE-NG**.
   - Tổng hợp trung thực các lỗ hổng/hạn chế ở Mục 10.2 (rò rỉ `ssh_host_rsa_key` vào image, `01-secret.yaml`, HTTP chưa TLS, in-memory rate limit, 1-worker SQLite lock, v.v.).
7. **Chương 7 — Kết luận & Hướng phát triển:** Tóm tắt kết quả đạt được (đủ bắt buộc + 2 nâng cao + Docker + K8s manifests), hướng mở rộng (Cisco thật, HTTPS/mTLS, Redis, PostgreSQL/SIEM, TACACS+/RADIUS, Sealed Secrets, lệnh cấu hình có quy trình phê duyệt 4 mắt).
8. **Phụ lục:** Bảng biến môi trường `.env.example`, hướng dẫn chạy nhanh 5 lệnh, kịch bản demo, phân công & liêm chính học thuật (ghi trung thực dựa trên Git log).
