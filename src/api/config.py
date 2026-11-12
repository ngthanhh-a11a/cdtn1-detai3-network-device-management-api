"""Application configuration using Pydantic Settings."""

import os
from typing import Dict, Any
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"

    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    JWT_SECRET: str = "default-insecure-jwt-key-dev-only"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    DATABASE_URL: str = "sqlite:///./audit.db"

    # Default device settings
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

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Enforce strict secret requirements in production environment."""
        if self.ENVIRONMENT.lower() == "production":
            if "default-insecure" in self.JWT_SECRET or len(self.JWT_SECRET) < 32:
                raise ValueError(
                    "Production requires a strong JWT_SECRET (>= 32 characters) provided via environment."
                )
        return self

    @property
    def registered_devices(self) -> Dict[str, Dict[str, Any]]:
        """Pre-registered device inventory to prevent arbitrary host connecting."""
        return {
            "r1": {
                "host": self.DEVICE_HOST,
                "port": self.DEVICE_PORT,
                "device_type": self.DEVICE_TYPE,
            },
            "1": {
                "host": self.DEVICE_HOST,
                "port": self.DEVICE_PORT,
                "device_type": self.DEVICE_TYPE,
            },
        }


settings = Settings()
