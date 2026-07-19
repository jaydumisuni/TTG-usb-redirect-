"""
network/relay_client.py
Handles registering with the TechGuy relay server and resolving codes.
The relay server is a small HTTP service deployed on Railway.app.

Technician side:
  - register(port)  → returns "TG-XXXXXX" code
  - heartbeat(code) → keeps the registration alive
  - unregister(code)

Client side:
  - resolve(code)   → returns (host, port) or raises

"""

import json
import threading
import time
import urllib.request
import urllib.error
from typing import Optional, Tuple

from config.settings import RELAY_URL

_heartbeat_thread: Optional[threading.Thread] = None
_heartbeat_stop = threading.Event()


class RelayError(Exception):
    pass


def register(local_port: int, public_ip: str = "", label: str = "client") -> str:
    """
    Register with the relay server (CLIENT side — always free).
    Returns the TG-XXXXXX session code.
    label: optional display name shown in admin stats.
    """
    payload = json.dumps({
        "port": local_port,
        "public_ip": public_ip,
        "label": label,
    }).encode()

    try:
        req = urllib.request.Request(
            f"{RELAY_URL}/register",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            code = data.get("code")
            if not code:
                raise RelayError("Relay server returned no code")
            return code
    except urllib.error.URLError as e:
        raise RelayError(f"Cannot reach relay server: {e.reason}") from e
    except Exception as e:
        raise RelayError(str(e)) from e


def resolve(code: str) -> Tuple[str, int]:
    """
    Resolve a TG-XXXXXX code to (host, port).
    Raises RelayError if not found.
    """
    code = code.strip().upper()
    try:
        url = f"{RELAY_URL}/resolve/{urllib.parse.quote(code)}"
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            host = data.get("host")
            port = data.get("port")
            if not host or not port:
                raise RelayError(f"Code {code} not found or expired")
            return host, int(port)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RelayError(f"Code '{code}' not found. It may have expired.") from e
        raise RelayError(f"Relay error {e.code}") from e
    except urllib.error.URLError as e:
        raise RelayError(f"Cannot reach relay server: {e.reason}") from e
    except RelayError:
        raise
    except Exception as e:
        raise RelayError(str(e)) from e


def unregister(code: str) -> None:
    """Best-effort unregistration."""
    stop_heartbeat()
    try:
        payload = json.dumps({"code": code}).encode()
        req = urllib.request.Request(
            f"{RELAY_URL}/unregister",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def start_heartbeat(code: str, interval: int = 25) -> None:
    """Start a background thread that sends heartbeats to keep the code alive."""
    global _heartbeat_thread, _heartbeat_stop

    stop_heartbeat()
    _heartbeat_stop.clear()

    def _beat():
        while not _heartbeat_stop.wait(interval):
            try:
                payload = json.dumps({"code": code}).encode()
                req = urllib.request.Request(
                    f"{RELAY_URL}/heartbeat",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=5)
            except Exception:
                pass

    _heartbeat_thread = threading.Thread(target=_beat, daemon=True, name="relay-heartbeat")
    _heartbeat_thread.start()


def stop_heartbeat() -> None:
    global _heartbeat_stop
    _heartbeat_stop.set()


# Fix missing import
import urllib.parse
