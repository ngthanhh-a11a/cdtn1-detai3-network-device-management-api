"""FastAPI application for Secure Network Device Management."""

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from src.api.models import (
    LoginRequest,
    TokenResponse,
    UserResponse,
    AllowedCommandsResponse,
    CommandRequest,
    CommandResponse,
    HealthResponse,
)
from src.api.auth import (
    USERS_DB,
    verify_password,
    create_access_token,
    get_current_user,
)
from src.api.rbac import get_allowed_commands_for_role
from src.api.whitelist import validate_and_resolve_command
from src.api.device import execute_device_command

app = FastAPI(
    title="Secure Network Device Management API",
    description="Role-based Cisco IOS device management API with command whitelisting and audit logging.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["General"])
def health_check():
    """Service health check endpoint."""
    return HealthResponse(status="ok")


@app.post("/auth/login", response_model=TokenResponse, tags=["Authentication"])
def login(request: LoginRequest):
    """Authenticate with username and password to obtain a JWT bearer token."""
    user = USERS_DB.get(request.username)
    if not user or not verify_password(request.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"].value}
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
def run_device_command(
    device_id: str,
    request: CommandRequest,
    current_user: dict = Depends(get_current_user),
):
    """Execute whitelisted command on network device using role-mapped SSH credentials."""
    role = current_user["role"]

    # 1. Strict whitelist validation & injection prevention
    canonical_command = validate_and_resolve_command(request.command, role)

    # 2. Execute via Netmiko with role privilege
    output = execute_device_command(device_id, canonical_command, role)

    return CommandResponse(
        device_id=device_id,
        command=canonical_command,
        output=output,
    )
