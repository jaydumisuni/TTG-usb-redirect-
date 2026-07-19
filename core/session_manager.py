import uuid
from datetime import datetime, timezone
from config.settings import STATUS_CONNECTING

_sessions = {}      # session_id → session dict
_counter  = 0       # for display_id only

def create_session(name, device, device_id, ip):
    global _counter
    _counter += 1
    session_id = str(uuid.uuid4())
    _sessions[session_id] = {
        "session_id":   session_id,
        "display_id":   f"#{_counter:03d}",
        "name":         name,
        "device":       device,
        "device_id":    device_id,
        "status":       STATUS_CONNECTING,
        "connected_at": datetime.now(timezone.utc).isoformat(),
        "ip":           ip,
    }
    return session_id

def get_session(session_id): return _sessions.get(session_id)
def set_status(session_id, status):
    if session_id in _sessions: _sessions[session_id]["status"] = status
def remove_session(session_id): _sessions.pop(session_id, None)
def all_sessions(): return list(_sessions.values())
