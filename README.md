# Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn

Hệ thống REST API quản trị thiết bị mạng Cisco theo mô hình **AAA** (Authentication, Authorization, Accounting) và **Just Enough Administration (JEA)**. Tích hợp xác thực JWT, phân quyền 3 vai trò, whitelist chống Command Injection triệt để, và cơ chế kiểm toán bất biến (Append-Only Audit Log) được bảo vệ bằng SQLite Triggers và chuỗi băm mật mã SHA-256.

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

# 4. Chạy kịch bản kiểm thử và demo tự động toàn diện (T1 - T10)
powershell -File scripts/demo.ps1

# 5. Mở giao diện Swagger UI để tương tác trực tiếp
Start-Process "http://localhost:8000/docs"
```

---

## Cấu trúc thư mục dự án

```
chuyende3/
├─ docs/            # Đề cương, thiết kế, outline slide và kịch bản demo 10 phút
├─ src/
│  ├─ api/          # FastAPI app (main.py, auth.py, rbac.py, whitelist.py, device.py, audit.py, database.py)
│  ├─ fake_ios/     # SSH Server giả lập Cisco IOS đa thiết bị (Paramiko)
│  └─ tests/        # Bộ kiểm thử tự động toàn diện (pytest)
├─ deploy/          # Dockerfile.api, Dockerfile.fake_ios, docker-compose.yml, K8s manifests
├─ configs/         # File cấu hình mẫu an toàn .env.example
├─ scripts/         # Script seed_users.py, verify_chain.py, demo.ps1, netmiko_smoke.py
├─ docker-compose.yml
├─ requirements.txt
└─ README.md
```

---

## Thông tin tài khoản mặc định

| Người dùng API | Mật khẩu mẫu | Vai trò API | Privilege Cisco tương ứng | Lệnh được phép |
|---|---|---|:---:|---|
| `viewer_user` | `viewer123` | **Viewer** | Level 1 | `show version`, `show ip interface brief` |
| `operator_user` | `operator123` | **Operator** | Level 5 | + `show ip route`, `show interfaces` |
| `admin_user` | `admin123` | **Admin** | Level 15 | + `show running-config` (Toàn quyền) |
