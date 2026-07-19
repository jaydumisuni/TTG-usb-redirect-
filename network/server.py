"""
network/server.py — CLIENT side

The CLIENT app is the TCP server:
  1. Registers with relay (always free) → gets TG-XXXXXX code
  2. Shows code to user → they share it with the technician
  3. Listens for the technician to connect
  4. Streams the client's physical USB device TO the technician
  5. Handles screen-share requests from the technician

The TECHNICIAN enters the code and connects via network/client.py.
"""
import socket
import threading

from config.settings import DEFAULT_HOST, DEFAULT_PORT, STATUS_ACTIVE, STATUS_DISCONNECTED
from network import protocol
from network import relay_client as _relay
from core import session_manager
from usbio import usb_reader          # CLIENT reads physical USB → sends to tech
from control import screen_stream
from utils import logger

_running     = False
_conn        = None
_on_chat_cb  = None
_tg_code     = None
_device_info = None
_state_lock  = threading.Lock()


# ─────────────────────────────────────── public API

def start_with_code(on_client_event=None, on_chat=None, on_code=None):
    """
    Register with relay (always free for client) → get session code → listen.
    on_code(code, method) is called from a background thread once code is ready.
    """
    global _running, _on_chat_cb
    with _state_lock:
        if _running:
            return
        _running    = True
        _on_chat_cb = on_chat

    threading.Thread(
        target=_setup,
        args=(on_client_event, on_code),
        daemon=True,
        name="client-server-setup",
    ).start()


def stop():
    global _running, _tg_code, _conn
    with _state_lock:
        _running = False

    screen_stream.stop_stream()
    usb_reader.stop_stream()

    if _tg_code:
        _relay.unregister(_tg_code)
        _relay.stop_heartbeat()
        _tg_code = None

    if _conn:
        try:
            _conn.close()
        except OSError:
            pass
        _conn = None


def send_chat(msg):
    if _conn and msg:
        try:
            protocol.send_message(_conn, protocol.msg_chat("server", msg))
        except OSError:
            pass


def get_code():
    return _tg_code


def set_device_info(info):
    global _device_info
    _device_info = info


# ─────────────────────────────────────── internal

def _setup(on_client_event, on_code):
    global _tg_code

    try:
        code = _relay.register(DEFAULT_PORT, label="client")
        _tg_code = code
        _relay.start_heartbeat(code)
        logger.info(f"Relay code: {code}")
        if on_code:
            on_code(code, "relay")
    except Exception as exc:
        logger.error(f"Relay registration failed: {exc}")
        if on_code:
            on_code(None, "error")
        with _state_lock:
            _running = False
        return

    _listen(on_client_event)


def _listen(on_client_event):
    global _conn
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((DEFAULT_HOST, DEFAULT_PORT))
        sock.listen(5)
        sock.settimeout(2)
        logger.info(f"Listening on {DEFAULT_HOST}:{DEFAULT_PORT}")
        while _running:
            try:
                conn, addr = sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            with _state_lock:
                if not _running:
                    try:
                        conn.close()
                    except OSError:
                        pass
                    break
                _conn = conn

            threading.Thread(
                target=_handle_technician,
                args=(conn, addr, on_client_event),
                daemon=True,
                name="tech-handler",
            ).start()

    except Exception as exc:
        logger.error(f"Listen error: {exc}")
    finally:
        try:
            sock.close()
        except OSError:
            pass


def _handle_technician(conn, addr, on_event):
    global _conn
    session_id = None
    try:
        msg = protocol.recv_message(conn)
        if not msg or msg.get("type") != "connect":
            return

        session_id = session_manager.create_session(
            msg.get("name", "Technician"),
            msg.get("device", "TechnicianPC"),
            msg.get("device_id", ""),
            addr[0],
        )
        session_manager.set_status(session_id, STATUS_ACTIVE)
        sess = session_manager.get_session(session_id) or {}

        if on_event:
            on_event("connected", {"name": sess.get("name"), "device": sess.get("device")})

        # Stream the client's physical USB device TO the technician
        def _send_usb(payload_b64):
            try:
                protocol.send_message(conn, protocol.msg_usb_data(session_id, payload_b64))
            except OSError:
                usb_reader.stop_stream()

        usb_reader.start_stream(on_data=_send_usb, device_info=_device_info)

        conn.settimeout(5)
        while _running:
            try:
                msg = protocol.recv_message(conn)
                if not msg:
                    break
                t = msg.get("type")
                if t == "disconnect":
                    break
                elif t == "chat":
                    if _on_chat_cb:
                        _on_chat_cb(msg.get("text", ""))
                elif t == "screen_request":
                    screen_stream.start_stream(conn)
                elif t == "screen_stop":
                    screen_stream.stop_stream()
            except socket.timeout:
                continue
            except OSError:
                break

    except Exception as exc:
        logger.error(f"Tech handler error: {exc}")
    finally:
        usb_reader.stop_stream()
        screen_stream.stop_stream()
        if session_id:
            session_manager.set_status(session_id, STATUS_DISCONNECTED)
            if on_event:
                on_event("disconnected", {"name": "", "device": ""})
        try:
            conn.close()
        except OSError:
            pass
        with _state_lock:
            if _conn is conn:
                _conn = None
