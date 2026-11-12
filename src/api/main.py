"""FastAPI application for Secure Network Device Management with append-only accounting."""

import asyncio
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Request, Query, status
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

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
)
from src.api.database import init_db
from src.api.auth import (
    get_user_by_username,
    verify_password,
    create_access_token,
    get_current_user,
)
from src.api.rbac import Role, get_allowed_commands_for_role
from src.api.whitelist import validate_and_resolve_command
from src.api.device import execute_device_command
from src.api.audit import record_audit, query_audit_logs, verify_hash_chain
from scripts.seed_users import seed_users


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle event to initialize SQLite tables, triggers and seed users."""
    init_db()
    seed_users()
    yield


app = FastAPI(
    title="Secure Network Device Management API",
    description="Role-based Cisco IOS device management API with command whitelisting and append-only audit logging.",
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


def get_client_ip(request: Request) -> str:
    """Extract client source IP safely."""
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


@app.get("/health", response_model=HealthResponse, tags=["General"])
def health_check():
    """Service health check endpoint."""
    return HealthResponse(status="ok")


@app.post("/auth/login", response_model=TokenResponse, tags=["Authentication"])
def login(login_req: LoginRequest, request: Request):
    """Authenticate with username and password to obtain a JWT bearer token."""
    client_ip = get_client_ip(request)
    user = get_user_by_username(login_req.username)

    if not user or not verify_password(login_req.password, user["password_hash"]):
        record_audit(
            username=login_req.username,
            role="anonymous",
            source_ip=client_ip,
            status="LOGIN_FAIL",
            command="POST /auth/login",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Success: record LOGIN_OK audit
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
            command=cmd_req.command,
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
            detail="Only administrators are authorized to verify audit log integrity.",
        )

    is_valid, message, count = verify_hash_chain()
    return VerifyChainResponse(
        is_valid=is_valid,
        scanned_records=count,
        message=message,
    )
