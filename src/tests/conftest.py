"""Pytest fixtures shared across test modules."""

import socket
import time
import threading
import pytest
from fastapi.testclient import TestClient

from src.fake_ios.server import run_fake_ios_server
from src.api.main import app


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
def client():
    """FastAPI TestClient fixture."""
    with TestClient(app) as c:
        yield c

