"""Application configuration using Pydantic Settings."""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    JWT_SECRET: str = "chuyende3-super-secret-jwt-key-2026-secure-random"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    DATABASE_URL: str = "sqlite:///./audit.db"

    # Default target device
    DEVICE_HOST: str = "127.0.0.1"
    DEVICE_PORT: int = 2222
    DEVICE_TYPE: str = "cisco_ios"

    # Device credentials mapped to API roles
    DEVICE_USER_VIEWER: str = "viewer"
    DEVICE_PASS_VIEWER: str = "viewer123"

    DEVICE_USER_OPERATOR: str = "operator"
    DEVICE_PASS_OPERATOR: str = "operator123"

    DEVICE_USER_ADMIN: str = "admin"
    DEVICE_PASS_ADMIN: str = "admin123"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
