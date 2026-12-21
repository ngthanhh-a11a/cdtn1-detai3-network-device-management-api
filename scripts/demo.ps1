# ==============================================================================
# Script Kiem Thu Tu Dong T1 - T12 qua REST API (14 bai kiem tra)
# ==============================================================================
param(
    [string]$BaseUrl = "http://localhost:8000",
    [ValidateSet("auto", "docker", "k8s", "none")]
    [string]$Mode = "auto"
)

$TotalPassed = 0
$TotalFailed = 0

function Get-HttpStatusCode {
    param($ErrorRecord)
    if ($null -ne $ErrorRecord -and $null -ne $ErrorRecord.Exception.Response) {
        return [int]$ErrorRecord.Exception.Response.StatusCode.value__
    }
    return $null
}

function Wait-ApiReady {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 45
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $res = Invoke-RestMethod -Uri "$Url/health" -Method Get -TimeoutSec 2 -ErrorAction Stop
            if ($res.status -eq "ok") { return $true }
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    return $false
}

function Reset-ApiLockoutState {
    param(
        [string]$TargetMode,
        [string]$Url
    )
    $resolved = $TargetMode
    if ($resolved -eq "auto") {
        if ($Url -match ":30080") {
            $resolved = "k8s"
        } else {
            $cid = & docker compose ps --status running -q api 2>$null
            if ($LASTEXITCODE -eq 0 -and $cid) {
                $resolved = "docker"
            } else {
                & kubectl get deployment netsec-api -n netsec 1>$null 2>$null
                if ($LASTEXITCODE -eq 0) {
                    $resolved = "k8s"
                } else {
                    $resolved = "none"
                }
            }
        }
    }

    if ($resolved -eq "docker") {
        & docker compose restart api 1>$null 2>$null
        if ($LASTEXITCODE -eq 0 -and (Wait-ApiReady -Url $Url -TimeoutSeconds 45)) {
            Write-Host "       [RESET] Da restart container api (xoa IP lockout RAM & mo khoa DB)." -ForegroundColor DarkGray
        } else {
            Write-Host "       [WARN] Khong the xac nhan restart container api. Neu chay lai bi 423, chay: docker compose restart api" -ForegroundColor Yellow
        }
    } elseif ($resolved -eq "k8s") {
        & kubectl rollout restart deployment/netsec-api -n netsec 1>$null 2>$null
        if ($LASTEXITCODE -eq 0) {
            & kubectl rollout status deployment/netsec-api -n netsec --timeout=90s 1>$null 2>$null
            if (Wait-ApiReady -Url $Url -TimeoutSeconds 30) {
                Write-Host "       [RESET] Da rollout restart deployment/netsec-api (xoa IP lockout RAM & mo khoa DB)." -ForegroundColor DarkGray
            } else {
                Write-Host "       [WARN] Pod da restart. Neu dang dung port-forward cong 8000, hay chay lai lenh kubectl port-forward." -ForegroundColor Yellow
            }
        } else {
            Write-Host "       [WARN] Khong the rollout restart deployment/netsec-api trong namespace netsec." -ForegroundColor Yellow
        }
    } else {
        Write-Host "       [WARN] Bo qua buoc reset tu dong (Mode=$resolved). Can restart dich vu API truoc khi chay lai script." -ForegroundColor Yellow
    }
}

function Report-Step {
    param(
        [string]$Title,
        [bool]$IsPassed,
        [string]$Detail = ""
    )
    if ($IsPassed) {
        Write-Host "[PASS] $Title" -ForegroundColor Green
        if ($Detail) { Write-Host "       $Detail" -ForegroundColor DarkGray }
        $script:TotalPassed++
    } else {
        Write-Host "[FAIL] $Title" -ForegroundColor Red
        if ($Detail) { Write-Host "       Error: $Detail" -ForegroundColor Yellow }
        $script:TotalFailed++
    }
}

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  KIEM THU TU DONG - DE TAI 3: API QUAN TRI THIET BI MANG AN TOAN" -ForegroundColor Cyan
Write-Host "  Target: $BaseUrl | Mode: $Mode" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# ------------------------------------------------------------------------------
# T1: Health check
# ------------------------------------------------------------------------------
try {
    $res = Invoke-RestMethod -Uri "$BaseUrl/health" -Method Get
    Report-Step -Title "T1: Health Check (GET /health)" -IsPassed ($res.status -eq "ok") -Detail "Status: $($res.status), Version: $($res.version)"
} catch {
    Report-Step -Title "T1: Health Check" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T2: Login dung / sai mat khau
# ------------------------------------------------------------------------------
$ViewerToken = ""
$OperatorToken = ""
$AdminToken = ""

# 2.1 Login dung (Viewer)
try {
    $body = @{ username = "viewer"; password = "viewer123" } | ConvertTo-Json
    $res = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $body -ContentType "application/json"
    $ViewerToken = $res.access_token
    Report-Step -Title "T2.1: Login dung Viewer" -IsPassed ($ViewerToken.Length -gt 20) -Detail "Nhan access_token thanh cong"
} catch {
    Report-Step -Title "T2.1: Login dung Viewer" -IsPassed $false -Detail $_.Exception.Message
}

# 2.2 Login dung (Operator & Admin)
try {
    $bodyOp = @{ username = "operator"; password = "operator123" } | ConvertTo-Json
    $resOp = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyOp -ContentType "application/json"
    $OperatorToken = $resOp.access_token

    $bodyAdmin = @{ username = "admin"; password = "admin123" } | ConvertTo-Json
    $resAdmin = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyAdmin -ContentType "application/json"
    $AdminToken = $resAdmin.access_token
    $bothTokens = ($null -ne $OperatorToken) -and ($null -ne $AdminToken)
    Report-Step -Title "T2.2: Login Operator & Admin" -IsPassed $bothTokens -Detail "Nhan du token cho ca 3 vai tro"
} catch {
    Report-Step -Title "T2.2: Login Operator & Admin" -IsPassed $false -Detail $_.Exception.Message
}

# 2.3 Login sai mat khau
try {
    $body = @{ username = "viewer"; password = "wrong_password" } | ConvertTo-Json
    Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $body -ContentType "application/json"
    Report-Step -Title "T2.3: Login sai mat khau" -IsPassed $false -Detail "API khong chan mat khau sai"
} catch {
    $code = Get-HttpStatusCode $_
    Report-Step -Title "T2.3: Login sai mat khau bi tu choi" -IsPassed ($code -eq 401) -Detail "Tra ve dung HTTP 401 Unauthorized (actual: $code)"
}

# ------------------------------------------------------------------------------
# T3: Viewer chay lenh hop le 'show version' tren R1
# ------------------------------------------------------------------------------
try {
    $headers = @{ Authorization = "Bearer $ViewerToken" }
    $body = @{ command = "show version" } | ConvertTo-Json
    $res = Invoke-RestMethod -Uri "$BaseUrl/devices/r1/commands" -Method Post -Headers $headers -Body $body -ContentType "application/json"
    $hasBanner = $res.output -match "Cisco IOS Software"
    Report-Step -Title "T3: Viewer chay 'show version' tren R1" -IsPassed $hasBanner -Detail "Output nhan dien Cisco IOS banner"
} catch {
    Report-Step -Title "T3: Viewer chay 'show version'" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T4: Viewer chay lenh vuot quyen 'show running-config' tren R1
# ------------------------------------------------------------------------------
try {
    $headers = @{ Authorization = "Bearer $ViewerToken" }
    $body = @{ command = "show running-config" } | ConvertTo-Json
    Invoke-RestMethod -Uri "$BaseUrl/devices/r1/commands" -Method Post -Headers $headers -Body $body -ContentType "application/json"
    Report-Step -Title "T4: Viewer chay 'show running-config'" -IsPassed $false -Detail "Lenh vuot quyen khong bi chan"
} catch {
    $code = Get-HttpStatusCode $_
    Report-Step -Title "T4: Viewer chay 'show running-config' bi chan" -IsPassed ($code -eq 403) -Detail "Tra ve dung HTTP 403 Forbidden (actual: $code)"
}

# ------------------------------------------------------------------------------
# T5: Chen lenh Command Injection bi chan boi Whitelist
# ------------------------------------------------------------------------------
$injectionPayloads = @(
    'show version; reload',
    "show version`nreload",
    'show version | include x',
    'show version & ping 1.1.1.1',
    'show version `id`'
)
$injectionBlockedCount = 0
foreach ($p in $injectionPayloads) {
    try {
        $headers = @{ Authorization = "Bearer $AdminToken" }
        $body = @{ command = $p } | ConvertTo-Json
        Invoke-RestMethod -Uri "$BaseUrl/devices/r1/commands" -Method Post -Headers $headers -Body $body -ContentType "application/json"
    } catch {
        if ((Get-HttpStatusCode $_) -eq 422) {
            $injectionBlockedCount++
        }
    }
}
$allInjectionsBlocked = ($injectionBlockedCount -eq $injectionPayloads.Count)
Report-Step -Title "T5: Chong Command Injection (5 payloads)" -IsPassed $allInjectionsBlocked -Detail "Chan $injectionBlockedCount/$($injectionPayloads.Count) payload nguy hiem bang HTTP 422"

# ------------------------------------------------------------------------------
# T6: Operator chay 'show ip route' tren R2
# ------------------------------------------------------------------------------
try {
    $headers = @{ Authorization = "Bearer $OperatorToken" }
    $body = @{ command = "show ip route" } | ConvertTo-Json
    $res = Invoke-RestMethod -Uri "$BaseUrl/devices/r2/commands" -Method Post -Headers $headers -Body $body -ContentType "application/json"
    $hasRoute = $res.output -match "Codes: L - local"
    Report-Step -Title "T6: Operator chay 'show ip route' tren R2" -IsPassed $hasRoute -Detail "Nhan bang dinh tuyen thanh cong"
} catch {
    Report-Step -Title "T6: Operator chay 'show ip route'" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T7: Admin chay 'show running-config' tren R3
# ------------------------------------------------------------------------------
try {
    $headers = @{ Authorization = "Bearer $AdminToken" }
    $body = @{ command = "show running-config" } | ConvertTo-Json
    $res = Invoke-RestMethod -Uri "$BaseUrl/devices/r3/commands" -Method Post -Headers $headers -Body $body -ContentType "application/json"
    $hasConfig = $res.output -match "Current configuration"
    Report-Step -Title "T7: Admin chay 'show running-config' tren R3" -IsPassed $hasConfig -Detail "Trich xuat cau hinh router thanh cong"
} catch {
    Report-Step -Title "T7: Admin chay 'show running-config'" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T8: Admin tra cuu Audit Logs day du cac vet
# ------------------------------------------------------------------------------
try {
    $headers = @{ Authorization = "Bearer $AdminToken" }
    $res = Invoke-RestMethod -Uri "$BaseUrl/audit/logs" -Method Get -Headers $headers
    $logs = $res.logs
    $hasLoginFail = @($logs | Where-Object { $_.status -eq "LOGIN_FAIL" }).Count -gt 0
    $hasDenied = @($logs | Where-Object { $_.status -eq "DENIED" }).Count -gt 0
    $hasAllowed = @($logs | Where-Object { $_.status -eq "ALLOWED" }).Count -gt 0
    $allAudited = $hasLoginFail -and $hasDenied -and $hasAllowed
    Report-Step -Title "T8: Admin tra cuu Audit Log (GET /audit/logs)" -IsPassed $allAudited -Detail "Ghi day du vet LOGIN_FAIL, DENIED, ALLOWED"
} catch {
    Report-Step -Title "T8: Admin tra cuu Audit Log" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T9: Kiem tra tinh toan ven chuoi bam SHA-256
# ------------------------------------------------------------------------------
try {
    $headers = @{ Authorization = "Bearer $AdminToken" }
    $res = Invoke-RestMethod -Uri "$BaseUrl/audit/verify" -Method Post -Headers $headers
    $detailMsg = "Chuoi bam toan ven (" + $res.scanned_records + " ban ghi)"
    Report-Step -Title "T9: Xac thuc chuoi bam SHA-256 (POST /audit/verify)" -IsPassed $res.is_valid -Detail $detailMsg
} catch {
    Report-Step -Title "T9: Xac thuc chuoi bam SHA-256" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T10: Token sai chu ky bi tu choi 401
# ------------------------------------------------------------------------------
try {
    $badHeaders = @{ Authorization = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalid.signature" }
    Invoke-RestMethod -Uri "$BaseUrl/me" -Method Get -Headers $badHeaders
    Report-Step -Title "T10: Token sai chu ky" -IsPassed $false -Detail "Token gia mao khong bi chan"
} catch {
    $code = Get-HttpStatusCode $_
    Report-Step -Title "T10: Token gia mao bi tu choi" -IsPassed ($code -eq 401) -Detail "Tra ve dung HTTP 401 Unauthorized (actual: $code)"
}

# ------------------------------------------------------------------------------
# T11: Nang cao A - Two-Factor Authentication (TOTP 2FA)
# ------------------------------------------------------------------------------
try {
    # 11.1 Setup TOTP de lay secret
    $headers = @{ Authorization = "Bearer $ViewerToken" }
    $setupRes = Invoke-RestMethod -Uri "$BaseUrl/auth/totp/setup" -Method Post -Headers $headers
    $totpSecret = $setupRes.secret

    # 11.2 Sinh ma OTP qua python venv
    $pyExec = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
    $otpCode = (& $pyExec -c "import pyotp; print(pyotp.TOTP('$totpSecret').now())").Trim()

    # 11.3 Kich hoat 2FA voi ma OTP
    $verifyBody = @{ code = $otpCode } | ConvertTo-Json
    $verifyRes = Invoke-RestMethod -Uri "$BaseUrl/auth/totp/verify" -Method Post -Headers $headers -Body $verifyBody -ContentType "application/json"

    # 11.4 Login khi chua nhap OTP -> bi chan HTTP 401
    $loginNoOtpBlocked = $false
    try {
        $bodyNoOtp = @{ username = "viewer"; password = "viewer123" } | ConvertTo-Json
        Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyNoOtp -ContentType "application/json"
    } catch {
        if ((Get-HttpStatusCode $_) -eq 401) { $loginNoOtpBlocked = $true }
    }

    # 11.5 Login voi OTP sai -> bi chan HTTP 401
    $freshOtp = (& $pyExec -c "import pyotp; print(pyotp.TOTP('$totpSecret').now())").Trim()
    $wrongOtp = if ($freshOtp -eq "000000") { "999999" } else { "000000" }
    $loginWrongOtpBlocked = $false
    try {
        $bodyWrongOtp = @{ username = "viewer"; password = "viewer123"; otp = $wrongOtp } | ConvertTo-Json
        Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyWrongOtp -ContentType "application/json"
    } catch {
        if ((Get-HttpStatusCode $_) -eq 401) { $loginWrongOtpBlocked = $true }
    }

    # 11.6 Login kem OTP hop le -> thanh cong HTTP 200 (dong thoi reset bo dem loi)
    $bodyWithOtp = @{ username = "viewer"; password = "viewer123"; otp = $freshOtp } | ConvertTo-Json
    $loginOtpRes = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyWithOtp -ContentType "application/json"
    $loginOtpOk = ($null -ne $loginOtpRes.access_token)

    # 11.7 Tat 2FA de hoan tra trang thai ban dau
    $disableBody = @{ password = "viewer123" } | ConvertTo-Json
    Invoke-RestMethod -Uri "$BaseUrl/auth/totp/disable" -Method Post -Headers $headers -Body $disableBody -ContentType "application/json" | Out-Null

    $t11Passed = ($verifyRes.status -eq "ok") -and $loginNoOtpBlocked -and $loginWrongOtpBlocked -and $loginOtpOk
    Report-Step -Title "T11: TOTP 2FA (Setup, Verify, thieu/sai/dung OTP, Disable)" -IsPassed $t11Passed -Detail "Chan thieu/sai OTP (401), chap nhan dung OTP (200)"
} catch {
    Report-Step -Title "T11: TOTP 2FA" -IsPassed $false -Detail $_.Exception.Message
}

# ------------------------------------------------------------------------------
# T12: Nang cao B - Khoa tai khoan sau 5 lan sai mat khau (HTTP 423 Locked)
# ------------------------------------------------------------------------------
try {
    $lockTriggered = $false
    for ($i = 1; $i -le 5; $i++) {
        try {
            $failBody = @{ username = "operator"; password = "wrong_password_test" } | ConvertTo-Json
            Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $failBody -ContentType "application/json"
        } catch {
            if ((Get-HttpStatusCode $_) -eq 423) {
                $lockTriggered = $true
            }
        }
    }

    Report-Step -Title "T12: Khoa tai khoan khi sai >= 5 lan (HTTP 423 Locked)" -IsPassed $lockTriggered -Detail "Kich hoat thanh cong HTTP 423 Locked"
    Reset-ApiLockoutState -TargetMode $Mode -Url $BaseUrl
} catch {
    Report-Step -Title "T12: Khoa tai khoan" -IsPassed $false -Detail $_.Exception.Message
}

$summaryColor = if ($TotalFailed -eq 0) { "Green" } else { "Red" }
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "KET QUA DEMO: $TotalPassed PASSED / $($TotalPassed + $TotalFailed) TOTAL" -ForegroundColor $summaryColor
Write-Host "==================================================================" -ForegroundColor Cyan

if ($TotalFailed -gt 0) { exit 1 } else { exit 0 }
