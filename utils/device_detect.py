import subprocess


def is_rooted():
    try:
        result = subprocess.run(["su", "-c", "id"], capture_output=True, timeout=3)
        return b"uid=0" in result.stdout
    except Exception:
        return False


def require_root():
    if not is_rooted():
        raise PermissionError("Root access required for Technician Mode on Android")
