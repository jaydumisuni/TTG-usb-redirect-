import hashlib, os, socket, uuid

def get_machine_uid() -> str:
    cache_path = os.path.join(os.path.expanduser('~'), '.techguytool', 'machine_uid')
    try:
        if os.path.exists(cache_path):
            with open(cache_path) as f:
                uid = f.read().strip()
                if uid and len(uid) == 16:
                    return uid
    except Exception:
        pass
    parts = []
    try: parts.append(socket.gethostname())
    except Exception: pass
    try: parts.append(str(uuid.getnode()))
    except Exception: pass
    try:
        import platform
        parts.append(platform.node())
        parts.append(platform.processor())
    except Exception: pass
    raw = '|'.join(parts) or 'fallback-unknown'
    uid = hashlib.sha256(raw.encode()).hexdigest()[:16].upper()
    try:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        with open(cache_path, 'w') as f: f.write(uid)
    except Exception: pass
    return uid
