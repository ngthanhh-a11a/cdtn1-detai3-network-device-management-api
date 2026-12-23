"""Pydantic models for API request and response validation."""

from typing import Optional, List
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=100)
    otp: Optional[str] = Field(None, max_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    username: str
    role: str


class AllowedCommandsResponse(BaseModel):
    role: str
    allowed_commands: List[str]


class CommandRequest(BaseModel):
    # Length is checked by validate_and_resolve_command, so that rejected
    # commands reach the handler and are written to the audit log.
    command: str


class CommandResponse(BaseModel):
    device_id: str
    command: str
    output: str


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"


class AuditLogEntry(BaseModel):
    id: int
    ts_utc: str
    username: str
    role: str
    source_ip: str
    device_id: Optional[str] = None
    command: Optional[str] = None
    status: str
    device_output: Optional[str] = None
    prev_hash: str
    hash: str


class AuditLogsResponse(BaseModel):
    total: int
    logs: List[AuditLogEntry]


class VerifyChainResponse(BaseModel):
    is_valid: bool
    scanned_records: int
    message: str


class TotpSetupResponse(BaseModel):
    secret: str
    provisioning_uri: str
    instructions: str


class TotpVerifyRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6)


class TotpDisableRequest(BaseModel):
    password: str = Field(..., min_length=1)


class StatusMessageResponse(BaseModel):
    status: str
    detail: str
