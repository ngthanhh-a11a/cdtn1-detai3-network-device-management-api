"""Pytest fixtures shared across test modules with isolated test database."""

import os
import tempfile
import socket
import time
import threading
import pytest
from fastapi.testclient import TestClient

from src.api.config import settings
from src.fake_ios.server import run_fake_ios_server


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Configures an isolated temporary SQLite database for test session."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp_db:
        test_db_path = tmp_db.name

    original_db_url = settings.DATABASE_URL
    original_env = settings.ENVIRONMENT
    original_r1_host = settings.DEVICE_R1_HOST
    original_r1_port = settings.DEVICE_R1_PORT
    original_r2_host = settings.DEVICE_R2_HOST
    original_r2_port = settings.DEVICE_R2_PORT
    original_r3_host = settings.DEVICE_R3_HOST
    original_r3_port = settings.DEVICE_R3_PORT
    original_host = settings.DEVICE_HOST
    original_port = settings.DEVICE_PORT
    original_rate_global = settings.RATE_LIMIT_GLOBAL
    original_rate_login = settings.RATE_LIMIT_LOGIN

    settings.DATABASE_URL = f"sqlite:///{test_db_path}"
    settings.ENVIRONMENT = "test"
    settings.DEVICE_R1_HOST = "127.0.0.1"
    settings.DEVICE_R1_PORT = 2222
    settings.DEVICE_R2_HOST = "127.0.0.1"
    settings.DEVICE_R2_PORT = 2222
    settings.DEVICE_R3_HOST = "127.0.0.1"
    settings.DEVICE_R3_PORT = 2222
    settings.DEVICE_HOST = "127.0.0.1"
    settings.DEVICE_PORT = 2222
    settings.RATE_LIMIT_GLOBAL = 1000
    settings.RATE_LIMIT_LOGIN = 500

    from src.api.database import init_db
    from scripts.seed_users import seed_users

    init_db()
    seed_users()

    yield test_db_path

    # Teardown
    settings.DATABASE_URL = original_db_url
    settings.ENVIRONMENT = original_env
    settings.DEVICE_R1_HOST = original_r1_host
    settings.DEVICE_R1_PORT = original_r1_port
    settings.DEVICE_R2_HOST = original_r2_host
    settings.DEVICE_R2_PORT = original_r2_port
    settings.DEVICE_R3_HOST = original_r3_host
    settings.DEVICE_R3_PORT = original_r3_port
    settings.DEVICE_HOST = original_host
    settings.DEVICE_PORT = original_port
    settings.RATE_LIMIT_GLOBAL = original_rate_global
    settings.RATE_LIMIT_LOGIN = original_rate_login
    for ext in ("", "-wal", "-shm"):
        fpath = test_db_path + ext
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset rate limiter and IP lockout state before and after each test."""
    from src.api.rate_limiter import limiter
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture(scope="session")
def fake_ios_server():
    """Starts Fake IOS server on 127.0.0.1:2222 for testing session."""
    host = "127.0.0.1"
    port = 2222
    stop_event = threading.Event()
    server_thread = threading.Thread(
        target=run_fake_ios_server,
        kwargs={"host": host, "port": port, "stop_event": stop_event},
        daemon=True,
    )
    server_thread.start()
    time.sleep(1.0)

    yield {"host": host, "port": port}

    stop_event.set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect((host, port))
        s.close()
    except Exception:
        pass
    server_thread.join(timeout=2.0)


@pytest.fixture(scope="session")
def client(setup_test_database):
    """FastAPI TestClient fixture."""
    from src.api.main import app

    with TestClient(app) as c:
        yield c
