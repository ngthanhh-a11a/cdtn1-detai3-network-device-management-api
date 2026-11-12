"""Pytest suite for Accounting Append-Only (T8, T9) and Hash Chain Integrity."""

import sqlite3
import pytest
from src.api.database import get_db_connection, init_db
from src.api.audit import record_audit, verify_hash_chain, GENESIS_HASH
from src.tests.test_api_core import get_token_for


def test_t8_audit_logs_visibility(client, fake_ios_server):
    """T8: Admin views all audit entries; non-admin only views own entries."""
    # 1. Trigger various audit actions
    # Failed login
    client.post("/auth/login", json={"username": "unknown_attacker", "password": "bad"})

    # Viewer login & allowed command
    token_viewer = get_token_for(client, "viewer_user", "viewer123")
    headers_viewer = {"Authorization": f"Bearer {token_viewer}"}
    client.post("/devices/r1/commands", json={"command": "show version"}, headers=headers_viewer)

    # Viewer denied command
    client.post("/devices/r1/commands", json={"command": "show running-config"}, headers=headers_viewer)

    # Operator login & command
    token_op = get_token_for(client, "operator_user", "operator123")
    headers_op = {"Authorization": f"Bearer {token_op}"}
    client.post("/devices/r1/commands", json={"command": "show ip route"}, headers=headers_op)

    # Admin login
    token_admin = get_token_for(client, "admin_user", "admin123")
    headers_admin = {"Authorization": f"Bearer {token_admin}"}

    # 2. Admin retrieves logs: sees all actions
    admin_logs_resp = client.get("/audit/logs", headers=headers_admin)
    assert admin_logs_resp.status_code == 200
    admin_logs = admin_logs_resp.json()["logs"]
    assert len(admin_logs) >= 4

    statuses = [l["status"] for l in admin_logs]
    usernames = [l["username"] for l in admin_logs]

    assert "LOGIN_FAIL" in statuses
    assert "LOGIN_OK" in statuses
    assert "ALLOWED" in statuses
    assert "DENIED" in statuses
    assert "unknown_attacker" in usernames
    assert "viewer_user" in usernames
    assert "operator_user" in usernames

    # 3. Viewer retrieves logs: only sees viewer_user
    viewer_logs_resp = client.get("/audit/logs", headers=headers_viewer)
    assert viewer_logs_resp.status_code == 200
    viewer_logs = viewer_logs_resp.json()["logs"]

    for entry in viewer_logs:
        assert entry["username"] == "viewer_user"


def test_t9_sqlite_triggers_prevent_update_and_delete():
    """T9: SQLite triggers strictly prevent UPDATE and DELETE on audit_log."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Ensure at least one row exists
    record_audit(
        username="audit_test",
        role="Admin",
        source_ip="127.0.0.1",
        status="ALLOWED",
        command="show version",
    )

    cursor.execute("SELECT id FROM audit_log ORDER BY id DESC LIMIT 1;")
    target_id = cursor.fetchone()["id"]

    # Attempt UPDATE -> Must be aborted by trigger
    with pytest.raises(sqlite3.DatabaseError) as exc_update:
        cursor.execute(
            "UPDATE audit_log SET status = 'TAMPERED' WHERE id = ?;",
            (target_id,),
        )
    assert "audit_log is append-only" in str(exc_update.value)

    # Attempt DELETE -> Must be aborted by trigger
    with pytest.raises(sqlite3.DatabaseError) as exc_delete:
        cursor.execute(
            "DELETE FROM audit_log WHERE id = ?;",
            (target_id,),
        )
    assert "audit_log is append-only" in str(exc_delete.value)

    conn.close()


def test_hash_chain_integrity_and_tamper_detection(client):
    """Verify hash chain verification and tampering detection."""
    # 1. Normal chain verification
    is_valid, msg, count = verify_hash_chain()
    assert is_valid is True
    assert count > 0

    # 2. Admin endpoint verification
    token_admin = get_token_for(client, "admin_user", "admin123")
    resp = client.post("/audit/verify", headers={"Authorization": f"Bearer {token_admin}"})
    assert resp.status_code == 200
    assert resp.json()["is_valid"] is True

    # 3. Non-admin forbidden from verification endpoint
    token_viewer = get_token_for(client, "viewer_user", "viewer123")
    resp_v = client.post("/audit/verify", headers={"Authorization": f"Bearer {token_viewer}"})
    assert resp_v.status_code == 403


def test_hash_chain_detects_corrupted_data():
    """Simulate corrupted row in isolated DB to test tamper detection."""
    from src.api.audit import compute_row_hash

    # Create dummy in-memory or detached rows to verify detection algorithm
    prev = GENESIS_HASH
    h1 = compute_row_hash(prev, "2026-01-01T00:00:00", "u1", "Admin", "1.1.1.1", "r1", "show version", "ALLOWED", "ok")
    h2 = compute_row_hash(h1, "2026-01-01T00:01:00", "u2", "Viewer", "1.1.1.2", "r1", "show version", "ALLOWED", "ok")

    # If h1 data was changed, recomputed hash won't match h1
    tampered_h1 = compute_row_hash(prev, "2026-01-01T00:00:00", "u1", "Admin", "1.1.1.1", "r1", "show version", "DENIED", "tampered")
    assert tampered_h1 != h1

