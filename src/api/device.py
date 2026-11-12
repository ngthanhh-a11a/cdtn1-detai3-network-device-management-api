"""Netmiko integration for executing commands on network devices."""

from fastapi import HTTPException, status
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException

from src.api.config import settings
from src.api.rbac import Role


def get_device_credentials_for_role(role: Role) -> tuple[str, str]:
    """Map API role to device account credentials."""
    if role == Role.VIEWER:
        return settings.DEVICE_USER_VIEWER, settings.DEVICE_PASS_VIEWER
    elif role == Role.OPERATOR:
        return settings.DEVICE_USER_OPERATOR, settings.DEVICE_PASS_OPERATOR
    elif role == Role.ADMIN:
        return settings.DEVICE_USER_ADMIN, settings.DEVICE_PASS_ADMIN
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role has no mapped device credentials.",
        )


def execute_device_command(device_id: str, command: str, role: Role) -> str:
    """Connects to device via SSH v2 (Netmiko) using role-mapped credentials and runs command."""
    username, password = get_device_credentials_for_role(role)

    device_params = {
        "device_type": settings.DEVICE_TYPE,
        "host": settings.DEVICE_HOST,
        "port": settings.DEVICE_PORT,
        "username": username,
        "password": password,
        "fast_cli": False,
    }

    try:
        conn = ConnectHandler(**device_params)
    except NetmikoAuthenticationException as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Device authentication failed for role '{role.value}': {str(e)}",
        )
    except NetmikoTimeoutException as e:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Device connection timed out: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to device '{device_id}': {str(e)}",
        )

    try:
        output = conn.send_command(command)
        conn.disconnect()
        return output
    except Exception as e:
        try:
            conn.disconnect()
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to execute command on device '{device_id}': {str(e)}",
        )
