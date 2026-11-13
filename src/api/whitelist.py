"""Strict command whitelist validation and Command Injection prevention."""

from fastapi import HTTPException, status
from src.api.rbac import Role, ROLE_COMMAND_MATRIX, ALL_WHITELISTED_COMMANDS

# Forbidden characters for command injection prevention
FORBIDDEN_CHARS = {
    "\n", "\r", "\x00", ";", "|", "&", "`", "$", ">", "<"
}
MAX_COMMAND_LENGTH = 64


def validate_and_resolve_command(raw_command: str, role: Role) -> str:
    """Validates raw command against injection rules and role whitelist.

    Returns the exact constant whitelist string to send to the device.
    Raises HTTPException 422 if injection characters or invalid length.
    Raises HTTPException 403 if valid syntax but not authorized for role.
    """
    if not raw_command or len(raw_command) > MAX_COMMAND_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Độ dài câu lệnh phải từ 1 đến {MAX_COMMAND_LENGTH} ký tự.",
        )

    for char in FORBIDDEN_CHARS:
        if char in raw_command:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Lệnh chứa ký tự điều khiển nguy hiểm bị cấm: {repr(char)}",
            )

    # Normalize command: strip, collapse whitespace, lower-case
    normalized = " ".join(raw_command.strip().split()).lower()

    # Must match globally known whitelisted commands
    if normalized not in ALL_WHITELISTED_COMMANDS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Lệnh không nằm trong danh mục trắng (Whitelist) của hệ thống.",
        )

    # Must be allowed for the specific role
    role_allowed = ROLE_COMMAND_MATRIX.get(role, set())
    if normalized not in role_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Vai trò '{role.value}' không được cấp quyền thực thi lệnh '{normalized}'.",
        )

    # Return canonical whitelist constant
    for canonical in ALL_WHITELISTED_COMMANDS:
        if canonical == normalized:
            return canonical

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Xác thực câu lệnh thất bại.",
    )

