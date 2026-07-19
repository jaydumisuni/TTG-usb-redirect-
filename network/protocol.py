import json
import socket
import struct

from config.settings import PROTOCOL_V


def send_message(sock, msg):
    data = json.dumps(msg).encode()
    sock.sendall(struct.pack(">I", len(data)) + data)


def recv_message(sock):
    try:
        raw = _recv_bytes(sock, 4)
        if not raw:
            return None
        length = struct.unpack(">I", raw)[0]
        data = _recv_bytes(sock, length)
        return json.loads(data.decode())
    except socket.timeout:
        raise
    except Exception:
        return None


def _recv_bytes(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def build_message(msg_type, session_id="", **kwargs):
    msg = {"type": msg_type, "version": PROTOCOL_V, "session_id": session_id}
    msg.update({key: value for key, value in kwargs.items() if value is not None})
    return msg


def msg_connect(session_id, name, device, device_id, auth_key=None):
    return build_message(
        "connect",
        session_id,
        name=name,
        device=device,
        device_id=device_id,
        auth_key=auth_key,
    )


def msg_disconnect(session_id, reason="user_ended"):
    return build_message("disconnect", session_id, reason=reason)


def msg_usb_data(session_id, payload):
    return build_message("usb_data", session_id, payload=payload)


def msg_status(session_id, code, text=None):
    return build_message("status", session_id, code=code, text=text)


def msg_chat(session_id, sender=None, text=None):
    if text is None:
        text = sender if sender is not None else ""
        sender = session_id
        session_id = ""
    return build_message("chat", session_id, sender=sender, text=text)


def msg_file_start(session_id, filename, filesize, fileid):
    return build_message("file_start", session_id, filename=filename, filesize=filesize, fileid=fileid)


def msg_file_chunk(session_id, fileid, chunk_index, data_b64):
    return build_message("file_chunk", session_id, fileid=fileid, index=chunk_index, data=data_b64)


def msg_file_end(session_id, fileid, checksum):
    return build_message("file_end", session_id, fileid=fileid, checksum=checksum)


def msg_file_approve(session_id, fileid):
    return build_message("file_approve", session_id, fileid=fileid)


def msg_file_reject(session_id, fileid):
    return build_message("file_reject", session_id, fileid=fileid)
