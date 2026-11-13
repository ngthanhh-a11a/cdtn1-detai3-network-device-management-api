# PowerShell deployment script for Kubernetes (Phase 7)
# Supports both Docker Desktop Kubernetes and Kind/Minikube

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  NETSECURE API - KUBERNETES DEPLOYMENT SCRIPT (PHASE 7)  " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Check cluster connectivity
Write-Host "`n[1/5] Kiem tra ket noi cum Kubernetes..." -ForegroundColor Yellow
$clusterInfo = kubectl cluster-info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[LOI] Khong the ket noi toi cum Kubernetes!" -ForegroundColor Red
    Write-Host "Vui long bat Kubernetes trong Docker Desktop (Settings -> Kubernetes -> Enable) hoac chay 'kind create cluster --name netsec'." -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Da ket noi toi cum Kubernetes thanh cong." -ForegroundColor Green

# 2. Build local Docker images
Write-Host "`n[2/5] Xay dung Docker images..." -ForegroundColor Yellow
docker build -f deploy/Dockerfile.api -t cdtn1-api:latest .
docker build -f deploy/Dockerfile.fake_ios -t cdtn1-fake-ios:latest .

# 3. Load into Kind if current context is kind
$currentContext = kubectl config current-context 2>&1
if ($currentContext -like "*kind*") {
    Write-Host "`n[3/5] Phat hien cum Kind, nap images vao node..." -ForegroundColor Yellow
    $clusterName = ($currentContext -split "-")[-1]
    if (-not $clusterName) { $clusterName = "netsec" }
    kind load docker-image cdtn1-api:latest --name $clusterName
    kind load docker-image cdtn1-fake-ios:latest --name $clusterName
} else {
    Write-Host "`n[3/5] Cum Docker Desktop / Local su dung truc tiep local images cache." -ForegroundColor Green
}

# 4. Apply Kubernetes Manifests in order
Write-Host "`n[4/5] Ap dung cac Kubernetes Manifests..." -ForegroundColor Yellow
kubectl apply -f deploy/k8s/00-namespace.yaml
kubectl apply -f deploy/k8s/01-secret.yaml
kubectl apply -f deploy/k8s/02-configmap.yaml
kubectl apply -f deploy/k8s/03-pvc.yaml
kubectl apply -f deploy/k8s/04-routers.yaml
kubectl apply -f deploy/k8s/05-api.yaml
kubectl apply -f deploy/k8s/06-networkpolicy.yaml
kubectl apply -f deploy/k8s/07-service.yaml

# 5. Wait for Pods to be ready
Write-Host "`n[5/5] Cho cac Pods san sang hoat dong (Ready)..." -ForegroundColor Yellow
kubectl wait --namespace netsec --for=condition=ready pod -l app=fake-ios --timeout=90s
kubectl wait --namespace netsec --for=condition=ready pod -l app=netsec-api --timeout=90s

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host "  TRIEN KHAI KUBERNETES HOAN TAT THANH CONG!              " -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
kubectl get pods,svc,pvc -n netsec

Write-Host "`n[TRUY CAP HE THONG]" -ForegroundColor Cyan
Write-Host "- Swagger UI qua NodePort: http://localhost:30080/docs" -ForegroundColor Yellow
Write-Host "- Hoac port-forward:       kubectl port-forward -n netsec svc/netsec-api-service 8000:8000" -ForegroundColor Yellow
Write-Host "- Chay kiem thu K8s:       powershell -File scripts/demo-k8s.ps1" -ForegroundColor Yellow

