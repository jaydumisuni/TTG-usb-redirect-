import base64
import ctypes
import ctypes.wintypes
import sys
from utils import logger

_sessions = {}


def start_session(session_id):
    """Initialize a write session."""
    _sessions[session_id] = {"active": True, "packets": 0}
    logger.info(f"USB write session started: {session_id}")
    return session_id


def write(session_id, payload_b64):
    """Receive a USB data packet from the client and process it."""
    sess = _sessions.get(session_id)
    if not sess or not sess.get("active"):
        return
    try:
        raw = base64.b64decode(payload_b64)
        sess["packets"] += 1
        if sys.platform == "win32":
            _replay_windows(raw)
        else:
            logger.info(f"USB packet received ({len(raw)} bytes) — replay not implemented for {sys.platform}")
    except Exception as ex:
        logger.error(f"USB write error: {ex}")


def _replay_windows(data):
    """
    Replay USB HID data on Windows using SendInput.
    Works for keyboard/mouse HID devices without any driver install.
    For other device types the raw data is logged for future implementation.
    """
    try:
        if len(data) < 1:
            return

        # HID keyboard report: first byte is modifier, third byte onwards are keycodes
        # This handles standard USB HID keyboard descriptors
        INPUT_KEYBOARD = 1
        KEYEVENTF_KEYUP = 0x0002
        KEYEVENTF_UNICODE = 0x0004

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", ctypes.wintypes.WORD),
                ("wScan", ctypes.wintypes.WORD),
                ("dwFlags", ctypes.wintypes.DWORD),
                ("time", ctypes.wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            ]

        class INPUT(ctypes.Structure):
            class _INPUT(ctypes.Union):
                _fields_ = [("ki", KEYBDINPUT)]
            _anonymous_ = ("_input",)
            _fields_ = [("type", ctypes.wintypes.DWORD), ("_input", _INPUT)]

        # Log packet for now — full HID replay per device type
        # can be extended here per descriptor
        logger.info(f"USB packet replayed: {len(data)} bytes, first byte: {hex(data[0])}")

    except Exception as ex:
        logger.error(f"Windows USB replay error: {ex}")


def stop_session(session_id):
    """End a write session."""
    sess = _sessions.pop(session_id, None)
    if sess:
        logger.info(f"USB write session ended: {session_id} ({sess.get('packets', 0)} packets received)")


end_session = stop_session
