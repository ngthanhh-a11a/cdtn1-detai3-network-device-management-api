"""Fake Cisco IOS SSH Server using Paramiko.

Simulates Cisco IOS behavior for Netmiko SSH connections, including:
- 3 privilege levels: viewer (priv 1), operator (priv 5), admin (priv 15)
- Prompts: Router> for priv 1, Router# for priv >= 2
- Netmiko initialization commands: terminal length 0, terminal width 511
- Device-level command authorization and simulated Cisco command outputs
"""

import os
import socket
import sys
import threading
import paramiko
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

# User credentials and privilege levels
USERS = {
    "viewer": {"password": "viewer123", "priv": 1},
    "operator": {"password": "operator123", "priv": 5},
    "admin": {"password": "admin123", "priv": 15},
}

SHOW_VERSION = """Cisco IOS Software, IOSv Software (VIOS-ADVENTERPRISEK9-M), Version 15.9(3)M6, RELEASE SOFTWARE (fc1)
Technical Support: http://www.cisco.com/techsupport
Copyright (c) 1986-2023 by Cisco Systems, Inc.

ROM: Bootstrap program is IOSv

Router uptime is 12 hours, 34 minutes
System returned to ROM by reload
System image file is "bootflash:/vios-adventerprisek9-m"
Last reload reason: Unknown reason

Cisco IOSv (revision 1.0) with 1048576K/524288K bytes of memory.
Processor board ID 99999999
4 Gigabit Ethernet interfaces
DRAM configuration is 72 bits wide with parity disabled.
256K bytes of non-volatile configuration memory.
2097152K bytes of ATA System CompactFlash 0 (Read/Write)

Configuration register is 0x2102"""

SHOW_IP_INT_BRIEF = """Interface                  IP-Address      OK? Method Status                Protocol
GigabitEthernet0/0         192.168.1.1     YES manual up                    up      
GigabitEthernet0/1         10.0.0.1        YES manual up                    up      
GigabitEthernet0/2         unassigned      YES unset  administratively down down    
GigabitEthernet0/3         unassigned      YES unset  administratively down down    """

SHOW_IP_ROUTE = """Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area 

Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 2 subnets, 2 masks
C        10.0.0.0/24 is directly connected, GigabitEthernet0/1
L        10.0.0.1/32 is directly connected, GigabitEthernet0/1
      192.168.1.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.1.0/24 is directly connected, GigabitEthernet0/0
L        192.168.1.1/32 is directly connected, GigabitEthernet0/0"""

SHOW_INTERFACES = """GigabitEthernet0/0 is up, line protocol is up 
  Hardware is GigabitEthernet, address is 5254.0012.3456 (bia 5254.0012.3456)
  Internet address is 192.168.1.1/24
  MTU 1500 bytes, BW 1000000 Kbit/sec, DLY 10 usec, 
     reliability 255/255, txload 1/255, rxload 1/255
  Encapsulation ARPA, loopback not set
  Keepalive set (10 sec)
  Full Duplex, 1Gbps, media type is RJ45"""

SHOW_RUNNING_CONFIG = """Building configuration...

Current configuration : 1280 bytes
!
version 15.9
service timestamps debug datetime msec
service timestamps log datetime msec
no service password-encryption
!
hostname Router
!
boot-start-marker
boot-end-marker
!
no aaa new-model
!
ip domain-name lab.local
ip ssh version 2
!
username viewer privilege 1 secret 5 $1$mERr$viewerhash
username operator privilege 5 secret 5 $1$mERr$operatorhash
username admin privilege 15 secret 5 $1$mERr$adminhash
!
privilege exec level 5 show ip route
privilege exec level 5 show interfaces
privilege exec level 5 show ip interface brief
privilege exec level 5 show version
!
interface GigabitEthernet0/0
 ip address 192.168.1.1 255.255.255.0
 duplex auto
 speed auto
!
interface GigabitEthernet0/1
 ip address 10.0.0.1 255.255.255.0
 duplex auto
 speed auto
!
line con 0
line aux 0
line vty 0 4
 login local
 transport input ssh
!
end"""

INVALID_CMD = "% Invalid input detected at '^' marker."
AUTH_FAILED = "% Command authorization failed."


def get_or_create_host_key(key_path: str = "src/fake_ios/ssh_host_rsa_key") -> paramiko.RSAKey:
    """Generate or load an RSA host key."""
    if not os.path.exists(key_path):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        with open(key_path, "wb") as f:
            f.write(pem)
    return paramiko.RSAKey.from_private_key_file(key_path)


class FakeIOSServerInterface(paramiko.ServerInterface):
    """Paramiko SSH ServerInterface handling authentication and channels."""

    def __init__(self):
        self.username = None
        self.priv = 1
        self.event = threading.Event()

    def check_auth_password(self, username, password):
        if username in USERS and USERS[username]["password"] == password:
            self.username = username
            self.priv = USERS[username]["priv"]
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return "password"

    def check_channel_request(self, kind, chanid):
        if kind == "session":
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_pty_request(self, channel, term, width, height, pixelwidth, pixelheight, modes):
        return True

    def check_channel_shell_request(self, channel):
        self.event.set()
        return True


def handle_shell(channel: paramiko.Channel, username: str, priv: int, hostname: str = "Router"):
    """Handles interactive IOS shell emulation."""
    prompt = f"{hostname}>" if priv == 1 else f"{hostname}#"
    
    try:
        # Send initial greeting/prompt
        channel.send(f"\r\n{prompt}")

        buf = ""
        while True:
            try:
                data = channel.recv(1024)
                if not data:
                    break
            except Exception:
                break

            text = data.decode("utf-8", errors="ignore")
            for char in text:
                if char in ("\r", "\n"):
                    cmd = buf.strip()
                    buf = ""
                    # Echo CRLF
                    channel.send("\r\n")

                    if not cmd:
                        channel.send(prompt)
                        continue

                    # Built-in session controls
                    if cmd in ("exit", "quit"):
                        channel.send(f"\r\n[Connection to {hostname} closed]\r\n")
                        channel.close()
                        return

                    # Normalization
                    norm_cmd = " ".join(cmd.split()).lower()

                    # Netmiko initialization
                    if norm_cmd.startswith("terminal length") or norm_cmd.startswith("terminal width"):
                        channel.send(prompt)
                        continue

                    # Command execution based on privilege level
                    response = ""
                    if norm_cmd == "show privilege":
                        response = f"Current privilege level is {priv}"
                    elif norm_cmd == "show version":
                        response = SHOW_VERSION
                    elif norm_cmd == "show ip interface brief":
                        response = SHOW_IP_INT_BRIEF
                    elif norm_cmd == "show ip route":
                        if priv >= 5:
                            response = SHOW_IP_ROUTE
                        else:
                            response = INVALID_CMD
                    elif norm_cmd == "show interfaces":
                        if priv >= 5:
                            response = SHOW_INTERFACES
                        else:
                            response = INVALID_CMD
                    elif norm_cmd == "show running-config":
                        if priv >= 15:
                            response = SHOW_RUNNING_CONFIG.replace("hostname Router", f"hostname {hostname}")
                        else:
                            response = INVALID_CMD
                    else:
                        response = INVALID_CMD

                    # Format response with \r\n
                    formatted_response = response.replace("\r\n", "\n").replace("\n", "\r\n")
                    channel.send(f"{formatted_response}\r\n{prompt}")

                elif char == "\x08" or char == "\x7f":  # Backspace
                    if len(buf) > 0:
                        buf = buf[:-1]
                        channel.send("\b \b")
                elif char == "\x03":  # Ctrl+C
                    buf = ""
                    channel.send(f"^C\r\n{prompt}")
                else:
                    buf += char
                    channel.send(char)  # Echo back character
    except Exception:
        pass
    finally:
        try:
            channel.close()
        except Exception:
            pass


def run_fake_ios_server(
    host: str = "0.0.0.0",
    port: int = 2222,
    stop_event: threading.Event = None,
    hostname: str = None,
):
    """Run Fake IOS SSH server."""
    actual_hostname = hostname or os.getenv("ROUTER_HOSTNAME") or "Router"
    actual_port = int(os.getenv("PORT", port))
    actual_host = os.getenv("HOST", host)

    host_key = get_or_create_host_key()
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((actual_host, actual_port))
    server_sock.listen(10)
    server_sock.settimeout(1.0)
    print(f"[*] Fake IOS [{actual_hostname}] SSH Server listening on {actual_host}:{actual_port}...")

    try:
        while stop_event is None or not stop_event.is_set():
            try:
                client_sock, addr = server_sock.accept()
            except socket.timeout:
                continue
            except Exception:
                break

            transport = paramiko.Transport(client_sock)
            transport.add_server_key(host_key)
            server = FakeIOSServerInterface()

            try:
                transport.start_server(server=server)
            except paramiko.SSHException:
                transport.close()
                continue

            # Wait for shell request
            chan = transport.accept(20)
            if chan is None:
                transport.close()
                continue

            server.event.wait(10)
            if not server.event.is_set():
                chan.close()
                transport.close()
                continue

            t = threading.Thread(
                target=handle_shell,
                args=(chan, server.username, server.priv, actual_hostname),
                daemon=True,
            )
            t.start()
    finally:
        server_sock.close()


if __name__ == "__main__":
    cli_port = int(sys.argv[1]) if len(sys.argv) > 1 else 2222
    run_fake_ios_server(port=cli_port)
