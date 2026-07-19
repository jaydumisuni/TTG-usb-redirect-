import socket
import threading

from network import protocol
from network import relay_client as _relay
from usbio import usb_writer
from utils import logger

_sock       = None
_on_chat    = None
_session_id = None


# ─────────────────────────────────────────── public API

def connect_via_code(code, name="Technician", on_status=None,
                     on_chat=None, on_screen_frame=None):
    """
    Technician connects to a client using the relay session code.
    Receives USB data (writes to virtual device) and optional screen frames.
    Runs to completion in the calling thread — call from a daemon thread.
    """
    global _sock, _on_chat, _session_id
    _on_chat = on_chat
    _session_id = f"tech-{name}"

    # 1. Resolve code → (host, port)
    try:
        if on_status:
            on_status("resolving…")
        host, port = _relay.resolve(code)
        logger.info(f"Resolved {code} → {host}:{port}")
    except _relay.RelayError as exc:
        if on_status:
            on_status(f"error: {exc}")
        return

    # 2. Connect
    try:
        _sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _sock.settimeout(10)
        _sock.connect((host, port))
        _sock.settimeout(None)

        # Handshake: tell the client who we are
        protocol.send_message(_sock, protocol.msg_connect(
            _session_id, name, "TechnicianPC", ""
        ))

        if on_status:
            on_status("connected")

        # Prepare USB write session
        usb_writer.start_session(_session_id)

        # 3. Message loop
        _sock.settimeout(5)
        while True:
            try:
                msg = protocol.recv_message(_sock)
                if not msg:
                    break
                t = msg.get("type")
                if t == "disconnect":
                    break
                elif t == "chat":
                    if _on_chat:
                        _on_chat(msg.get("text", ""))
                elif t == "usb_data":
                    usb_writer.write(_session_id, msg.get("payload", ""))
                elif t == "screen_frame":
                    if on_screen_frame:
                        on_screen_frame(
                            msg.get("frame", ""),
                            msg.get("width", 0),
                            msg.get("height", 0),
                        )
            except socket.timeout:
                continue
            except Exception:
                break

    except Exception as exc:
        if on_status:
            on_status(f"error: {exc}")
    finally:
        usb_writer.stop_session(_session_id)
        try:
            if _sock:
                _sock.close()
        except Exception:
            pass
        _sock = None
        if on_status:
            on_status("disconnected")


def send_chat(msg):
    global _sock
    if _sock:
        try:
            protocol.send_message(_sock, protocol.msg_chat("technician", msg))
        except Exception:
            pass


def request_screen():
    global _sock
    if _sock:
        try:
            protocol.send_message(_sock, {"type": "screen_request"})
        except Exception:
            pass


def stop_screen():
    global _sock
    if _sock:
        try:
            protocol.send_message(_sock, {"type": "screen_stop"})
        except Exception:
            pass


def disconnect():
    global _sock
    if _sock:
        try:
            protocol.send_message(_sock, protocol.msg_disconnect("technician"))
        except Exception:
            pass
        try:
            _sock.close()
        except Exception:
            pass
        _sock = None


# ─── legacy send_usb kept so old imports don't break ──────────────────────────
def send_usb(payload_b64):
    pass


# ─── legacy connect kept for backward compat ──────────────────────────────────
def connect(host=None, port=None, tg_code=None, name="Client",
            device_info=None, on_status=None, on_chat=None):
    global _sock, _on_chat
    _on_chat = on_chat
    device_info = device_info or {}
    try:
        if tg_code:
            if on_status:
                on_status("resolving…")
            host, port = _relay.resolve(tg_code)
        _sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _sock.settimeout(10)
        _sock.connect((host, port))
        _sock.settimeout(None)
        if on_status:
            on_status("connected")
        protocol.send_message(_sock, protocol.msg_connect(
            "client-session", name,
            device_info.get("name", "Unknown"),
            device_info.get("id", ""),
        ))
        if on_status:
            on_status("redirect_active")
        _sock.settimeout(5)
        while True:
            try:
                msg = protocol.recv_message(_sock)
                if not msg:
                    break
                if msg.get("type") == "disconnect":
                    break
                elif msg.get("type") == "chat":
                    if _on_chat:
                        _on_chat(msg.get("text", ""))
            except socket.timeout:
                continue
            except Exception:
                break
    except Exception as exc:
        if on_status:
            on_status(f"error: {exc}")
    finally:
        try:
            if _sock:
                _sock.close()
        except Exception:
            pass
        _sock = None
        if on_status:
            on_status("disconnected")
