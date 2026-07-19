import socket, os, base64, hashlib, uuid
from network import protocol
from relay import relay_client
from config.settings import DEFAULT_PORT

CHUNK_SIZE = 65536

def send_files(host=None, files=None, tg_code=None, port=None, on_progress=None, on_status=None):
    files = files or []
    try:
        if tg_code:
            if on_status: on_status("resolving...")
            host, port = relay_client.resolve(tg_code)
        port = port or DEFAULT_PORT
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)
        sock.connect((host, port))
        sock.settimeout(None)
        if on_status: on_status("connected")
        for filepath in files:
            filename = os.path.basename(filepath)
            filesize = os.path.getsize(filepath)
            fileid = str(uuid.uuid4())[:8]
            protocol.send_message(sock, protocol.msg_file_start("transfer", filename, filesize, fileid))
            resp = protocol.recv_message(sock)
            if not resp or resp.get("type") != "file_approve":
                if on_status: on_status(f"Rejected: {filename}"); continue
            checksum = hashlib.md5()
            sent = 0; idx = 0
            with open(filepath, "rb") as f:
                while True:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk: break
                    checksum.update(chunk)
                    data_b64 = base64.b64encode(chunk).decode()
                    protocol.send_message(sock, protocol.msg_file_chunk("transfer", fileid, idx, data_b64))
                    sent += len(chunk); idx += 1
                    if on_progress: on_progress(filename, sent, filesize)
            protocol.send_message(sock, protocol.msg_file_end("transfer", fileid, checksum.hexdigest()))
            if on_status: on_status(f"Sent: {filename}")
        sock.close()
    except Exception as e:
        if on_status: on_status(f"Error: {e}")
