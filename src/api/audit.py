"""Append-only audit logging and SHA-256 cryptographic chain verification."""

import hashlib
import threading
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple
from src.api.database import get_db_connection

GENESIS_HASH = "0" * 64
MAX_OUTPUT_LENGTH = 4096

_audit_lock = threading.Lock()


def compute_row_hash(
    prev_hash: str,
    ts_utc: str,
    username: str,
    role: str,
    source_ip: str,
    device_id: Optional[str],
    command: Optional[str],
    status: str,
    device_output: Optional[str],
) -> str:
    """Calculates SHA-256 hash representing the row and its linkage to previous row."""
    dev = device_id or ""
    cmd = command or ""
    out = (device_output or "")[:MAX_OUTPUT_LENGTH]
    payload = f"{prev_hash}|{ts_utc}|{username}|{role}|{source_ip}|{dev}|{cmd}|{status}|{out}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _utf8_safe(value: Optional[str]) -> Optional[str]:
    """Escape lone surrogates; any valid string is returned unchanged."""
    if value is None:
        return None
    return value.encode("utf-8", "backslashreplace").decode("utf-8")


def record_audit(
    username: str,
    role: str,
    source_ip: str,
    status: str,
    device_id: Optional[str] = None,
    command: Optional[str] = None,
    device_output: Optional[str] = None,
) -> int:
    """Thread-safe append-only insert into audit_log with cryptographic hash linking."""
    ts_utc = datetime.now(timezone.utc).isoformat()
    username = _utf8_safe(username)
    device_id = _utf8_safe(device_id)
    command = _utf8_safe(command)
    device_output = _utf8_safe(device_output)
    truncated_output = (device_output or "")[:MAX_OUTPUT_LENGTH] if device_output else None

    with _audit_lock:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Retrieve last hash in chain
        cursor.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1;")
        row = cursor.fetchone()
        prev_hash = row["hash"] if row else GENESIS_HASH

        # Calculate new hash
        row_hash = compute_row_hash(
            prev_hash=prev_hash,
            ts_utc=ts_utc,
            username=username,
            role=role,
            source_ip=source_ip,
            device_id=device_id,
            command=command,
            status=status,
            device_output=truncated_output,
        )

        cursor.execute("""
            INSERT INTO audit_log (
                ts_utc, username, role, source_ip, device_id, command,
                status, device_output, prev_hash, hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            ts_utc, username, role, source_ip, device_id, command,
            status, truncated_output, prev_hash, row_hash
        ))

        inserted_id = cursor.lastrowid
        conn.commit()
        conn.close()

    return inserted_id


def query_audit_logs(
    filter_username: Optional[str] = None,
    filter_status: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """Query audit logs with optional filters."""
    conn = get_db_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM audit_log WHERE 1=1"
    params = []

    if filter_username:
        query += " AND username = ?"
        params.append(filter_username)

    if filter_status:
        query += " AND status = ?"
        params.append(filter_status)

    if start_time:
        query += " AND ts_utc >= ?"
        params.append(start_time)

    if end_time:
        query += " AND ts_utc <= ?"
        params.append(end_time)

    query += " ORDER BY id DESC LIMIT ? OFFSET ?;"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows]


def verify_hash_chain() -> Tuple[bool, str, int]:
    """Verifies cryptographic integrity of the entire audit_log hash chain."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_log ORDER BY id ASC;")
    rows = cursor.fetchall()
    conn.close()

    expected_prev = GENESIS_HASH
    count = 0

    for r in rows:
        count += 1
        row_id = r["id"]
        stored_prev = r["prev_hash"]
        stored_hash = r["hash"]

        # Check chain linkage
        if stored_prev != expected_prev:
            return (
                False,
                f"Phát hiện đứt gãy liên kết chuỗi băm tại bản ghi id={row_id}. prev_hash kỳ vọng '{expected_prev}', nhận được '{stored_prev}'.",
                count,
            )

        # Recalculate hash
        recalculated = compute_row_hash(
            prev_hash=stored_prev,
            ts_utc=r["ts_utc"],
            username=r["username"],
            role=r["role"],
            source_ip=r["source_ip"],
            device_id=r["device_id"],
            command=r["command"],
            status=r["status"],
            device_output=r["device_output"],
        )

        if recalculated != stored_hash:
            return (
                False,
                f"Phát hiện sai lệch giá trị băm tại bản ghi id={row_id}. Dữ liệu đã bị can thiệp sửa đổi trái phép!",
                count,
            )

        expected_prev = stored_hash

    return True, "Chuỗi băm nhật ký kiểm toán hoàn toàn nguyên vẹn và hợp lệ.", count

