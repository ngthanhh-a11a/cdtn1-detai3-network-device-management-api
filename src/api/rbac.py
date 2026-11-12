"""Role-Based Access Control (RBAC) and Command Matrix definitions."""

from enum import Enum
from typing import Dict, List, Set


class Role(str, Enum):
    VIEWER = "Viewer"
    OPERATOR = "Operator"
    ADMIN = "Admin"


# Whitelist of 5 pre-approved commands
ALL_WHITELISTED_COMMANDS = {
    "show version",
    "show ip interface brief",
    "show ip route",
    "show interfaces",
    "show running-config",
}

# Role to command permissions matrix
ROLE_COMMAND_MATRIX: Dict[Role, Set[str]] = {
    Role.VIEWER: {
        "show version",
        "show ip interface brief",
    },
    Role.OPERATOR: {
        "show version",
        "show ip interface brief",
        "show ip route",
        "show interfaces",
    },
    Role.ADMIN: {
        "show version",
        "show ip interface brief",
        "show ip route",
        "show interfaces",
        "show running-config",
    },
}


def get_allowed_commands_for_role(role: Role) -> List[str]:
    """Return sorted list of allowed commands for the given role."""
    commands = ROLE_COMMAND_MATRIX.get(role, set())
    return sorted(list(commands))

