"""Netmiko integration with strict device inventory lookup and error handling."""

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
    """Connects to device via SSH v2 (Netmiko) using role-mapped credentials and runs command.

    Raises 404 if device_id is not in pre-registered inventory.
    Raises 504 on connection/command timeout.
    Raises 502 on connection failure or device auth error.
    """
    inventory = settings.registered_devices
    target_key = device_id.lower().strip()
    if target_key not in inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device '{device_id}' is not in the registered device inventory.",
        )

    dev_conf = inventory[target_key]
    username, password = get_device_credentials_for_role(role)

    device_params = {
        "device_type": dev_conf["device_type"],
        "host": dev_conf["host"],
        "port": dev_conf["port"],
        "username": username,
        "password": password,
        "fast_cli": False,
        "conn_timeout": 5,
        "auth_timeout": 5,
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
            detail=f"Device '{device_id}' timed out: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to device '{device_id}': {str(e)}",
        )

    try:
        output = conn.send_command(command, read_timeout=10)
        conn.disconnect()
        return output
    except NetmikoTimeoutException as e:
        try:
            conn.disconnect()
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Command execution timed out on device '{device_id}': {str(e)}",
        )
    except Exception as e:
        try:
            conn.disconnect()
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to execute command on device '{device_id}': {str(e)}",
        )
