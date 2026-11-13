"""In-memory rate limiting and IP lockout management."""

import time
from collections import defaultdict
from threading import Lock
from typing import Dict, List
from fastapi import HTTPException, status
from src.api.config import settings


class RateLimiter:
    """Thread-safe sliding-window rate limiter and IP lockout tracker."""

    def __init__(self):
        self._requests: Dict[str, List[float]] = defaultdict(list)
        self._ip_failed_logins: Dict[str, List[float]] = defaultdict(list)
        self._lock = Lock()

    def check_rate_limit(
        self,
        key: str,
        limit: int,
        window_seconds: int = 60,
    ) -> None:
        """Enforce request rate limit using sliding window algorithm."""
        if not settings.RATE_LIMIT_ENABLED:
            return

        now = time.time()
        with self._lock:
            # Purge timestamps outside the active time window
            timestamps = [t for t in self._requests[key] if now - t < window_seconds]
            if len(timestamps) >= limit:
                retry_after = max(1, int(window_seconds - (now - timestamps[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Vượt quá giới hạn tần suất truy cập. Tối đa {limit} yêu cầu trong {window_seconds}s.",
                    headers={"Retry-After": str(retry_after)},
                )
            timestamps.append(now)
            self._requests[key] = timestamps

    def check_ip_lockout(
        self,
        ip: str,
        max_failures: int = None,
        lock_window: int = None,
    ) -> None:
        """Check if an IP address is locked due to too many failed login attempts."""
        if not settings.RATE_LIMIT_ENABLED:
            return

        max_attempts = max_failures or settings.LOCKOUT_MAX_ATTEMPTS
        window_sec = (lock_window or settings.LOCKOUT_DURATION_MINUTES) * 60

        now = time.time()
        with self._lock:
            failures = [t for t in self._ip_failed_logins[ip] if now - t < window_sec]
            self._ip_failed_logins[ip] = failures
            if len(failures) >= max_attempts:
                retry_after = max(1, int(window_sec - (now - failures[0])))
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail=f"Phát hiện quá nhiều lần đăng nhập thất bại từ địa chỉ IP này. Đã tạm khóa tài khoản 15 phút.",
                    headers={"Retry-After": str(retry_after)},
                )

    def record_ip_failure(self, ip: str) -> None:
        """Record a failed login attempt for an IP address."""
        now = time.time()
        with self._lock:
            self._ip_failed_logins[ip].append(now)

    def reset_ip_failures(self, ip: str) -> None:
        """Reset failed login attempts for an IP address upon successful login."""
        with self._lock:
            if ip in self._ip_failed_logins:
                del self._ip_failed_logins[ip]

    def reset(self) -> None:
        """Reset all rate limit and lockout state (primarily for test fixtures)."""
        with self._lock:
            self._requests.clear()
            self._ip_failed_logins.clear()


limiter = RateLimiter()
