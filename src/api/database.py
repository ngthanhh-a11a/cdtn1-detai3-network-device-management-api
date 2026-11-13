"""SQLite Database initialization, connection management, and audit triggers."""

import os
import sqlite3
from typing import Generator
from src.api.config import settings


def get_db_path() -> str:
    """Extract SQLite file path from DATABASE_URL."""
    db_url = settings.DATABASE_URL
    if db_url.startswith("sqlite:///"):
        raw_path = db_url.replace("sqlite:///", "")
        # On Windows host (outside Docker Linux container), /app/data points to C:\app\data which lacks write access
        if os.name == "nt" and raw_path.startswith("/app/data"):
            return "audit.db"
        return raw_path
    return "audit.db"


def get_db_connection() -> sqlite3.Connection:
    """Create and return a configured SQLite connection with WAL mode."""
    db_path = get_db_path()
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db():
    """Initialize database tables and triggers."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        totp_secret TEXT,
        is_totp_enabled INTEGER DEFAULT 0,
        failed_logins INTEGER DEFAULT 0,
        locked_until TEXT,
        is_active INTEGER DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)

    # Ensure backward compatibility for existing databases without is_totp_enabled
    cursor.execute("PRAGMA table_info(users);")
    user_columns = [col[1] for col in cursor.fetchall()]
    if "is_totp_enabled" not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN is_totp_enabled INTEGER DEFAULT 0;")

    # Append-only audit log table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts_utc TEXT NOT NULL,
        username TEXT NOT NULL,
        role TEXT NOT NULL,
        source_ip TEXT NOT NULL,
        device_id TEXT,
        command TEXT,
        status TEXT NOT NULL,
        device_output TEXT,
        prev_hash TEXT NOT NULL,
        hash TEXT NOT NULL
    );
    """)

    # Trigger: prevent UPDATE on audit_log
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_update
    BEFORE UPDATE ON audit_log
    BEGIN
        SELECT RAISE(ABORT, 'audit_log is append-only: UPDATE forbidden');
    END;
    """)

    # Trigger: prevent DELETE on audit_log
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_delete
    BEFORE DELETE ON audit_log
    BEGIN
        SELECT RAISE(ABORT, 'audit_log is append-only: DELETE forbidden');
    END;
    """)

    conn.commit()
    conn.close()

