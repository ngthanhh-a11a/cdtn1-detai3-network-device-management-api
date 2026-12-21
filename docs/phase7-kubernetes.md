# TÀI LIỆU KỸ THUẬT TRIỂN KHAI KUBERNETES (PHASE 7)
## Đề tài 3: API Quản Trị Thiết Bị Mạng An Toàn

---

## 1. Tổng Quan Kiến Trúc Kubernetes (Cloud-Native)

Hệ thống được chuyển đổi từ mô hình Docker Compose sang cụm **Kubernetes** chuẩn doanh nghiệp, đóng gói trong namespace biệt lập `netsec`:

```
                                  [Client: Trình duyệt / Swagger UI / CLI]
                                                     │
                                                     ▼
                                      [NodePort Service: 30080 -> 8000]
                                                     │
                                                     ▼
╔═══════════════════════════════════════ Namespace: netsec ═══════════════════════════════════════╗
║                                                                                                 ║
║   ┌─────────────────────────────────── Pod: netsec-api ─────────────────────────────────────┐   ║
║   │  [InitContainer: init-seed-db] ──► Kiểm tra & Seed users ban đầu vào SQLite             │   ║
║   │  [AppContainer: api]           ──► FastAPI Gateway (non-root UID 10001, port 8000)      │   ║
║   │                                                                                         │   ║
║   │  Volume Mounts:                                                                         │   ║
║   │  • /app/data ◄── [PVC: sqlite-pvc (1Gi, ReadWriteOnce)] ──► audit.db (WAL + Hash Chain) │   ║
║   │                                                                                         │   ║
║   │  Environment from:                                                                      │   ║
║   │  • ConfigMap: netsec-config (Cấu hình hệ thống, CoreDNS routers, Rate Limiting)         │   ║
║   │  • Secret: netsec-secrets (JWT_SECRET, Passwords, SSH Credentials)                      │   ║
║   └───────────────────────────────┬─────────────────────┬───────────────────┬───────────────┘   ║
║                                   │                     │                   │                   ║
║                     CoreDNS SSH:22│       CoreDNS SSH:22│     CoreDNS SSH:22│                   ║
║                                   ▼                     ▼                   ▼                   ║
║                         [Service: router-r1]  [Service: router-r2]  [Service: router-r3]        ║
║                                   │                     │                   │                   ║
║                                   ▼                     ▼                   ▼                   ║
║                         [Pod: fake-ios-r1]    [Pod: fake-ios-r2]    [Pod: fake-ios-r3]          ║
║                                                                                                 ║
║   ═════════════════════════════ Zero-Trust NetworkPolicy ════════════════════════════════════   ║
║   * NetworkPolicy: isolate-routers-zero-trust                                                   ║
║     - Ingress tới cụm Pods router (cổng TCP:22) CHỈ chấp nhận nguồn từ Pod `netsec-api`.       ║
║     - Khóa 100% mọi truy cập từ ngoài namespace hoặc từ các Pod khác.                           ║
╚═════════════════════════════════════════════════════════════════════════════════════════════════╝
```

---

## 2. Danh Mục Các Manifests Kỹ Thuật (`deploy/k8s/`)

| Thứ tự | File Manifest | Loại tài nguyên K8s | Mục đích & Đặc tả kỹ thuật |
|:---:|---|---|---|
| **00** | [00-namespace.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/00-namespace.yaml) | `Namespace` | Tạo không gian tên cô lập `netsec`. |
| **01** | [01-secret.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/01-secret.yaml) | `Secret` | Lưu trữ `JWT_SECRET`, mật khẩu khởi tạo tài khoản API và SSH credentials thiết bị *(dạng `stringData` plaintext chỉ dùng cho lab demo; production phải quản lý bằng Sealed Secrets / External Secrets ngoài Git)*. |
| **02** | [02-configmap.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/02-configmap.yaml) | `ConfigMap` | Khai báo biến môi trường: `ENVIRONMENT=production`, Rate Limits, trỏ DNS 3 router (`router-r1`, `router-r2`, `router-r3`). |
| **03** | [03-pvc.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/03-pvc.yaml) | `PersistentVolumeClaim` | Cấp phát 1Gi dung lượng lưu trữ bền vững cho CSDL SQLite (`audit.db`). |
| **04** | [04-routers.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/04-routers.yaml) | `Deployment` & `Service` | Khởi chạy 3 router Cisco giả lập (R1, R2, R3) chạy non-root (UID 10002) và mở Service `ClusterIP` cổng 22. |
| **05** | [05-api.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/05-api.yaml) | `Deployment` | Triển khai API Gateway: `replicas: 1`, `strategy: Recreate`, InitContainer tự động seed CSDL, probes liveness/readiness `/health`. |
| **06** | [06-networkpolicy.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/06-networkpolicy.yaml) | `NetworkPolicy` | Thiết lập bảo mật Zero-Trust: Chỉ cho phép Pod API kết nối TCP 22 tới router *(cần CNI hỗ trợ NetworkPolicy như Calico/Cilium để enforce thực tế)*. |
| **07** | [07-service.yaml](file:///c:/Users/ADMIN/Desktop/cdtn1/deploy/k8s/07-service.yaml) | `Service` | Dịch vụ `NodePort: 30080` mở cổng truy cập Swagger UI trực tiếp từ máy host. |

---

## 3. Các Giải Pháp Kỹ Thuật Quan Trọng

### 3.1. Bảo toàn tính toàn vẹn CSDL SQLite WAL & Chuỗi băm SHA-256
- Do SQLite chạy trên file hệ thống với cơ chế ghi nối tiếp (Append-Only) và liên kết băm SHA-256 chặt chẽ giữa các bản ghi, hệ thống **không cho phép multi-writer** (nhiều pod cùng ghi).
- **Cấu hình bắt buộc**:
  - `replicas: 1`
  - `strategy: { type: Recreate }`: Đảm bảo Pod cũ bị hủy hoàn toàn trước khi Pod mới khởi động, không bao giờ xảy ra xung đột khóa file SQLite (`database is locked`).
  - PVC sử dụng `ReadWriteOnce` gắn trực tiếp vào thư mục `/app/data`.

### 3.2. Zero-Touch Bootstrapping (Khởi tạo không chạm)
- Pod `netsec-api` được tích hợp `initContainers`:
  ```yaml
  initContainers:
    - name: init-seed-db
      image: cdtn1-api:latest
      command: ["python", "scripts/seed_users.py"]
  ```
- Khi triển khai trên cụm sạch, Init Container sẽ tự động tạo bảng, cài đặt SQLite Triggers và seed 3 tài khoản mặc định (`viewer`, `operator`, `admin`) với mật khẩu đọc từ `Secret`.

### 3.3. Định danh mạng động CoreDNS
- Không phụ thuộc vào IP tĩnh như Docker Compose (`172.20.0.11-13`).
- `02-configmap.yaml` cấu hình tên ngắn `router-r1`, `router-r2`, `router-r3`; CoreDNS trong namespace `netsec` tự phân giải tương ứng tới:
  - Router 1: `router-r1.netsec.svc.cluster.local:22`
  - Router 2: `router-r2.netsec.svc.cluster.local:22`
  - Router 3: `router-r3.netsec.svc.cluster.local:22`

---

## 4. Hướng Dẫn Vận Hành & Kiểm Thử Trên Cụm K8s

### Bước 1: Triển khai toàn bộ cụm K8s bằng 1 lệnh
```powershell
powershell -ExecutionPolicy Bypass -File deploy/k8s/deploy-k8s.ps1
```
Script tự động:
1. Kiểm tra kết nối cụm K8s.
2. Build image Docker `cdtn1-api:latest` và `cdtn1-fake-ios:latest`.
3. Áp dụng tuần tự các manifest từ `00` đến `07`.
4. Chờ toàn bộ Pods đạt trạng thái `Ready`.

### Bước 2: Kiểm tra trạng thái Pods & Services
```powershell
kubectl get pods,svc,pvc -n netsec
```

### Bước 3: Chạy kịch bản kiểm thử nghiệm thu tự động (T1 - T12)
```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo-k8s.ps1
```
Script sẽ kiểm tra phản hồi qua `NodePort 30080` (hoặc cổng `8000` nếu port-forward) và gọi `demo.ps1 -Mode k8s` thực thi 14 bài test kiểm tra xác thực, RBAC, JEA, Whitelist, Hash Chain, 2FA và Lockout. Sau bài test T12, script tự chạy `kubectl rollout restart deployment/netsec-api -n netsec` để xóa trạng thái khóa IP trong RAM và mở khóa tài khoản SQLite *(lưu ý: nếu đang dùng `kubectl port-forward`, cần chạy lại lệnh port-forward sau khi pod restart)*.

### Bước 4: Mở Swagger UI tương tác trực tiếp
- Trực tiếp qua NodePort: `http://localhost:30080/docs`
- Hoặc qua Port-Forward:
  ```powershell
  kubectl port-forward -n netsec svc/netsec-api-service 8000:8000
  ```
  Và mở `http://localhost:8000/docs`.

