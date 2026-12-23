"""Pytest suite covering Advanced Security features: T11 (TOTP 2FA) and T12 (Account Lockout & Rate Limit)."""

from datetime import datetime, timedelta, timezone
import pyotp
import pytest

from src.api.config import settings
from src.api.database import get_db_connection
from src.api.rate_limiter import limiter


def get_token_for(client, username, password, otp=None):
    payload = {"username": username, "password": password}
    if otp:
        payload["otp"] = otp
    resp = client.post("/auth/login", json=payload)
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_t11_totp_setup_verify_and_login_flow(client):
    """T11: Complete TOTP flow - setup, verify, login with/without OTP, and disable."""
    # 1. Login with viewer
    token = get_token_for(client, "viewer", "viewer123")
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Setup TOTP: obtain secret and URI
    setup_resp = client.post("/auth/totp/setup", headers=headers)
    assert setup_resp.status_code == 200
    setup_data = setup_resp.json()
    assert "secret" in setup_data
    assert "otpauth://" in setup_data["provisioning_uri"]
    secret = setup_data["secret"]

    # 3. Verify with invalid code -> 400 Bad Request
    invalid_verify = client.post(
        "/auth/totp/verify",
        headers=headers,
        json={"code": "000000"},
    )
    assert invalid_verify.status_code == 400

    # 4. Verify with valid TOTP code -> 200 OK
    valid_code = pyotp.TOTP(secret).now()
    verify_resp = client.post(
        "/auth/totp/verify",
        headers=headers,
        json={"code": valid_code},
    )
    assert verify_resp.status_code == 200
    assert "thành công" in verify_resp.json()["detail"].lower()

    # 5. Login without OTP -> 401 Unauthorized
    resp_no_otp = client.post(
        "/auth/login",
        json={"username": "viewer", "password": "viewer123"},
    )
    assert resp_no_otp.status_code == 401
    assert "Tên đăng nhập, mật khẩu hoặc mã xác thực không chính xác" in resp_no_otp.json()["detail"]

    # 6. Login with wrong OTP -> 401 Unauthorized
    resp_wrong_otp = client.post(
        "/auth/login",
        json={"username": "viewer", "password": "viewer123", "otp": "999999"},
    )
    assert resp_wrong_otp.status_code == 401
    assert "Tên đăng nhập, mật khẩu hoặc mã xác thực không chính xác" in resp_wrong_otp.json()["detail"]

    # 7. Login with valid OTP -> 200 OK
    fresh_code = pyotp.TOTP(secret).now()
    resp_valid_otp = client.post(
        "/auth/login",
        json={"username": "viewer", "password": "viewer123", "otp": fresh_code},
    )
    assert resp_valid_otp.status_code == 200
    assert "access_token" in resp_valid_otp.json()
    new_token = resp_valid_otp.json()["access_token"]
    new_headers = {"Authorization": f"Bearer {new_token}"}

    # 8. Disable TOTP with invalid password -> 401
    fail_disable = client.post(
        "/auth/totp/disable",
        headers=new_headers,
        json={"password": "wrongpassword"},
    )
    assert fail_disable.status_code == 401

    # 9. Disable TOTP with correct password -> 200 OK
    ok_disable = client.post(
        "/auth/totp/disable",
        headers=new_headers,
        json={"password": "viewer123"},
    )
    assert ok_disable.status_code == 200

    # 10. Login again without OTP -> 200 OK
    resp_after_disable = client.post(
        "/auth/login",
        json={"username": "viewer", "password": "viewer123"},
    )
    assert resp_after_disable.status_code == 200


def test_t12_account_lockout_after_five_failed_logins(client):
    """T12: Account is locked (HTTP 423) after 5 consecutive failed logins."""
    username = "operator"

    # Reset any previous attempts
    conn = get_db_connection()
    conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE username = ?;", (username,))
    conn.commit()
    conn.close()

    # Attempts 1 to 4: returns 401
    for i in range(1, 5):
        resp = client.post("/auth/login", json={"username": username, "password": "wrongpassword"})
        assert resp.status_code == 401, f"Attempt {i} expected 401, got {resp.status_code}"

    # Attempt 5: triggers 423 Locked
    resp_fifth = client.post("/auth/login", json={"username": username, "password": "wrongpassword"})
    assert resp_fifth.status_code == 423
    assert "khóa" in resp_fifth.json()["detail"].lower()

    # Attempt 6 with CORRECT password: still rejected with 423 Locked
    resp_correct_pw_while_locked = client.post(
        "/auth/login",
        json={"username": username, "password": "operator123"},
    )
    assert resp_correct_pw_while_locked.status_code == 423
    assert "khóa" in resp_correct_pw_while_locked.json()["detail"].lower()

    # Verify audit log recorded the lockout
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM audit_log WHERE username = ? AND command LIKE '%ACCOUNT_LOCKED%';",
        (username,),
    )
    locked_log = cursor.fetchone()
    assert locked_log is not None
    conn.close()

    # Simulate lockout duration passing (set locked_until in the past)
    past_time = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    conn = get_db_connection()
    conn.execute("UPDATE users SET locked_until = ? WHERE username = ?;", (past_time, username))
    conn.commit()
    conn.close()

    # Clear IP lockout to specifically verify account-level unlock
    limiter.reset_ip_failures("testclient")

    # Login with correct password now succeeds
    resp_unlocked = client.post(
        "/auth/login",
        json={"username": username, "password": "operator123"},
    )
    assert resp_unlocked.status_code == 200
    assert "access_token" in resp_unlocked.json()


def test_t12_login_rate_limiting_exceeded(client, monkeypatch):
    """T12: Exceeding login rate limit per IP triggers HTTP 429 Too Many Requests."""
    monkeypatch.setattr(settings, "RATE_LIMIT_LOGIN", 3)
    limiter.reset()

    # 3 attempts should be accepted
    for _ in range(3):
        resp = client.post("/auth/login", json={"username": "admin", "password": "wrongpassword"})
        assert resp.status_code in (401, 200)

    # 4th attempt should exceed the limit -> 429
    resp_exceeded = client.post("/auth/login", json={"username": "admin", "password": "wrongpassword"})
    assert resp_exceeded.status_code == 429
    assert "tần suất" in resp_exceeded.json()["detail"].lower()
    assert "Retry-After" in resp_exceeded.headers


def test_t12_global_rate_limiting_middleware(client, monkeypatch):
    """T12: Global rate limit middleware blocks excessive requests with HTTP 429."""
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    # Set tight global limit and reset counters
    monkeypatch.setattr(settings, "RATE_LIMIT_GLOBAL", 4)
    limiter.reset()

    # 4 calls to /me succeed
    for _ in range(4):
        resp = client.get("/me", headers=headers)
        assert resp.status_code == 200

    # 5th call exceeds global rate limit
    resp_exceeded = client.get("/me", headers=headers)
    assert resp_exceeded.status_code == 429
    assert "tần suất" in resp_exceeded.json()["detail"].lower()
    assert "Retry-After" in resp_exceeded.headers


def test_totp_setup_refused_while_2fa_enabled(client):
    """A stolen JWT alone must not be able to switch 2FA off through setup."""
    token = get_token_for(client, "viewer", "viewer123")
    headers = {"Authorization": f"Bearer {token}"}
    secret = client.post("/auth/totp/setup", headers=headers).json()["secret"]
    try:
        code = pyotp.TOTP(secret).now()
        assert client.post("/auth/totp/verify", headers=headers, json={"code": code}).status_code == 200

        resp = client.post("/auth/totp/setup", headers=headers)
        assert resp.status_code == 409
        assert "secret" not in resp.json()

        # 2FA stays on with the original secret
        cred = {"username": "viewer", "password": "viewer123"}
        assert client.post("/auth/login", json=cred).status_code == 401
        cred["otp"] = pyotp.TOTP(secret).now()
        assert client.post("/auth/login", json=cred).status_code == 200
    finally:
        client.post("/auth/totp/disable", headers=headers, json={"password": "viewer123"})
