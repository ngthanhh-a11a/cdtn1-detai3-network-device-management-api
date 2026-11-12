# ==============================================================================
# Script Demo Giua Ky: Kiem thu tu dong T1 - T10 qua REST API
# ==============================================================================

$BaseUrl = "http://localhost:8000"
$TotalPassed = 0
$TotalFailed = 0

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
Write-Host "  DEMO GIUA KY - DE TAI 3: API QUAN TRI THIET BI MANG AN TOAN" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# ------------------------------------------------------------------------------
# T1: Health check
# ------------------------------------------------------------------------------
try {
    $res = Invoke-RestMethod -Uri "$BaseUrl/health" -Method Get
    Report-Step -Title "T1: Health Check (GET /health)" -IsPassed ($res.status -eq "ok") -Detail "Status: $($res.status)"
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
    $body = @{ username = "viewer_user"; password = "viewer123" } | ConvertTo-Json
    $res = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $body -ContentType "application/json"
    $ViewerToken = $res.access_token
    Report-Step -Title "T2.1: Login dung Viewer" -IsPassed ($ViewerToken.Length -gt 20) -Detail "Nhan access_token thanh cong"
} catch {
    Report-Step -Title "T2.1: Login dung Viewer" -IsPassed $false -Detail $_.Exception.Message
}

# 2.2 Login dung (Operator & Admin)
try {
    $bodyOp = @{ username = "operator_user"; password = "operator123" } | ConvertTo-Json
    $resOp = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyOp -ContentType "application/json"
    $OperatorToken = $resOp.access_token

    $bodyAdmin = @{ username = "admin_user"; password = "admin123" } | ConvertTo-Json
    $resAdmin = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $bodyAdmin -ContentType "application/json"
    $AdminToken = $resAdmin.access_token
    $bothTokens = ($null -ne $OperatorToken) -and ($null -ne $AdminToken)
    Report-Step -Title "T2.2: Login Operator & Admin" -IsPassed $bothTokens -Detail "Nhan du token cho ca 3 vai tro"
} catch {
    Report-Step -Title "T2.2: Login Operator & Admin" -IsPassed $false -Detail $_.Exception.Message
}

# 2.3 Login sai mat khau
try {
    $body = @{ username = "viewer_user"; password = "wrong_password" } | ConvertTo-Json
    Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $body -ContentType "application/json"
    Report-Step -Title "T2.3: Login sai mat khau" -IsPassed $false -Detail "API khong chan mat khau sai"
} catch {
    $code = $_.Exception.Response.StatusCode.value__
    Report-Step -Title "T2.3: Login sai mat khau bi tu choi" -IsPassed ($code -eq 401) -Detail "Tra ve dung HTTP 401 Unauthorized"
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
    $code = $_.Exception.Response.StatusCode.value__
    Report-Step -Title "T4: Viewer chay 'show running-config' bi chan" -IsPassed ($code -eq 403) -Detail "Tra ve dung HTTP 403 Forbidden"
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
        if ($_.Exception.Response.StatusCode.value__ -eq 422) {
            $injectionBlockedCount++
        }
    }
}
$allInjectionsBlocked = ($injectionBlockedCount -eq $injectionPayloads.Count)
Report-Step -Title "T5: Chong Command Injection (5 payloads)" -IsPassed $allInjectionsBlocked -Detail "Chan 100% payload nguy hiem bang HTTP 422"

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
# T10: Token sai chu ky hoac het han bi tu choi 401
# ------------------------------------------------------------------------------
try {
    $badHeaders = @{ Authorization = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalid.signature" }
    Invoke-RestMethod -Uri "$BaseUrl/me" -Method Get -Headers $badHeaders
    Report-Step -Title "T10: Token sai chu ky" -IsPassed $false -Detail "Token gia mao khong bi chan"
} catch {
    $code = $_.Exception.Response.StatusCode.value__
    Report-Step -Title "T10: Token gia mao bi tu choi" -IsPassed ($code -eq 401) -Detail "Tra ve dung HTTP 401 Unauthorized"
}

$summaryColor = if ($TotalFailed -eq 0) { "Green" } else { "Red" }
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "KET QUA DEMO: $TotalPassed PASSED / $($TotalPassed + $TotalFailed) TOTAL" -ForegroundColor $summaryColor
Write-Host "==================================================================" -ForegroundColor Cyan

if ($TotalFailed -gt 0) { exit 1 } else { exit 0 }
