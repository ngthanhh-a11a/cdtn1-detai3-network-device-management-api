"""Pytest test suite covering Core API scenarios T1 to T7 and T10."""

from datetime import timedelta
import pytest
from src.api.audit import compute_row_hash, record_audit
from src.api.auth import create_access_token
from src.api.database import get_db_connection


def get_token_for(client, username, password):
    resp = client.post("/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_t1_health(client):
    """T1: Health endpoint returns 200 OK."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_t2_login(client):
    """T2: Login valid and invalid passwords."""
    # Valid login
    resp = client.post("/auth/login", json={"username": "viewer", "password": "viewer123"})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

    # Wrong password
    resp = client.post("/auth/login", json={"username": "viewer", "password": "wrongpassword"})
    assert resp.status_code == 401
    assert "Tên đăng nhập hoặc mật khẩu không chính xác" in resp.json()["detail"]

    # Nonexistent user
    resp = client.post("/auth/login", json={"username": "ghost_user", "password": "anypassword"})
    assert resp.status_code == 401


def test_me_and_allowed_commands(client):
    """Verify /me and /commands/allowed for each role."""
    # Viewer
    token_viewer = get_token_for(client, "viewer", "viewer123")
    headers_viewer = {"Authorization": f"Bearer {token_viewer}"}
    me_resp = client.get("/me", headers=headers_viewer)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "Viewer"

    allowed_resp = client.get("/commands/allowed", headers=headers_viewer)
    assert allowed_resp.status_code == 200
    assert allowed_resp.json()["allowed_commands"] == ["show ip interface brief", "show version"]

    # Operator
    token_op = get_token_for(client, "operator", "operator123")
    headers_op = {"Authorization": f"Bearer {token_op}"}
    allowed_resp = client.get("/commands/allowed", headers=headers_op)
    assert allowed_resp.status_code == 200
    assert "show ip route" in allowed_resp.json()["allowed_commands"]
    assert "show running-config" not in allowed_resp.json()["allowed_commands"]

    # Admin
    token_admin = get_token_for(client, "admin", "admin123")
    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    allowed_resp = client.get("/commands/allowed", headers=headers_admin)
    assert allowed_resp.status_code == 200
    assert "show running-config" in allowed_resp.json()["allowed_commands"]


def test_t3_viewer_show_version(client, fake_ios_server):
    """T3: Viewer runs 'show version' successfully."""
    token = get_token_for(client, "viewer", "viewer123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show version"},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["command"] == "show version"
    assert "Cisco IOS Software" in data["output"]


def test_t4_viewer_show_running_config_forbidden(client, fake_ios_server):
    """T4: Viewer running 'show running-config' is rejected with 403 Forbidden."""
    token = get_token_for(client, "viewer", "viewer123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show running-config"},
        headers=headers,
    )
    assert resp.status_code == 403
    assert "không được cấp quyền" in resp.json()["detail"].lower()


@pytest.mark.parametrize(
    "payload",
    [
        "show version; reload",
        "show version\nreload",
        "show version\rreload",
        "show version\x00reload",
        "show version | include x",
        "show version & ping 1.1.1.1",
        "show version `id`",
        "show version $VAR",
        "show version > /tmp/x",
        "show version < /tmp/x",
        "show version " + "a" * 60,  # exceeds length 64
    ],
)
def test_t5_command_injection_rejected(client, fake_ios_server, payload):
    """T5: Command injection payloads are rejected before reaching device."""
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": payload},
        headers=headers,
    )
    assert resp.status_code == 422


def test_t5_unrecognized_command_rejected(client, fake_ios_server):
    """T5: Non-whitelisted command without injection chars is rejected with 403."""
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "reload"},
        headers=headers,
    )
    assert resp.status_code == 403


def test_t6_operator_show_ip_route(client, fake_ios_server):
    """T6: Operator runs 'show ip route' successfully; 'show running-config' forbidden."""
    token = get_token_for(client, "operator", "operator123")
    headers = {"Authorization": f"Bearer {token}"}

    # Allowed for operator
    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show ip route"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert "Codes: L - local" in resp.json()["output"]

    # Forbidden for operator
    resp_denied = client.post(
        "/devices/r1/commands",
        json={"command": "show running-config"},
        headers=headers,
    )
    assert resp_denied.status_code == 403


def test_t7_admin_show_running_config(client, fake_ios_server):
    """T7: Admin runs 'show running-config' successfully."""
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show running-config"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert "Current configuration" in resp.json()["output"]


def test_t10_token_expired_and_invalid(client):
    """T10: Missing, invalid, or expired tokens receive 401 Unauthorized."""
    # 1. Missing Authorization header
    resp = client.get("/me")
    assert resp.status_code == 401

    # 2. Malformed token string
    resp = client.get("/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert resp.status_code == 401

    # 3. Tampered token signature
    valid_token = get_token_for(client, "viewer", "viewer123")
    parts = valid_token.split(".")
    tampered_token = f"{parts[0]}.{parts[1]}.tamperedsig"
    resp = client.get("/me", headers={"Authorization": f"Bearer {tampered_token}"})
    assert resp.status_code == 401

    # 4. Expired token
    expired_token = create_access_token(
        data={"sub": "viewer", "role": "Viewer"},
        expires_delta=timedelta(seconds=-10),
    )
    resp = client.get("/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
    assert "hết hạn" in resp.json()["detail"].lower()


def test_unknown_device_id_returns_404(client):
    """Unknown device_id in URL returns 404 Not Found."""
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/router_nonexistent_99/commands",
        json={"command": "show version"},
        headers=headers,
    )
    assert resp.status_code == 404
    assert "không tồn tại trong danh mục thiết bị" in resp.json()["detail"]


def test_device_connection_failure_returns_502_or_504(client, monkeypatch):
    """Device connection failure/timeout returns 502 or 504, never 500."""
    from src.api.config import settings

    # Temporarily point device port to an unused closed port
    monkeypatch.setattr(settings, "DEVICE_PORT", 54321)

    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show version"},
        headers=headers,
    )
    assert resp.status_code in (502, 504)


@pytest.mark.parametrize(
    "body, expected_status",
    [
        (b'{"command": "' + b"a" * 70 + b'"}', 422),
        (b'{"command": "show version; ' + b"a" * 100_000 + b'"}', 422),
        (b'{"command": ""}', 422),
        (b'{"command": "show \\ud800"}', 403),
    ],
    ids=["over-64", "huge", "empty", "lone-surrogate"],
)
def test_rejected_command_is_audited(client, body, expected_status):
    """Every rejected command leaves a bounded DENIED record with a valid hash."""
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    last_row = "SELECT * FROM audit_log ORDER BY id DESC LIMIT 1;"

    conn = get_db_connection()
    before = conn.execute(last_row).fetchone()["id"]

    resp = client.post("/devices/r1/commands", content=body, headers=headers)
    assert resp.status_code == expected_status

    row = conn.execute(last_row).fetchone()
    conn.close()
    assert row["id"] == before + 1
    assert row["status"] == "DENIED"
    assert len(row["command"]) < 320
    fields = ("prev_hash", "ts_utc", "username", "role", "source_ip",
              "device_id", "command", "status", "device_output")
    assert compute_row_hash(**{k: row[k] for k in fields}) == row["hash"]


def fetch_last_audit_row():
    conn = get_db_connection()
    row = dict(conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 1;").fetchone())
    conn.close()
    return row


def row_hash_matches(row):
    fields = ("prev_hash", "ts_utc", "username", "role", "source_ip",
              "device_id", "command", "status", "device_output")
    return compute_row_hash(**{k: row[k] for k in fields}) == row["hash"]


@pytest.mark.parametrize(
    "body",
    [
        rb'{"username": "a\ud800", "password": "x"}',
        rb'{"username": "admin", "password": "x\ud800"}',
        rb'{"username": "admin", "password": "x", "otp": "\ud800"}',
        b'{"username": "' + b"a" * 60 + rb'\ud800", "password": "x"}',
    ],
    ids=["username", "password", "otp", "long-username"],
)
def test_login_with_lone_surrogate_is_rejected_and_audited(client, body):
    """A lone surrogate must give 422 and a LOGIN_FAIL record, never 500."""
    before = fetch_last_audit_row()["id"]

    resp = client.post("/auth/login", content=body, headers={"Content-Type": "application/json"})
    assert resp.status_code == 422
    assert all("input" not in err for err in resp.json()["detail"])

    row = fetch_last_audit_row()
    assert row["id"] == before + 1
    assert row["status"] == "LOGIN_FAIL"
    assert row["command"] == "POST /auth/login (INVALID_INPUT)"
    assert len(row["username"]) <= 60
    assert row_hash_matches(row)


def test_totp_disable_with_lone_surrogate_returns_422(client):
    token = get_token_for(client, "admin", "admin123")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    resp = client.post("/auth/totp/disable", content=rb'{"password": "x\ud800"}', headers=headers)
    assert resp.status_code == 422


def test_record_audit_escapes_surrogates_and_keeps_valid_text(client):
    """Valid text is stored unchanged, so hashes of older records stay valid."""
    valid = "Lệnh bị từ chối \\ud800 | 😀"
    record_audit(username=valid, role="anonymous", source_ip="1.2.3.4",
                 status="DENIED", command=valid, device_output=valid)
    row = fetch_last_audit_row()
    assert (row["username"], row["command"], row["device_output"]) == (valid, valid, valid)
    assert row_hash_matches(row)

    record_audit(username="u\ud800", role="anonymous", source_ip="1.2.3.4",
                 status="DENIED", device_id="d\udfff", command="c\ud800",
                 device_output="o\ud800")
    row = fetch_last_audit_row()
    assert row["username"] == "u\\ud800"
    assert row["device_id"] == "d\\udfff"
    assert row_hash_matches(row)
