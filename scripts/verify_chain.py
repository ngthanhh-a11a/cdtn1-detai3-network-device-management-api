"""CLI script to verify the cryptographic integrity of the audit_log hash chain."""

import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.api.audit import verify_hash_chain


def main():
    print("[*] Đang xác thực chuỗi băm mật mã của audit_log...")
    is_valid, message, count = verify_hash_chain()
    print(f"[*] Tổng số bản ghi đã quét: {count}")
    if is_valid:
        print(f"[SUCCESS] {message}")
        sys.exit(0)
    else:
        print(f"[FAILURE] {message}")
        sys.exit(1)


if __name__ == "__main__":
    main()

