"""Runner to start Fake IOS server and execute Netmiko smoke test cleanly."""

import os
import sys
import time
import socket
import threading

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.fake_ios.server import run_fake_ios_server
from scripts.netmiko_smoke import run_smoke_test

def run():
    stop_event = threading.Event()
    t = threading.Thread(
        target=run_fake_ios_server,
        kwargs={"host": "127.0.0.1", "port": 2222, "stop_event": stop_event},
        daemon=True,
    )
    t.start()
    
    # Wait for server to bind
    time.sleep(1.0)
    
    success = False
    try:
        success = run_smoke_test(host="127.0.0.1", port=2222)
    finally:
        stop_event.set()
        # Wake up accept loop if blocked
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect(("127.0.0.1", 2222))
            s.close()
        except Exception:
            pass
        t.join(timeout=2.0)
        time.sleep(0.5)

    sys.exit(0 if success else 1)

if __name__ == "__main__":
    run()
