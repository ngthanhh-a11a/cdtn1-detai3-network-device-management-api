"""Pytest suite for Fake Cisco IOS SSH server."""

import pytest
from netmiko import ConnectHandler


def create_connection(host: str, port: int, username: str, password: str):
    """Helper to create Netmiko connection."""
    return ConnectHandler(
        device_type="cisco_ios",
        host=host,
        port=port,
        username=username,
        password=password,
        fast_cli=False,
    )


def test_fake_ios_viewer(fake_ios_server):
    """Viewer (priv 1) gets Router>, can run show version, cannot run show ip route."""
    conn = create_connection(
        fake_ios_server["host"],
        fake_ios_server["port"],
        "viewer",
        "viewer123",
    )
    try:
        prompt = conn.find_prompt()
        assert prompt.endswith(">")
        assert prompt == "Router>"

        priv_out = conn.send_command("show privilege")
        assert "level is 1" in priv_out

        ver_out = conn.send_command("show version")
        assert "Cisco IOS Software" in ver_out

        denied_out = conn.send_command("show ip route")
        assert "% Invalid input" in denied_out
    finally:
        conn.disconnect()


def test_fake_ios_operator(fake_ios_server):
    """Operator (priv 5) gets Router#, can run show ip route, cannot run show running-config."""
    conn = create_connection(
        fake_ios_server["host"],
        fake_ios_server["port"],
        "operator",
        "operator123",
    )
    try:
        prompt = conn.find_prompt()
        assert prompt.endswith("#")
        assert prompt == "Router#"

        priv_out = conn.send_command("show privilege")
        assert "level is 5" in priv_out

        ver_out = conn.send_command("show version")
        assert "Cisco IOS Software" in ver_out

        route_out = conn.send_command("show ip route")
        assert "Codes: L - local" in route_out

        denied_out = conn.send_command("show running-config")
        assert "% Invalid input" in denied_out
    finally:
        conn.disconnect()


def test_fake_ios_admin(fake_ios_server):
    """Admin (priv 15) gets Router#, can run show running-config."""
    conn = create_connection(
        fake_ios_server["host"],
        fake_ios_server["port"],
        "admin",
        "admin123",
    )
    try:
        prompt = conn.find_prompt()
        assert prompt.endswith("#")
        assert prompt == "Router#"

        priv_out = conn.send_command("show privilege")
        assert "level is 15" in priv_out

        ver_out = conn.send_command("show version")
        assert "Cisco IOS Software" in ver_out

        run_out = conn.send_command("show running-config")
        assert "Current configuration" in run_out
    finally:
        conn.disconnect()
