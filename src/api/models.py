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
    command: str = Field(..., min_length=1, max_length=64)


class CommandResponse(BaseModel):
    device_id: str
    command: str
    output: str


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"
