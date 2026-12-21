# MÔ HÌNH TRIỂN KHAI & LUỒNG HOẠT ĐỘNG HỆ THỐNG
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn
**Học phần:** Chuyên đề tốt nghiệp KT CNTT 1 · Đại học Nguyễn Tất Thành

---

## 1. MÔ HÌNH TRIỂN KHAI HẠ TẦNG (DEPLOYMENT ARCHITECTURE)

Hệ thống được thiết kế theo nguyên lý **Zero-Trust Network Isolation**:
- **Cổng duy nhất mở ra Host:** Port `8000` (Docker) hoặc NodePort `30080` (Kubernetes) của container API Gateway.
- **Cụm Router cô lập:** Các container R1, R2, R3 chỉ lắng nghe SSH (port 22) trong mạng nội bộ (`net_management` subnet `172.20.0.0/24`), hoàn toàn không expose port ra máy tính host, triệt tiêu nguy cơ truy cập SSH trái phép từ bên ngoài.

```mermaid
flowchart TD
    subgraph Host["MÁY CHỦ HOST / CLIENT WORKSTATION"]
        Browser["Trình duyệt (Swagger UI / UI)"]
        CLI["Script tự động / PowerShell (demo.ps1)"]
    end

    subgraph DockerNet["MẠNG NỘI BỘ DOCKER (net_management: 172.20.0.0/24)"]
        direction TB
        
        subgraph APIGateway["FASTAPI MANAGEMENT GATEWAY (172.20.0.10:8000)"]
            subgraph SecurityPipeline["Pipeline Bảo Mật Gateway"]
                RL["Tầng 1: Rate Limiter & IP Lockout"]
                AuthModule["Tầng 2: JWT Auth & TOTP 2FA"]
                WhitelistModule["Tầng 3: Whitelist & Anti-Injection"]
                JEAMapping["Tầng 4: Role-to-SSH Privilege Mapping"]
                NetmikoDriver["Tầng 5: Netmiko SSH Driver"]
            end
        end

        subgraph PersistentStorage["DOCKER NAMED VOLUME: net_mgmt_sqlite_data"]
            DB[(audit.db<br>- Bảng users<br>- Bảng audit_log<br>- SQLite Triggers)]
        end

        subgraph RouterCluster["CỤM THIẾT BỊ MẠNG NỘI BỘ (SSHv2 Only - Không mở cổng ra Host)"]
            R1["Router R1<br>(172.20.0.11:22)<br>Priv 1 / 5 / 15"]
            R2["Router R2<br>(172.20.0.12:22)<br>Priv 1 / 5 / 15"]
            R3["Router R3<br>(172.20.0.13:22)<br>Priv 1 / 5 / 15"]
        end
    end

    Browser -->|"HTTP REST Request :8000"| APIGateway
    CLI -->|"HTTP REST Request :8000"| APIGateway

    RL --> AuthModule --> WhitelistModule --> JEAMapping --> NetmikoDriver

    APIGateway <-->|"Read/Write WAL + SHA-256 Hash Chain"| DB

    NetmikoDriver -->|"SSHv2 (TCP 22) - viewer"| R1
    NetmikoDriver -->|"SSHv2 (TCP 22) - operator"| R2
    NetmikoDriver -->|"SSHv2 (TCP 22) - admin"| R3
```

---

## 2. LUỒNG HOẠT ĐỘNG XỬ LÝ LỆNH THIẾT BỊ (REQUEST LIFECYCLE)

Khi Client gửi yêu cầu thực thi lệnh qua `POST /devices/{device_id}/commands`, luồng xử lý diễn ra qua 6 bước nghiêm ngặt:

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client / Admin / Viewer
    participant GW as API Gateway (FastAPI)
    participant Sec as Security Engine (RBAC + Whitelist)
    participant DB as SQLite (Audit & Hash Chain)
    participant R as Cisco Router (R1/R2/R3)

    Client->>GW: POST /devices/{device_id}/commands (Bearer JWT + Command)
    
    rect rgb(240, 248, 255)
        note right of GW: Kiểm tra bảo mật tầng Gateway
        GW->>Sec: 1. Giải mã & xác thực JWT Token (sub, role)
        GW->>Sec: 2. Lọc độ dài (<=64) & FORBIDDEN_CHARS (; | & ` $ > < \n \r \x00)
        alt Vi phạm quy tắc chống injection
            Sec->>DB: Ghi Audit Log (Trạng thái: DENIED)
            Sec-->>Client: HTTP 422 Unprocessable Content (Dừng)
        end
        GW->>Sec: 3. So khớp Whitelist theo Role (JEA Lớp 1)
        alt Lệnh không thuộc Whitelist của Role
            Sec->>DB: Ghi Audit Log (Trạng thái: DENIED)
            Sec-->>Client: HTTP 403 Forbidden (Dừng)
        end
    end

    rect rgb(245, 255, 245)
        note right of GW: Kết nối & Thực thi trên thiết bị
        GW->>GW: 4. Ánh xạ SSH Credential theo Role (JEA Lớp 2)
        GW->>R: 5. Mở phiên SSHv2 (Netmiko) gửi Canonical Command
        R-->>GW: Trả về kết quả đầu ra (Command Output)
    end

    rect rgb(255, 250, 240)
        note right of GW: Kiểm toán bất biến Cryptographic Hash Chain
        GW->>DB: 6. Tính SHA-256 (prev_hash + log_data) & Ghi Audit Log (ALLOWED)
        DB-->>GW: Ghi thành công (Trigger cấm UPDATE/DELETE)
    end

    GW-->>Client: HTTP 200 OK (device_id, command, output)
```

---

## 3. MÔ HÌNH PHÂN QUYỀN JEA 2 LỚP (JUST ENOUGH ADMINISTRATION)

Mô hình phân quyền đảm bảo nguyên tắc đặc quyền tối thiểu cả trên Gateway lẫn trên Router:

```mermaid
flowchart LR
    subgraph Roles["Tài khoản & Vai trò"]
        V["Role: VIEWER"]
        O["Role: OPERATOR"]
        A["Role: ADMIN"]
    end

    subgraph Layer1["LỚP 1: API GATEWAY (Whitelist Exact Match)"]
        W_V["Whitelist Viewer:<br>- show version<br>- show ip interface brief"]
        W_O["Whitelist Operator:<br>- Các lệnh Viewer<br>- show ip route<br>- show interfaces"]
        W_A["Whitelist Admin:<br>- Toàn bộ 5 lệnh show (chỉ đọc)<br>- Gồm show running-config<br>- Quản lý TOTP / Audit"]
    end

    subgraph Layer2["LỚP 2: SSH PRIVILEGE MAPPING (Cisco IOS)"]
        SSH_V["SSH Account: viewer<br>Privilege Level: 1"]
        SSH_O["SSH Account: operator<br>Privilege Level: 5"]
        SSH_A["SSH Account: admin<br>Privilege Level: 15 (Enable)"]
    end

    V --> W_V --> SSH_V
    O --> W_O --> SSH_O
    A --> W_A --> SSH_A
```

---

## 4. CƠ CHẾ BẢO MẬT GIA CỐ PHASE 6 (DEFENSE-IN-DEPTH)

```mermaid
flowchart TD
    Req["Request gửi tới Gateway"] --> C1{"Kiểm tra Rate Limit IP<br>(120 req/m toàn API, 15 req/m login)"}
    C1 -->|"Vượt ngưỡng"| Block429["HTTP 429 Too Many Requests"]
    
    C1 -->|"Hợp lệ"| C2{"Kiểm tra IP Lockout<br>(>= 5 lần sai trong 15p)"}
    C2 -->|"IP đang bị khóa"| Block423_IP["HTTP 423 Locked (Tầng IP RAM)"]
    
    C2 -->|"IP sạch"| C3{"Endpoint yêu cầu"}
    
    C3 -->|"/auth/login"| C4{"Kiểm tra Tài khoản<br>(Bảng users - SQLite)"}
    C4 -->|"Tài khoản đang bị khóa"| Block423_User["HTTP 423 Locked (Bỏ qua băm Bcrypt)"]
    C4 -->|"Sai mật khẩu"| IncFail["Tăng failed_logins<br>(>= 5 lần -> khóa 15p)"] --> Block401["HTTP 401 Unauthorized"]
    C4 -->|"Đúng mật khẩu"| C5{"Tài khoản có bật TOTP 2FA?"}
    C5 -->|"Chưa bật"| IssueJWT["Cấp phát JWT Access Token (HS256)"]
    C5 -->|"Đã bật"| C6{"Kiểm tra mã OTP 6 số"}
    C6 -->|"Thiếu hoặc sai OTP"| Block401_OTP["HTTP 401 Unauthorized (Thông báo chung chống lộ 2FA)"]
    C6 -->|"Đúng OTP"| IssueJWT

    C3 -->|"/devices/... /audit/..."| VerifyJWT{"Xác thực JWT Token"}
    VerifyJWT -->|"Không hợp lệ/Hết hạn"| Block401_JWT["HTTP 401 Unauthorized"]
    VerifyJWT -->|"Hợp lệ"| ExecuteFlow["Thực thi qua Whitelist & Netmiko SSH"]
```

