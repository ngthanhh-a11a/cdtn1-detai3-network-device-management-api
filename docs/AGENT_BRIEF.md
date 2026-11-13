# AGENT_BRIEF.md: Đề tài 3 · API quản trị thiết bị mạng an toàn

> File này dành cho AI agent (Claude Code, Cursor, Copilot Agent...). Đọc toàn bộ trước khi làm bất cứ việc gì.
> Ngôn ngữ giao tiếp với người dùng: **tiếng Việt**. Tên biến, comment code, tên file: tiếng Anh.

---

## 0. Cách agent phải làm việc (đọc kỹ)

> **CHẾ ĐỘ THỰC HIỆN: 1 NGƯỜI.** Nhóm đăng ký 5 người nhưng chỉ **một người** (người đang trò chuyện với bạn) trực tiếp làm toàn bộ kỹ thuật. Vì vậy:
> - Mọi chỗ ghi "5 vai", "mỗi người một Phase/branch", "mời 4 thành viên" trong file này chỉ là tham khảo; **bỏ qua phần chia việc**, người dùng làm tuần tự từ Phase 0 đến Phase 9.
> - Vẫn phải đạt đủ phạm vi của nhóm 5: **toàn bộ bắt buộc + cả 2 mục nâng cao (A, B)**. Khi thiếu thời gian, ưu tiên theo thứ tự: bắt buộc (Phase 1-4) → Docker/giữa kỳ → nâng cao (Phase 6) → Kubernetes (Phase 7) → quét bảo mật/báo cáo (Phase 8). Báo cho người dùng sớm nếu thấy có nguy cơ không kịp, kèm đề xuất cắt gọn.
> - Khối lượng lớn nên agent ưu tiên **tự động hóa tối đa** (script, test, Compose, manifest) để người dùng chỉ phải làm các việc ở mục 8.
> - Các việc có thể giao lại cho thành viên khác nếu người dùng muốn (không bắt buộc): soạn slide, viết phần mô tả trong báo cáo, quay video demo, tập thuyết trình. Agent chuẩn bị sẵn nội dung để họ chỉ cần ghép/đọc lại.
> - Phần phân công trong đề cương và đóng góp của từng người phải được ghi **trung thực**, đúng với việc đã làm.
> - **QUYẾT ĐỊNH: dùng Fake IOS xuyên suốt dự án**, không phụ thuộc thiết bị Cisco thật/GNS3/EVE-NG. Đề bài cho phép "container SSH" thay thiết bị. Hệ quả: (1) Fake IOS phải mô phỏng **sát IOS thật**, kể cả việc **tự thực thi privilege level ở phía thiết bị** (xem Phase 5 mới); (2) API chỉ biết thiết bị qua host/port/credential trong env để sau này đổi sang thiết bị thật chỉ cần đổi cấu hình; (3) báo cáo phải ghi rõ đây là **mô phỏng** và phần nào được mô phỏng; (4) bỏ qua mọi việc liên quan lấy image Cisco, cài GNS3/EVE-NG.

1. **Kiểm tra trước, làm sau.** Việc đầu tiên: đọc file này, liệt kê (a) điểm chưa rõ, (b) mâu thuẫn, (c) rủi ro kỹ thuật. Hỏi người dùng tối đa 5 câu quan trọng nhất, rồi mới bắt đầu.
2. **Làm theo từng giai đoạn (Phase) ở mục 7.** Hết mỗi Phase: chạy kiểm tra "Điều kiện hoàn thành", báo cáo ngắn, **dừng và chờ người dùng xác nhận** trước khi sang Phase tiếp.
3. **Việc nào agent không làm được hoặc không được đụng** (xem mục 8: cài phần mềm lên máy, BIOS, GNS3 GUI, Wireshark GUI, tài khoản GitHub, image Cisco, quay video, thuyết trình...) thì agent **không giả vờ làm**. Thay vào đó in ra khối:

   ```
   >>> VIỆC CỦA NGƯỜI DÙNG (HUMAN TASK) <<<
   Mục tiêu: ...
   Các bước (Windows 11): 1... 2... 3...
   Kết quả đúng trông như thế nào: ...
   Dán lại cho agent: <lệnh/ảnh/log cần gửi lại để agent kiểm tra>
   ```
   rồi dừng chờ người dùng báo xong.
4. **An toàn:**
   - Không chạy lệnh phá hủy (`rm -rf` ngoài thư mục dự án, format, xóa Docker volume khi chưa hỏi).
   - Không commit bí mật (mật khẩu, JWT secret, `.env`). Chỉ commit `.env.example`.
   - Không cài phần mềm cấp hệ thống khi chưa xin phép; chỉ đề xuất lệnh.
   - Mọi thứ chạy trong thư mục dự án, trong Docker hoặc virtualenv.
5. **Commit nhỏ, rõ nghĩa** (ví dụ `feat(api): add JWT login`, `test: whitelist rejects injection`). **Git log được chấm điểm đóng góp**, nên commit đều đặn theo từng tính năng, không gộp một commit khổng lồ vào phút chót. Commit dưới tài khoản Git của người thực hiện, không mạo danh người khác.
6. **Mọi thứ phải chạy được và kiểm thử được.** Giảng viên nói rõ: *báo cáo chỉ có lý thuyết, không có thực nghiệm và không có mã nguồn thì không đạt.*
7. Khi không chắc, **hỏi** thay vì đoán. Khi báo cáo, nêu rõ cái gì đã chạy thật, cái gì chưa kiểm chứng.

---

## 1. Bối cảnh (quy định của giảng viên)

- Học phần: **Chuyên đề tốt nghiệp KT CNTT 1**, Khoa CNTT, ĐH Nguyễn Tất Thành.
- Chủ đề chung: bảo mật mạng và thiết bị + lập trình dịch vụ phía máy chủ + Docker + Kubernetes.
- Thời gian: **7 tuần**. Nhóm của chúng ta: **5 sinh viên**, đã chọn **Đề tài 3**.
- Quy tắc khối lượng: nhóm 5 người = **toàn bộ yêu cầu bắt buộc + tối thiểu 2 mục nâng cao**. Đề tài 3 có đúng 2 mục nâng cao nên **làm cả hai**.
- Sản phẩm cuối: Báo cáo, file lab mô phỏng, kho Git. Thuyết trình 10-15 phút kèm hỏi đáp và demo trực tiếp.
- **Giữa kỳ (cuối tuần 4): demo 10 phút + báo cáo tiến độ ngắn.** Cần cho thấy: hạ tầng mạng cơ bản, API chạy, Docker Compose, kiểm thử cơ bản.

### Thang điểm (10)
| Hạng mục | Điểm |
|---|---|
| Tiến độ, đề cương, demo giữa kỳ | 1.0 |
| Phân tích yêu cầu, thiết kế kiến trúc | 1.5 |
| Triển khai và kiểm thử (mạng, API, container) | **3.5** |
| Phân tích bảo mật, đánh giá, so sánh giải pháp | **2.0** |
| Báo cáo và trình bày | 1.5 |
| Liêm chính học thuật + đóng góp cá nhân (Git log) | 0.5 |

### Lịch 7 tuần
- Tuần 1: đề cương 1-2 trang (mục tiêu, phạm vi, công cụ, phân công, kế hoạch).
- Tuần 2: sơ đồ topo, quy hoạch IP, ma trận chính sách, thiết kế API mẫu, kế hoạch kiểm thử. Báo cáo tiến độ 10 phút.
- Tuần 3-4: dựng hạ tầng mạng cơ bản, lập trình API, Docker Compose, kiểm thử cơ bản. **Demo giữa kỳ cuối tuần 4.**
- Tuần 5: Kubernetes, kịch bản tấn công/phòng thủ, tối ưu, mục nâng cao. Kiểm tra tiến độ 10 phút.
- Tuần 6: hoàn thiện báo cáo kỹ thuật, kiểm thử tự động toàn diện, quét bảo mật image/mã nguồn, nộp bản nháp.
- Tuần 7: chỉnh sửa, nộp sản phẩm cuối, thuyết trình + demo.

---

## 2. Đề tài 3: yêu cầu gốc

**Tên:** API quản trị thiết bị mạng an toàn: xác thực, phân quyền theo vai trò (JEA) và kiểm toán hoạt động.
**Công cụ gợi ý:** Python FastAPI, Netmiko/Paramiko, GNS3/EVE-NG (Cisco vIOS/IOL hoặc container SSH), Docker.
**Ý tưởng:** thay SSH thủ công bằng dịch vụ API tập trung theo AAA + Just Enough Administration. Mọi truy cập thiết bị đi qua API có xác thực, phân quyền theo vai trò và ghi log kiểm toán.

### Bắt buộc
1. REST API bằng FastAPI, xác thực **JWT**, **3 vai trò: Viewer, Operator, Admin**.
2. Ánh xạ vai trò → Privilege Level trên Cisco IOS: Viewer → Level 1; Operator → level tùy biến (lệnh show); Admin → Level 15.
3. Netmiko kết nối **SSH v2**; **whitelist lệnh nghiêm ngặt (3-5 lệnh duyệt trước)**, chống triệt để Command Injection.
4. **Accounting:** lưu toàn bộ hoạt động (ai, lệnh gì, thời gian, kết quả từ router) vào CSDL **append-only**; có API tra cứu log.
5. Đóng gói Docker; thông tin đăng nhập thiết bị qua **biến môi trường/Secret** an toàn.

### Nâng cao (nhóm 5 người: làm cả hai)
- A. Xác thực hai yếu tố **TOTP/2FA** (hoặc RADIUS) cho tài khoản API.
- B. **Rate limiting** và tự **khóa IP/tài khoản** khi đăng nhập sai liên tiếp.

### Yêu cầu chung phải đáp ứng thêm
- Có Docker Compose (tuần 3-4), có Kubernetes (kind/k3s/minikube) (tuần 5).
- Chỉ cần Swagger UI hoặc script cURL/HTML đơn giản để demo, **không cần giao diện phức tạp**.
- Kiểm thử tự động, quét bảo mật image/mã nguồn (Trivy, bandit...).
- Có phân tích bảo mật, so sánh giải pháp (ví dụ: API-gateway + whitelist so với SSH trực tiếp; JWT so với session; TOTP so với RADIUS).
- Cấu trúc thư mục repo: `/docs /src /deploy /configs /scripts`.

---

## 3. Kiến trúc đề xuất

```
[Client: Swagger UI / curl / test script]
        │ HTTPS/HTTP + JWT (+ TOTP khi login)
        ▼
[FastAPI service]  ──► [SQLite: users, audit_log (append-only)]
   │  auth → role check → whitelist check → audit (trước & sau)
   │  Netmiko (SSH v2)
   ▼
[Thiết bị mạng]
   Giai đoạn đầu: container "fake IOS SSH" (Python/paramiko)
   Giai đoạn sau: Cisco IOL/vIOS trong GNS3/EVE-NG
```

### Quyết định thiết kế (agent bám theo, trừ khi người dùng đổi)
- **Ngôn ngữ/framework:** Python 3.11+, FastAPI, Uvicorn, SQLAlchemy (hoặc sqlite3 thuần), Netmiko, PyJWT, passlib[bcrypt], pyotp (TOTP), slowapi hoặc tự viết rate limiter, pytest, httpx.
- **CSDL:** SQLite cho dễ đóng gói (có thể nâng PostgreSQL sau).
- **Thiết bị giả lập giai đoạn đầu:** *không* dùng OpenSSH Linux thuần vì không có prompt kiểu IOS và Netmiko `cisco_ios` sẽ bị treo khi dò prompt. Hãy viết một **SSH server giả lập IOS** bằng paramiko, yêu cầu tối thiểu:
  - Prompt `Router>` cho user privilege 1, `Router#` cho privilege ≥ 2.
  - Chấp nhận các lệnh Netmiko gửi khi vào phiên: `terminal length 0`, `terminal width 511`.
  - Trả dữ liệu mẫu cho các lệnh trong whitelist; lệnh lạ trả `% Invalid input detected at '^' marker.`
  - 3 tài khoản `viewer` (priv 1), `operator` (priv 5), `admin` (priv 15); lệnh vượt quyền trả `% Invalid input...` hoặc `Command authorization failed.`
- **Thiết bị thật (Phase 5):** Cisco IOL/vIOS trong GNS3/EVE-NG. Cấu hình mẫu:

  ```
  hostname R1
  ip domain-name lab.local
  crypto key generate rsa modulus 2048
  ip ssh version 2
  username viewer   privilege 1  secret <pass>
  username operator privilege 5  secret <pass>
  username admin    privilege 15 secret <pass>
  privilege exec level 5 show ip route
  privilege exec level 5 show interfaces
  privilege exec level 5 show ip interface brief
  privilege exec level 5 show version
  line vty 0 4
   login local
   transport input ssh
  ```
  (Agent kiểm lại cú pháp `privilege exec level` cho đúng phiên bản IOS khi làm thật.)

### Ma trận vai trò → lệnh (đề xuất, 5 lệnh)
| Lệnh | Viewer (L1) | Operator (L5) | Admin (L15) |
|---|:--:|:--:|:--:|
| `show version` | ✅ | ✅ | ✅ |
| `show ip interface brief` | ✅ | ✅ | ✅ |
| `show ip route` | ❌ | ✅ | ✅ |
| `show interfaces` | ❌ | ✅ | ✅ |
| `show running-config` | ❌ | ❌ | ✅ |

### Ánh xạ tài khoản
API không để người dùng nhập credential thiết bị. API giữ 3 tài khoản thiết bị (đọc từ env/Secret) và chọn theo vai trò JWT: Viewer dùng `viewer`, Operator dùng `operator`, Admin dùng `admin`. **Phân quyền hai lớp:** (1) whitelist + ma trận ở API, (2) privilege level ngay trên thiết bị (phòng thủ chiều sâu).

---

## 4. Đặc tả API

| Method | Path | Quyền | Mô tả |
|---|---|---|---|
| GET | `/health` | công khai | Trạng thái dịch vụ |
| POST | `/auth/login` | công khai | username+password (+ `otp` ở Phase 6) → JWT |
| GET | `/me` | đã đăng nhập | Thông tin user và vai trò |
| GET | `/commands/allowed` | đã đăng nhập | Danh sách lệnh vai trò này được chạy |
| POST | `/devices/{device_id}/commands` | đã đăng nhập | Body `{"command": "show version"}`; chạy qua Netmiko nếu qua mọi kiểm tra |
| GET | `/audit/logs` | Admin xem tất cả; vai trò khác chỉ xem log của mình | Lọc theo user, thời gian, trạng thái |

**Mã phản hồi:** 401 (chưa/sai xác thực), 403 (sai vai trò hoặc lệnh không được phép), 422 (dữ liệu không hợp lệ), 429 (rate limit), 423 (tài khoản bị khóa), 502/504 (thiết bị lỗi/timeout).

### Quy tắc chống Command Injection (bắt buộc)
- So khớp **chính xác** sau khi chuẩn hóa (`strip`, gộp khoảng trắng, hạ chữ thường) với danh sách cho phép. **Không** dùng `startswith`, không nối chuỗi từ input vào lệnh.
- Từ chối nếu có ký tự điều khiển/xuống dòng (`\n`, `\r`, `\x00`), `;`, `|`, `&`, `` ` ``, `$`, `>`, `<`, độ dài > 64.
- Lệnh gửi cho Netmiko lấy **từ hằng số whitelist**, không phải chuỗi thô từ người dùng.
- Mọi lần bị chặn đều ghi audit với trạng thái `DENIED`.

### Accounting append-only
- Bảng `audit_log`: `id, ts_utc, username, role, source_ip, device_id, command, status (ALLOWED/DENIED/ERROR/LOGIN_OK/LOGIN_FAIL), device_output (cắt tối đa N KB), prev_hash, hash`.
- Chặn sửa/xóa bằng **trigger SQLite** `BEFORE UPDATE` và `BEFORE DELETE` → `RAISE(ABORT, 'audit_log is append-only')`.
- (Điểm cộng) **chuỗi băm**: `hash = sha256(prev_hash + dữ liệu dòng)`; viết endpoint hoặc script `verify_chain` để phát hiện sửa log.
- Ghi log cả đăng nhập thành công/thất bại và các lệnh bị từ chối, không chỉ lệnh chạy thành công.

### Bảo mật khác
- JWT HS256, `exp` ngắn (≈30 phút), claim `sub`, `role`; secret từ env (`JWT_SECRET`), không hardcode.
- Mật khẩu người dùng băm bcrypt. Credential thiết bị từ env/Docker secret/K8s Secret.
- Nâng cao A (TOTP): `pyotp`, mỗi user có `totp_secret`, endpoint đăng ký (trả secret/QR một lần), login yêu cầu `otp`.
- Nâng cao B: giới hạn số request/phút theo IP; đếm đăng nhập sai theo tài khoản và IP; sai ≥ 5 lần → khóa 15 phút (HTTP 423), ghi audit.

---

## 5. Cấu trúc repo

```
chuyende3/
├─ docs/            # đề cương, thiết kế, báo cáo, ảnh chụp, log kiểm thử
├─ src/
│  ├─ api/          # FastAPI app (main.py, auth.py, rbac.py, whitelist.py, device.py, audit.py, models.py)
│  ├─ fake_ios/     # SSH server giả lập IOS (paramiko)
│  └─ tests/        # pytest
├─ deploy/          # docker-compose.yml, Dockerfile, k8s/ manifests
├─ configs/         # cấu hình router mẫu, .env.example
├─ scripts/         # smoke test, demo_curl.sh / demo.ps1, seed_users.py
├─ .gitignore       # .env, .venv, *.db, __pycache__
├─ requirements.txt
└─ README.md        # cách chạy trong 5 lệnh
```

---

## 6. Kịch bản kiểm thử và demo (dùng cho giữa kỳ và cuối kỳ)

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T1 | `docker compose up` rồi `/health` | 200 OK |
| T2 | Login đúng/sai mật khẩu | 200 + JWT / 401, cả hai có audit |
| T3 | Viewer chạy `show version` | 200, có output |
| T4 | Viewer chạy `show running-config` | 403, audit `DENIED` |
| T5 | Chèn lệnh: `show version; reload`, `show version\nreload`, `show version | include x` | 403/422, audit `DENIED`, router không nhận |
| T6 | Operator chạy `show ip route` | 200 |
| T7 | Admin chạy `show running-config` | 200 |
| T8 | `GET /audit/logs` bằng Admin | thấy đủ T2-T7 |
| T9 | Cố `UPDATE`/`DELETE` bảng `audit_log` | bị trigger chặn |
| T10 | Token hết hạn/sai chữ ký | 401 |
| T11 *(Phase 6)* | Login thiếu/sai OTP | 401 |
| T12 *(Phase 6)* | Sai mật khẩu ≥ 5 lần | 423 khóa tài khoản; vượt rate limit → 429 |

Tự động hóa bằng `pytest` (`src/tests/`) và một script demo (`scripts/demo.ps1` hoặc `demo_curl.sh`) chạy lại T1-T10 theo thứ tự để dùng khi demo.

---

## 7. Các giai đoạn (Phase)

> Ký hiệu: 🤖 = agent làm được · 👤 = người dùng làm, agent hướng dẫn (dùng khối HUMAN TASK ở mục 0.3)

### Phase 0: Kiểm tra môi trường (trước mọi thứ)
- 👤 Cài (Windows 11): Git, VS Code, Python 3.11+, Docker Desktop (WSL2 backend), Wireshark. Bật ảo hóa CPU (VT-x/AMD-V) trong BIOS nếu đang tắt.
- 🤖 Chạy lệnh kiểm tra và đối chiếu: `git --version`, `python --version`, `docker --version`, `docker run hello-world`.
- **Hoàn thành khi:** cả 4 lệnh chạy đúng.

### Phase 1: Khung dự án và thiết bị giả lập
- 🤖 Tạo cấu trúc repo, `.gitignore`, `requirements.txt`, `README.md` khung.
- 🤖 Viết `fake_ios` (paramiko) theo mục 3 và `scripts/netmiko_smoke.py` (Netmiko `cisco_ios` SSH vào fake_ios, chạy `show version`).
- 👤 Tạo repo GitHub, mời 4 thành viên, push lần đầu (agent đưa lệnh).
- **Hoàn thành khi:** smoke test in ra output giả lập của `show version` cho cả 3 tài khoản với prompt đúng.

### Phase 2: API lõi (JWT, vai trò, whitelist, chạy lệnh)
- 🤖 Làm `/auth/login`, `/me`, `/commands/allowed`, `/devices/{id}/commands`, RBAC theo ma trận, whitelist theo mục 4, kết nối Netmiko theo vai trò.
- 🤖 Viết pytest cho T2-T7, T10, đặc biệt các payload injection ở T5.
- **Hoàn thành khi:** pytest xanh; chạy tay qua Swagger UI (`/docs`) được T3-T7.

### Phase 3: Accounting append-only
- 🤖 Bảng `audit_log` + trigger + chuỗi băm + `/audit/logs` + script `verify_chain`.
- 🤖 pytest cho T8, T9.
- **Hoàn thành khi:** mọi hành động (kể cả bị từ chối, login fail) có trong log; UPDATE/DELETE bị chặn.

### Phase 4: Docker Compose và gói demo giữa kỳ ⭐ (mốc giữa kỳ)
- 🤖 `Dockerfile` (non-root user), `docker-compose.yml` (api + fake_ios + volume cho SQLite), `.env.example`, `scripts/seed_users.py`, `scripts/demo.ps1`.
- 🤖 Cập nhật README: chạy được từ máy sạch bằng ≤ 5 lệnh.
- 👤 Chạy thử `docker compose up` trên máy mình và máy một bạn khác; quay **video dự phòng** màn hình demo; soạn slide (agent có thể viết nội dung/outline slide).
- **Hoàn thành khi:** T1-T10 chạy đúng trong Compose; có video dự phòng; slide 5 trang theo bố cục: đề tài/phân công → kiến trúc → ma trận phân quyền + whitelist → demo → tiến độ/kế hoạch.

### Phase 5: Hoàn thiện Fake IOS (thay cho thiết bị Cisco thật)
- 🤖 Nâng `fake_ios` lên mức mô phỏng sát IOS: 3 user priv 1/5/15; prompt `>` và `#`; lệnh `show privilege`; **thiết bị tự từ chối lệnh vượt level** (trả `% Invalid input detected at '^' marker.`) độc lập với API; chỉ chấp nhận SSH v2 (từ chối Telnet/SSH v1); banner và hostname; `show running-config` có nội dung giống IOS thật.
- 🤖 Chạy 2-3 container thiết bị (R1, R2, R3) để API có nhiều `device_id`; thông tin từng thiết bị nằm trong env/file cấu hình, không hardcode.
- 🤖 Tạo `configs/R1-running-config.txt`: cấu hình Cisco IOS thật tương đương (mục 3) để đối chiếu trong báo cáo, và `docs/simulation-notes.md` nêu rõ phần nào được mô phỏng, phần nào khác thiết bị thật.
- 🤖 Test chứng minh phòng thủ 2 lớp: dùng Netmiko kết nối **thẳng** vào fake_ios (bỏ qua API) bằng user `viewer` chạy `show running-config` thì bị thiết bị từ chối.
- 👤 (Tùy chọn) Chụp Wireshark/tshark cho thấy phiên SSH đã mã hóa, để làm bằng chứng trong báo cáo.
- **Hoàn thành khi:** T3-T7 đạt với nhiều thiết bị; test truy cập trực tiếp ở trên đạt; có `docs/simulation-notes.md`.

### Phase 5 (TÙY CHỌN, chỉ làm nếu sau này có image Cisco): chuyển sang thiết bị thật
- 👤 Lấy image Cisco IOL/vIOS (xin giảng viên/khoa), cài GNS3 hoặc EVE-NG, dựng topo R1 + máy chạy API, đặt IP.
- 🤖 Đưa cấu hình mẫu mục 3 (kiểm lại cú pháp), hướng dẫn kiểm tra `show privilege`, SSH v2.
- 🤖 Đổi cấu hình thiết bị trong `.env` sang router thật, chạy lại T3-T7.
- 👤 Chụp màn hình/Wireshark chứng minh SSH v2 (mã hóa) thay vì Telnet.
- **Hoàn thành khi:** viewer thật sự bị thiết bị từ chối lệnh L5/L15 (phòng thủ 2 lớp), có ảnh chụp làm bằng chứng cho báo cáo.

### Phase 6: Nâng cao A + B
- 🤖 TOTP (pyotp), rate limit, khóa tài khoản theo mục 4. pytest cho T11, T12.
- 👤 Thử TOTP bằng ứng dụng Authenticator trên điện thoại.
- **Hoàn thành khi:** T11, T12 đạt.

### Phase 7: Kubernetes
- 🤖 Manifest trong `deploy/k8s/`: Namespace, Deployment, Service, Secret (credential thiết bị, JWT secret), PVC cho SQLite.
- 👤 Cài `kind` hoặc `minikube`, chạy `kubectl apply`, chụp kết quả.
- **Hoàn thành khi:** pod `Running`, T1-T10 chạy qua `kubectl port-forward`.

### Phase 8: Bảo mật, kiểm thử toàn diện, báo cáo
- 🤖 Chạy `bandit`, `pip-audit`, quét image bằng **Trivy**; sửa lỗi mức CRITICAL/HIGH; gom log vào `docs/`.
- 🤖 Dựng khung báo cáo (phân tích yêu cầu, kiến trúc, triển khai, kiểm thử, phân tích bảo mật, so sánh giải pháp, hạn chế/hướng phát triển).
- 👤 Viết phần nhận xét cá nhân, chụp ảnh minh họa, kiểm tra liêm chính học thuật (trích dẫn nguồn).
- **Hoàn thành khi:** báo cáo đủ chương, kèm bằng chứng thực nghiệm.

### Phase 9: Chốt nộp và thuyết trình
- 🤖 Rà soát repo (README, `.env.example`, không lộ secret), viết kịch bản demo từng phút.
- 👤 Tập thuyết trình, phân công người nói/người thao tác, nộp sản phẩm.

---

## 8. Danh sách việc agent KHÔNG tự làm (người dùng làm, agent hướng dẫn)

- Cài đặt phần mềm lên máy, bật ảo hóa trong BIOS, cài/cấu hình GNS3/EVE-NG (giao diện đồ họa).
- Lấy image Cisco (bản quyền), nhập vào GNS3/EVE-NG.
- Chụp Wireshark, chụp màn hình, quay video demo.
- Tạo tài khoản/repo GitHub, mời thành viên, push (nếu agent không có quyền).
- Thử TOTP bằng điện thoại.
- Họp nhóm, phân công, nộp đề cương/báo cáo/sản phẩm, thuyết trình.
- Viết nhận xét và đóng góp cá nhân của từng thành viên (Git log và phần liêm chính học thuật).

---

## 9. Checklist demo giữa kỳ (10 phút)

- [ ] `docker compose up` chạy một lệnh, không lỗi.
- [ ] Swagger UI mở được, login lấy JWT.
- [ ] Viewer: lệnh hợp lệ chạy được, lệnh Admin bị 403.
- [ ] Lệnh chèn (`; reload`) bị chặn.
- [ ] Admin chạy `show running-config` được.
- [ ] `/audit/logs` hiển thị đầy đủ vết trên.
- [ ] Có video dự phòng, lab/Compose đã bật sẵn trước giờ trình bày.
- [ ] Mỗi thành viên đều có commit; phân công người nói/thao tác/trả lời.

---

## 10. Báo cáo của agent sau mỗi Phase (định dạng)

```
## Phase X: <tên>
- Đã làm: ...
- Chạy kiểm chứng: <lệnh> → <kết quả thật>
- Chưa kiểm chứng/rủi ro: ...
- Cần người dùng làm: ... (nếu có, kèm khối HUMAN TASK)
- Câu hỏi cần xác nhận trước khi sang Phase tiếp: ...
```