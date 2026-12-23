"""Authentication, user management from SQLite, and JWT token handling."""

from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, Tuple
import bcrypt
import jwt
import pyotp
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from src.api.config import settings
from src.api.database import get_db_connection, init_db
from src.api.rbac import Role

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    """Retrieve user record from SQLite users table."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?;", (username,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None
    return dict(row)


def is_account_locked(user: Dict[str, Any]) -> bool:
    """Check if the user account is currently locked due to failed attempts."""
    locked_until_str = user.get("locked_until")
    if not locked_until_str:
        return False

    try:
        locked_until_dt = datetime.fromisoformat(locked_until_str)
        if datetime.now(timezone.utc) < locked_until_dt:
            return True
        else:
            # Lockout expired, automatically reset
            reset_failed_logins(user["username"])
            return False
    except Exception:
        return False


def record_failed_login(username: str) -> Dict[str, Any]:
    """Increment failed login counter and lock account if threshold reached."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT failed_logins FROM users WHERE username = ?;", (username,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return {"locked": False, "failed_count": 0}

    new_count = (row["failed_logins"] or 0) + 1
    locked = False
    locked_until = None

    if new_count >= settings.LOCKOUT_MAX_ATTEMPTS:
        locked = True
        lock_dt = datetime.now(timezone.utc) + timedelta(minutes=settings.LOCKOUT_DURATION_MINUTES)
        locked_until = lock_dt.isoformat()
        cursor.execute(
            "UPDATE users SET failed_logins = ?, locked_until = ? WHERE username = ?;",
            (new_count, locked_until, username),
        )
    else:
        cursor.execute(
            "UPDATE users SET failed_logins = ? WHERE username = ?;",
            (new_count, username),
        )

    conn.commit()
    conn.close()
    return {"locked": locked, "failed_count": new_count, "locked_until": locked_until}


def reset_failed_logins(username: str) -> None:
    """Reset failed login count and clear lockout timestamp."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET failed_logins = 0, locked_until = NULL WHERE username = ?;",
        (username,),
    )
    conn.commit()
    conn.close()


def setup_user_totp(username: str) -> Optional[Tuple[str, str]]:
    """Generate a new TOTP secret and provisioning URI (unconfirmed state).

    Returns None and changes nothing if 2FA is already enabled.
    """
    secret = pyotp.random_base32()
    uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=username,
        issuer_name="NetMgmtSecureAPI",
    )
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET totp_secret = ? "
        "WHERE username = ? AND COALESCE(is_totp_enabled, 0) = 0;",
        (secret, username),
    )
    updated = cursor.rowcount
    conn.commit()
    conn.close()
    if not updated:
        return None
    return secret, uri


def verify_and_enable_totp(username: str, code: str) -> bool:
    """Verify TOTP token against secret and activate 2FA for the account."""
    user = get_user_by_username(username)
    if not user or not user.get("totp_secret"):
        return False

    totp = pyotp.TOTP(user["totp_secret"])
    if totp.verify(code.strip(), valid_window=1):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET is_totp_enabled = 1 WHERE username = ?;",
            (username,),
        )
        conn.commit()
        conn.close()
        return True
    return False


def disable_user_totp(username: str) -> None:
    """Disable 2FA and remove TOTP secret for the user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET totp_secret = NULL, is_totp_enabled = 0 WHERE username = ?;",
        (username,),
    )
    conn.commit()
    conn.close()


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Creates a signed JWT access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": now})
    return jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    """Decodes and verifies a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn (Token expired).",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Mã xác thực JWT không hợp lệ hoặc đã bị giả mạo.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    """FastAPI dependency to extract and authenticate current user from Bearer token."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu chưa được đính kèm token xác thực.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    username = payload.get("sub")
    role_str = payload.get("role")

    if not username or not role_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nội dung payload của token không hợp lệ.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = get_user_by_username(username)
    if not user or not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tài khoản người dùng đã bị vô hiệu hóa hoặc không tồn tại.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        role = Role(role_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vai trò trong token không hợp lệ.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"username": username, "role": role, "user_id": user["id"]}
