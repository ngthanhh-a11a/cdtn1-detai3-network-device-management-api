# Script verification for Kubernetes Cluster Deployment (Phase 7)
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  NETSECURE API - KIEM THU TUDONG CUM KUBERNETES (PHASE 7)        " -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. Try NodePort 30080 first
$targetUrl = "http://localhost:30080"
$isNodePortAccessible = $false

try {
    $res = Invoke-RestMethod -Uri "$targetUrl/health" -Method Get -TimeoutSec 3 -ErrorAction Stop
    if ($res.status -eq "ok") {
        $isNodePortAccessible = $true
        Write-Host "[OK] Phat hien API dang phan hoi tot qua NodePort: $targetUrl" -ForegroundColor Green
    }
} catch {
    Write-Host "[INFO] Cong NodePort 30080 chua san sang tren localhost. Thu kiem tra port 8000..." -ForegroundColor Yellow
}

# 2. Try port 8000
if (-not $isNodePortAccessible) {
    try {
        $res = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get -TimeoutSec 3 -ErrorAction Stop
        if ($res.status -eq "ok") {
            $targetUrl = "http://localhost:8000"
            Write-Host "[OK] Phat hien API dang phan hoi tot qua cong 8000 (port-forward)" -ForegroundColor Green
        }
    } catch {
        Write-Host "[CANH BAO] Khong the ket noi toi cong 30080 hoac 8000." -ForegroundColor Red
        Write-Host "Neu dang dung Kind hoac Minikube, hay chay lenh port-forward trong terminal rieng:" -ForegroundColor Yellow
        Write-Host "  kubectl port-forward -n netsec svc/netsec-api-service 8000:8000" -ForegroundColor Cyan
        exit 1
    }
}

# 3. Execute demo.ps1 with target Kubernetes URL
Write-Host "`nDang chay bo kiem thu T1 - T12 tren cum Kubernetes ($targetUrl)...`n" -ForegroundColor Yellow
& "$PSScriptRoot/demo.ps1" -BaseUrl $targetUrl -Mode "k8s"

