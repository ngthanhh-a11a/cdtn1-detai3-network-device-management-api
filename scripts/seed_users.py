"""Seed API users into SQLite database with environment validation."""

import os
import sys
from datetime import datetime, timezone

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bcrypt
from dotenv import load_dotenv
load_dotenv()

from src.api.config import settings
from src.api.database import get_db_connection, init_db
from src.api.rbac import Role


def hash_password(password: str) -> str:
    """Hash plaintext password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def seed_users():
    """Seed or update initial system users.

    In production: strictly requires passwords from environment.
    In development/test: falls back to dev defaults.
    """
    init_db()

    is_prod = settings.ENVIRONMENT.lower() == "production"

    viewer_pass = os.getenv("SEED_VIEWER_PASSWORD")
    operator_pass = os.getenv("SEED_OPERATOR_PASSWORD")
    admin_pass = os.getenv("SEED_ADMIN_PASSWORD")

    if is_prod:
        missing = []
        if not viewer_pass:
            missing.append("SEED_VIEWER_PASSWORD")
        if not operator_pass:
            missing.append("SEED_OPERATOR_PASSWORD")
        if not admin_pass:
            missing.append("SEED_ADMIN_PASSWORD")
        if missing:
            raise ValueError(
                f"[SECURITY ERROR] Production mode requires environment variables: {', '.join(missing)}"
            )
    else:
        viewer_pass = viewer_pass or "viewer123"
        operator_pass = operator_pass or "operator123"
        admin_pass = admin_pass or "admin123"

    initial_users = [
        {"username": "viewer", "password": viewer_pass, "role": Role.VIEWER.value},
        {"username": "operator", "password": operator_pass, "role": Role.OPERATOR.value},
        {"username": "admin", "password": admin_pass, "role": Role.ADMIN.value},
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
                role = excluded.role,
                failed_logins = 0,
                locked_until = NULL;
        """, (u["username"], pw_hash, u["role"], now_iso))

    conn.commit()
    conn.close()
    print("[*] Successfully seeded API users into SQLite database.")


if __name__ == "__main__":
    seed_users()
