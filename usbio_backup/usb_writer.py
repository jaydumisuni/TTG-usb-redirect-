import base64
import subprocess
import sys

from utils import logger

_sessions = {}   # session_id -> subprocess handle


def start_session(session_id):
    """Launch the appropriate engine for this OS."""
    if session_id in _sessions:
        return _sessions[session_id]

    if sys.platform == "win32":
        popen_kwargs = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
        }
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        try:
            proc = subprocess.Popen(["usbipd", "attach", "--remote", "127.0.0.1"], **popen_kwargs)
        except FileNotFoundError:
            logger.error("usbipd is not installed or not available on PATH")
            _sessions[session_id] = None
            return None

        _sessions[session_id] = proc
        logger.info(f"usbipd-win started for session {session_id}")
        return proc

    if sys.platform == "darwin":
        logger.warn("USB redirect engine is not implemented for macOS yet")
    else:
        logger.warn(f"USB redirect engine is not implemented for {sys.platform}")

    _sessions[session_id] = None
    return None


def write(session_id, payload_b64):
    """Feed a USB/IP packet to the engine."""
    proc = _sessions.get(session_id)
    if not proc or not proc.stdin:
        return

    raw = base64.b64decode(payload_b64)
    proc.stdin.write(raw)
    proc.stdin.flush()


def stop_session(session_id):
    proc = _sessions.pop(session_id, None)
    if proc:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
        finally:
            for stream_name in ("stdin", "stdout", "stderr"):
                stream = getattr(proc, stream_name, None)
                if stream:
                    stream.close()
        logger.info(f"Session {session_id} engine stopped")


end_session = stop_session
