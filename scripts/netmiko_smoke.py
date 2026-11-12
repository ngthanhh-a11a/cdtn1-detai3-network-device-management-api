"""Netmiko smoke test for Fake Cisco IOS SSH server.

Tests all 3 accounts (viewer, operator, admin):
- Checks prompt distinction (Router> vs Router#)
- Runs 'show privilege'
- Runs 'show version'
- Verifies device-level privilege enforcement (defense in depth)
"""

import sys
from netmiko import ConnectHandler


ACCOUNTS = [
    {
        "role": "viewer",
        "username": "viewer",
        "password": "viewer123",
        "expected_priv": "1",
        "expected_prompt_char": ">",
        "allowed_cmd": "show version",
        "denied_cmd": "show ip route",
    },
    {
        "role": "operator",
        "username": "operator",
        "password": "operator123",
        "expected_priv": "5",
        "expected_prompt_char": "#",
        "allowed_cmd": "show ip route",
        "denied_cmd": "show running-config",
    },
    {
        "role": "admin",
        "username": "admin",
        "password": "admin123",
        "expected_priv": "15",
        "expected_prompt_char": "#",
        "allowed_cmd": "show running-config",
        "denied_cmd": None,
    },
]


def test_account(account: dict, host: str = "127.0.0.1", port: int = 2222) -> bool:
    device_params = {
        "device_type": "cisco_ios",
        "host": host,
        "port": port,
        "username": account["username"],
        "password": account["password"],
        "session_log": None,
        "fast_cli": False,
    }

    role = account["role"]
    print(f"\n==================================================")
    print(f"[*] Testing Role: {role.upper()} (User: {account['username']})")
    print(f"==================================================")

    try:
        conn = ConnectHandler(**device_params)
    except Exception as e:
        print(f"[FAIL] Connection error for {role}: {e}")
        return False

    try:
        # Check prompt
        prompt = conn.find_prompt()
        print(f"[+] Detected Prompt: '{prompt}'")
        expected_char = account["expected_prompt_char"]
        if not prompt.endswith(expected_char):
            print(f"[FAIL] Expected prompt ending with '{expected_char}', got '{prompt}'")
            return False

        # Check privilege
        priv_out = conn.send_command("show privilege")
        print(f"[+] Output 'show privilege': {priv_out}")
        if f"level is {account['expected_priv']}" not in priv_out:
            print(f"[FAIL] Expected privilege level {account['expected_priv']}")
            return False

        # Check show version
        ver_out = conn.send_command("show version")
        if "Cisco IOS Software" not in ver_out:
            print(f"[FAIL] 'show version' missing expected banner")
            return False
        print(f"[+] 'show version' executed successfully (got {len(ver_out)} bytes)")

        # Check allowed command
        cmd_out = conn.send_command(account["allowed_cmd"])
        if "% Invalid input" in cmd_out:
            print(f"[FAIL] Allowed command '{account['allowed_cmd']}' was rejected: {cmd_out}")
            return False
        print(f"[+] Allowed command '{account['allowed_cmd']}' succeeded")

        # Check denied command if applicable
        if account["denied_cmd"]:
            denied_out = conn.send_command(account["denied_cmd"])
            if "% Invalid input" not in denied_out and "% Command authorization failed" not in denied_out:
                print(f"[FAIL] Denied command '{account['denied_cmd']}' was unexpectedly accepted: {denied_out}")
                return False
            print(f"[+] Denied command '{account['denied_cmd']}' was correctly rejected by device")

        conn.disconnect()
        print(f"[PASS] All checks passed for role: {role.upper()}")
        return True

    except Exception as e:
        print(f"[FAIL] Exception during test for {role}: {e}")
        try:
            conn.disconnect()
        except Exception:
            pass
        return False


def run_smoke_test(host: str = "127.0.0.1", port: int = 2222) -> bool:
    all_passed = True
    for acc in ACCOUNTS:
        ok = test_account(acc, host, port)
        if not ok:
            all_passed = False

    print("\n--------------------------------------------------")
    if all_passed:
        print("[SUCCESS] All 3 accounts passed Netmiko smoke test!")
    else:
        print("[FAILED] One or more accounts failed smoke test.")
    return all_passed


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 2222
    success = run_smoke_test(host, port)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
