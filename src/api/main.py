"""FastAPI application for Secure Network Device Management with append-only accounting."""

import asyncio
from typing import Optional
import pyotp
from fastapi import FastAPI, Depends, HTTPException, Request, Query, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from src.api.config import settings
from src.api.models import (
    LoginRequest,
    TokenResponse,
    UserResponse,
    AllowedCommandsResponse,
    CommandRequest,
    CommandResponse,
    HealthResponse,
    AuditLogsResponse,
    VerifyChainResponse,
    TotpSetupResponse,
    TotpVerifyRequest,
    TotpDisableRequest,
    StatusMessageResponse,
)
from src.api.database import init_db
from src.api.auth import (
    get_user_by_username,
    verify_password,
    create_access_token,
    get_current_user,
    is_account_locked,
    record_failed_login,
    reset_failed_logins,
    setup_user_totp,
    verify_and_enable_totp,
    disable_user_totp,
)
from src.api.rbac import Role, get_allowed_commands_for_role
from src.api.whitelist import validate_and_resolve_command
from src.api.device import execute_device_command
from src.api.audit import record_audit, query_audit_logs, verify_hash_chain
from src.api.rate_limiter import limiter
from scripts.seed_users import seed_users


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle event to initialize SQLite tables, triggers and seed users."""
    init_db()
    seed_users()
    yield


app = FastAPI(
    title="Hệ Thống API Quản Trị Thiết Bị Mạng An Toàn",
    description="API quản trị thiết bị Cisco IOS an toàn: Xác thực đa yếu tố (TOTP 2FA), phân quyền theo vai trò (JEA), chống Command Injection và kiểm toán chuỗi băm SHA-256.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def global_rate_limit_middleware(request: Request, call_next):
    """Enforce global IP request rate limit across API endpoints."""
    client_ip = get_client_ip(request)
    if request.url.path not in ("/health", "/docs", "/openapi.json", "/redoc"):
        try:
            limiter.check_rate_limit(
                f"global:{client_ip}",
                limit=settings.RATE_LIMIT_GLOBAL,
                window_seconds=60,
            )
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=exc.headers or {},
            )
    response = await call_next(request)
    return response


def get_client_ip(request: Request) -> str:
    """Extract client source IP safely."""
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


MAX_AUDIT_COMMAND_LENGTH = 256


def command_for_audit(raw_command: str) -> str:
    """Bound the size of a rejected, untrusted command before storing it."""
    if len(raw_command) <= MAX_AUDIT_COMMAND_LENGTH:
        return raw_command
    return f"{raw_command[:MAX_AUDIT_COMMAND_LENGTH]}...[truncated, original length {len(raw_command)}]"


@app.exception_handler(RequestValidationError)
def validation_error_handler(request: Request, exc: RequestValidationError):
    """Return 422 without echoing the input, and audit rejected login bodies.

    FastAPI's default handler copies the input into the response, which raises
    (HTTP 500) when the input holds a lone surrogate.
    """
    if request.url.path == "/auth/login":
        body = exc.body if isinstance(exc.body, dict) else {}
        username = body.get("username")
        if not isinstance(username, str) or not username:
            username = "(invalid)"
        record_audit(
            username=username[:50],
            role="anonymous",
            source_ip=get_client_ip(request),
            status="LOGIN_FAIL",
            command="POST /auth/login (INVALID_INPUT)",
        )
    errors = [{key: err[key] for key in ("type", "loc", "msg")} for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/health", response_model=HealthResponse, tags=["General"])
def health_check():
    """Service health check endpoint."""
    return HealthResponse(status="ok")


@app.post("/auth/login", response_model=TokenResponse, tags=["Authentication"])
def login(login_req: LoginRequest, request: Request):
    """Authenticate with username, password, and optional TOTP code to obtain a JWT token."""
    client_ip = get_client_ip(request)

    # 1. Enforce login rate limit per client IP
    limiter.check_rate_limit(
        f"login:{client_ip}",
        limit=settings.RATE_LIMIT_LOGIN,
        window_seconds=60,
    )

    # 2. Enforce IP-level lockout after repeated failures
    limiter.check_ip_lockout(client_ip)

    # 3. Retrieve user record
    user = get_user_by_username(login_req.username)

    if not user:
        limiter.record_ip_failure(client_ip)
        record_audit(
            username=login_req.username,
            role="anonymous",
            source_ip=client_ip,
            status="LOGIN_FAIL",
            command="POST /auth/login",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 4. Check account lockout status
    if is_account_locked(user):
        record_audit(
            username=user["username"],
            role=user["role"],
            source_ip=client_ip,
            status="LOGIN_FAIL",
            command="POST /auth/login (ACCOUNT_LOCKED)",
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Tài khoản đã bị tạm khóa do nhập sai quá nhiều lần. Vui lòng thử lại sau 15 phút.",
        )

    # 5. Verify password
    if not verify_password(login_req.password, user["password_hash"]):
        limiter.record_ip_failure(client_ip)
        lock_status = record_failed_login(user["username"])
        if lock_status["locked"]:
            record_audit(
                username=user["username"],
                role=user["role"],
                source_ip=client_ip,
                status="LOGIN_FAIL",
                command="POST /auth/login (ACCOUNT_LOCKED)",
            )
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Tài khoản đã bị tạm khóa do nhập sai quá 5 lần liên tiếp. Vui lòng thử lại sau 15 phút.",
            )
        else:
            record_audit(
                username=user["username"],
                role=user["role"],
                source_ip=client_ip,
                status="LOGIN_FAIL",
                command="POST /auth/login",
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # 6. Verify 2FA / TOTP if user enabled it
    if user.get("is_totp_enabled") == 1 and user.get("totp_secret"):
        otp_code = (login_req.otp or "").strip()
        totp_valid = False
        if otp_code:
            try:
                totp = pyotp.TOTP(user["totp_secret"])
                totp_valid = totp.verify(otp_code, valid_window=1)
            except Exception:
                totp_valid = False

        if not totp_valid:
            limiter.record_ip_failure(client_ip)
            lock_status = record_failed_login(user["username"])
            if lock_status["locked"]:
                record_audit(
                    username=user["username"],
                    role=user["role"],
                    source_ip=client_ip,
                    status="LOGIN_FAIL",
                    command="POST /auth/login (ACCOUNT_LOCKED)",
                )
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Tài khoản đã bị tạm khóa do nhập sai quá 5 lần liên tiếp. Vui lòng thử lại sau 15 phút.",
                )
            else:
                record_audit(
                    username=user["username"],
                    role=user["role"],
                    source_ip=client_ip,
                    status="LOGIN_FAIL",
                    command="POST /auth/login (INVALID_OTP)",
                )
                # Confidential message: do not reveal whether 2FA is configured
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Tên đăng nhập, mật khẩu hoặc mã xác thực không chính xác.",
                    headers={"WWW-Authenticate": "Bearer"},
                )

    # 7. Successful login: reset failed counters and return JWT token
    reset_failed_logins(user["username"])
    limiter.reset_ip_failures(client_ip)

    record_audit(
        username=user["username"],
        role=user["role"],
        source_ip=client_ip,
        status="LOGIN_OK",
        command="POST /auth/login",
    )

    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]}
    )
    return TokenResponse(access_token=access_token)


@app.post("/auth/totp/setup", response_model=TotpSetupResponse, tags=["Authentication"])
def setup_totp(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Generate a new TOTP secret and provisioning URI for 2FA onboarding."""
    client_ip = get_client_ip(request)
    result = setup_user_totp(current_user["username"])

    if result is None:
        record_audit(
            username=current_user["username"],
            role=current_user["role"].value,
            source_ip=client_ip,
            status="DENIED",
            command="POST /auth/totp/setup (ALREADY_ENABLED)",
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Xác thực 2 bước đang bật. Vui lòng tắt bằng mật khẩu (POST /auth/totp/disable) trước khi thiết lập lại.",
        )
    secret, uri = result

    record_audit(
        username=current_user["username"],
        role=current_user["role"].value,
        source_ip=client_ip,
        status="ALLOWED",
        command="POST /auth/totp/setup",
    )

    return TotpSetupResponse(
        secret=secret,
        provisioning_uri=uri,
        instructions="Quét mã QR hoặc nhập khóa bí mật vào ứng dụng Authenticator, sau đó gửi mã 6 chữ số tới endpoint POST /auth/totp/verify để kích hoạt.",
    )


@app.post("/auth/totp/verify", response_model=StatusMessageResponse, tags=["Authentication"])
def verify_totp(
    body: TotpVerifyRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Verify an initial 6-digit code to activate 2FA for the authenticated user."""
    client_ip = get_client_ip(request)
    success = verify_and_enable_totp(current_user["username"], body.code)

    if not success:
        record_audit(
            username=current_user["username"],
            role=current_user["role"].value,
            source_ip=client_ip,
            status="DENIED",
            command="POST /auth/totp/verify (INVALID_CODE)",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mã xác thực 2FA không hợp lệ. Vui lòng kiểm tra lại mã 6 chữ số trên ứng dụng Authenticator.",
        )

    record_audit(
        username=current_user["username"],
        role=current_user["role"].value,
        source_ip=client_ip,
        status="ALLOWED",
        command="POST /auth/totp/verify (ENABLED)",
    )
    return StatusMessageResponse(
        status="ok",
        detail="Kích hoạt xác thực 2 bước (TOTP 2FA) thành công.",
    )


@app.post("/auth/totp/disable", response_model=StatusMessageResponse, tags=["Authentication"])
def disable_totp(
    body: TotpDisableRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Disable 2FA for authenticated user upon validating current password."""
    client_ip = get_client_ip(request)
    user = get_user_by_username(current_user["username"])

    if not user or not verify_password(body.password, user["password_hash"]):
        record_audit(
            username=current_user["username"],
            role=current_user["role"].value,
            source_ip=client_ip,
            status="DENIED",
            command="POST /auth/totp/disable (INVALID_PASSWORD)",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Mật khẩu xác nhận không chính xác.",
        )

    disable_user_totp(current_user["username"])
    record_audit(
        username=current_user["username"],
        role=current_user["role"].value,
        source_ip=client_ip,
        status="ALLOWED",
        command="POST /auth/totp/disable",
    )
    return StatusMessageResponse(
        status="ok",
        detail="Đã tắt xác thực 2 bước (TOTP 2FA) thành công.",
    )


@app.get("/me", response_model=UserResponse, tags=["User"])
def get_user_profile(current_user: dict = Depends(get_current_user)):
    """Retrieve profile and role information for currently authenticated user."""
    return UserResponse(
        username=current_user["username"],
        role=current_user["role"].value,
    )


@app.get("/commands/allowed", response_model=AllowedCommandsResponse, tags=["Commands"])
def get_allowed_commands(current_user: dict = Depends(get_current_user)):
    """Retrieve list of authorized commands according to caller's role."""
    role = current_user["role"]
    allowed = get_allowed_commands_for_role(role)
    return AllowedCommandsResponse(role=role.value, allowed_commands=allowed)


@app.post(
    "/devices/{device_id}/commands",
    response_model=CommandResponse,
    tags=["Device Management"],
)
async def run_device_command(
    device_id: str,
    cmd_req: CommandRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Execute whitelisted command on network device using role-mapped SSH credentials.

    Non-blocking execution via asyncio.to_thread with comprehensive audit trail.
    """
    username = current_user["username"]
    role = current_user["role"]
    client_ip = get_client_ip(request)

    # 1. Whitelist validation & Command Injection check
    try:
        canonical_command = validate_and_resolve_command(cmd_req.command, role)
    except HTTPException as e:
        record_audit(
            username=username,
            role=role.value,
            source_ip=client_ip,
            device_id=device_id,
            command=command_for_audit(cmd_req.command),
            status="DENIED",
        )
        raise e

    # 2. Asynchronous execution via Netmiko in worker thread (non-blocking)
    try:
        output = await asyncio.to_thread(
            execute_device_command, device_id, canonical_command, role
        )
    except HTTPException as e:
        record_audit(
            username=username,
            role=role.value,
            source_ip=client_ip,
            device_id=device_id,
            command=canonical_command,
            status="DENIED" if e.status_code == 404 else "ERROR",
            device_output=e.detail,
        )
        raise e

    # 3. Success: record audit log with status ALLOWED
    record_audit(
        username=username,
        role=role.value,
        source_ip=client_ip,
        device_id=device_id,
        command=canonical_command,
        status="ALLOWED",
        device_output=output,
    )

    return CommandResponse(
        device_id=device_id,
        command=canonical_command,
        output=output,
    )


@app.get("/audit/logs", response_model=AuditLogsResponse, tags=["Audit & Accounting"])
def get_audit_logs(
    username: Optional[str] = Query(None, description="Filter by username (Admin only)"),
    status: Optional[str] = Query(None, description="Filter by status (ALLOWED, DENIED, etc.)"),
    start_time: Optional[str] = Query(None, description="Filter start time ISO string"),
    end_time: Optional[str] = Query(None, description="Filter end time ISO string"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    """Retrieve audit logs.

    Admin role can view all logs or filter by user.
    Non-admin roles can ONLY query their own logs.
    """
    caller_role = current_user["role"]
    caller_username = current_user["username"]

    # Role-based restriction: Non-admin can only see their own logs
    if caller_role != Role.ADMIN:
        effective_username = caller_username
    else:
        effective_username = username

    logs = query_audit_logs(
        filter_username=effective_username,
        filter_status=status,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        offset=offset,
    )

    return AuditLogsResponse(total=len(logs), logs=logs)


@app.post("/audit/verify", response_model=VerifyChainResponse, tags=["Audit & Accounting"])
def verify_audit_chain(current_user: dict = Depends(get_current_user)):
    """Verifies cryptographic integrity of the entire audit log hash chain."""
    if current_user["role"] != Role.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ Quản trị viên (Admin) mới có quyền xác thực tính toàn vẹn của nhật ký kiểm toán.",
        )

    is_valid, message, count = verify_hash_chain()
    return VerifyChainResponse(
        is_valid=is_valid,
        scanned_records=count,
        message=message,
    )
