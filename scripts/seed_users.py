"""Seed default API users into SQLite database."""

import os
import sys
from datetime import datetime, timezone

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bcrypt
from src.api.database import get_db_connection, init_db
from src.api.rbac import Role


def hash_password(password: str) -> str:
    """Hash plaintext password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def seed_users():
    """Seed or update initial system users from environment or secure defaults."""
    init_db()

    viewer_pass = os.getenv("SEED_VIEWER_PASSWORD", "viewer123")
    operator_pass = os.getenv("SEED_OPERATOR_PASSWORD", "operator123")
    admin_pass = os.getenv("SEED_ADMIN_PASSWORD", "admin123")

    initial_users = [
        {"username": "viewer_user", "password": viewer_pass, "role": Role.VIEWER.value},
        {"username": "operator_user", "password": operator_pass, "role": Role.OPERATOR.value},
        {"username": "admin_user", "password": admin_pass, "role": Role.ADMIN.value},
    ]

    conn = get_db_connection()
    cursor = conn.cursor()
    now_iso = datetime.now(timezone.utc).isoformat()

    for u in initial_users:
        pw_hash = hash_password(u["password"])
        cursor.execute("""
            INSERT INTO users (username, password_hash, role, failed_logins, is_active, created_at)
            VALUES (?, ?, ?, 0, 1, ?)
            ON CONFLICT(username) DO UPDATE SET
                password_hash = excluded.password_hash,
                role = excluded.role;
        """, (u["username"], pw_hash, u["role"], now_iso))

    conn.commit()
    conn.close()
    print("[*] Successfully seeded API users into SQLite database.")


if __name__ == "__main__":
    seed_users()
