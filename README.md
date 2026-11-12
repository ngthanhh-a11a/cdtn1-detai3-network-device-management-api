# Đề tài 3: API quản trị thiết bị mạng an toàn

REST API quản trị thiết bị mạng Cisco (AAA + Just Enough Administration) với xác thực JWT/TOTP, phân quyền 3 vai trò, whitelist kiểm soát lệnh, ghi audit log append-only với chuỗi băm SHA-256.

## Cấu trúc thư mục

```
chuyende3/
├─ docs/            # Đề cương, thiết kế, báo cáo kỹ thuật
├─ src/
│  ├─ api/          # FastAPI REST API
│  ├─ fake_ios/     # SSH Server giả lập Cisco IOS (Paramiko)
│  └─ tests/        # Kiểm thử tự động (pytest)
├─ deploy/          # Dockerfile, docker-compose.yml, K8s manifests
├─ configs/         # Cấu hình mẫu, .env.example
├─ scripts/         # Script kiểm thử khói, script chạy demo
├─ requirements.txt
└─ README.md
```

## Chạy nhanh trong 5 bước

1. Tạo môi trường ảo: `python -m venv .venv`
2. Kích hoạt môi trường: `.venv\Scripts\Activate.ps1`
3. Cài đặt thư viện: `pip install -r requirements.txt`
4. Khởi chạy Fake IOS: `python src/fake_ios/server.py`
5. Chạy smoke test: `python scripts/netmiko_smoke.py`

