import socket, os, base64, hashlib
from network import protocol
from config.settings import DEFAULT_PORT

_running = False

def start(save_dir, on_incoming=None, on_progress=None, on_status=None, on_listening=None, port=None):
    global _running
    _running = True
    port = port or DEFAULT_PORT
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))
    sock.listen(1)
    actual_port = sock.getsockname()[1]
    if on_listening: on_listening(actual_port)
    if on_status: on_status(f"Waiting for sender...")
    try:
        conn, addr = sock.accept()
        if on_status: on_status(f"Sender connected: {addr[0]}")
        while _running:
            msg = protocol.recv_message(conn)
            if not msg: break
            if msg["type"] == "file_start":
                filename = msg["filename"]; fileid = msg["fileid"]
                approve = on_incoming(filename, msg["filesize"]) if on_incoming else True
                if approve:
                    protocol.send_message(conn, protocol.msg_file_approve("transfer", fileid))
                    chunks = {}
                    while True:
                        chunk_msg = protocol.recv_message(conn)
                        if not chunk_msg: break
                        if chunk_msg["type"] == "file_chunk":
                            chunks[chunk_msg["index"]] = base64.b64decode(chunk_msg["data"])
                            if on_progress: on_progress(filename, sum(len(v) for v in chunks.values()), msg["filesize"])
                        elif chunk_msg["type"] == "file_end":
                            out_path = os.path.join(save_dir, filename)
                            with open(out_path, "wb") as f:
                                for i in sorted(chunks): f.write(chunks[i])
                            if on_status: on_status(f"Saved: {filename}")
                            break
                else:
                    protocol.send_message(conn, protocol.msg_file_reject("transfer", fileid))
                    if on_status: on_status(f"Rejected: {filename}")
    except: pass
    finally: sock.close()

def stop():
    global _running
    _running = False
