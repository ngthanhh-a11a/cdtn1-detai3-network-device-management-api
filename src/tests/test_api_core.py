"""Pytest test suite covering Core API scenarios T1 to T7 and T10."""

from datetime import timedelta
import pytest
from src.api.auth import create_access_token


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
    resp = client.post("/auth/login", json={"username": "viewer_user", "password": "viewer123"})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

    # Wrong password
    resp = client.post("/auth/login", json={"username": "viewer_user", "password": "wrongpassword"})
    assert resp.status_code == 401
    assert "Invalid username or password" in resp.json()["detail"]

    # Nonexistent user
    resp = client.post("/auth/login", json={"username": "ghost_user", "password": "anypassword"})
    assert resp.status_code == 401


def test_me_and_allowed_commands(client):
    """Verify /me and /commands/allowed for each role."""
    # Viewer
    token_viewer = get_token_for(client, "viewer_user", "viewer123")
    headers_viewer = {"Authorization": f"Bearer {token_viewer}"}
    me_resp = client.get("/me", headers=headers_viewer)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "Viewer"

    allowed_resp = client.get("/commands/allowed", headers=headers_viewer)
    assert allowed_resp.status_code == 200
    assert allowed_resp.json()["allowed_commands"] == ["show ip interface brief", "show version"]

    # Operator
    token_op = get_token_for(client, "operator_user", "operator123")
    headers_op = {"Authorization": f"Bearer {token_op}"}
    allowed_resp = client.get("/commands/allowed", headers=headers_op)
    assert allowed_resp.status_code == 200
    assert "show ip route" in allowed_resp.json()["allowed_commands"]
    assert "show running-config" not in allowed_resp.json()["allowed_commands"]

    # Admin
    token_admin = get_token_for(client, "admin_user", "admin123")
    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    allowed_resp = client.get("/commands/allowed", headers=headers_admin)
    assert allowed_resp.status_code == 200
    assert "show running-config" in allowed_resp.json()["allowed_commands"]


def test_t3_viewer_show_version(client, fake_ios_server):
    """T3: Viewer runs 'show version' successfully."""
    token = get_token_for(client, "viewer_user", "viewer123")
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
    token = get_token_for(client, "viewer_user", "viewer123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show running-config"},
        headers=headers,
    )
    assert resp.status_code == 403
    assert "not authorized" in resp.json()["detail"].lower()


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
    token = get_token_for(client, "admin_user", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": payload},
        headers=headers,
    )
    assert resp.status_code == 422


def test_t5_unrecognized_command_rejected(client, fake_ios_server):
    """T5: Non-whitelisted command without injection chars is rejected with 403."""
    token = get_token_for(client, "admin_user", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "reload"},
        headers=headers,
    )
    assert resp.status_code == 403


def test_t6_operator_show_ip_route(client, fake_ios_server):
    """T6: Operator runs 'show ip route' successfully; 'show running-config' forbidden."""
    token = get_token_for(client, "operator_user", "operator123")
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
    token = get_token_for(client, "admin_user", "admin123")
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
    valid_token = get_token_for(client, "viewer_user", "viewer123")
    parts = valid_token.split(".")
    tampered_token = f"{parts[0]}.{parts[1]}.tamperedsig"
    resp = client.get("/me", headers={"Authorization": f"Bearer {tampered_token}"})
    assert resp.status_code == 401

    # 4. Expired token
    expired_token = create_access_token(
        data={"sub": "viewer_user", "role": "Viewer"},
        expires_delta=timedelta(seconds=-10),
    )
    resp = client.get("/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()


def test_unknown_device_id_returns_404(client):
    """Unknown device_id in URL returns 404 Not Found."""
    token = get_token_for(client, "admin_user", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/router_nonexistent_99/commands",
        json={"command": "show version"},
        headers=headers,
    )
    assert resp.status_code == 404
    assert "not in the registered device inventory" in resp.json()["detail"]


def test_device_connection_failure_returns_502_or_504(client, monkeypatch):
    """Device connection failure/timeout returns 502 or 504, never 500."""
    from src.api.config import settings

    # Temporarily point device port to an unused closed port
    monkeypatch.setattr(settings, "DEVICE_PORT", 54321)

    token = get_token_for(client, "admin_user", "admin123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/devices/r1/commands",
        json={"command": "show version"},
        headers=headers,
    )
    assert resp.status_code in (502, 504)

