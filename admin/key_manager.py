import random
import string
import time

_keys = {}


def generate_key(ttl_minutes=60):
    key = "TK-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    _keys[key] = {"created": time.time(), "ttl": ttl_minutes * 60, "used": 0}
    return key


def validate_key(key):
    if key not in _keys:
        return False

    key_info = _keys[key]
    if time.time() - key_info["created"] > key_info["ttl"]:
        del _keys[key]
        return False

    key_info["used"] += 1
    return True


def revoke_key(key):
    _keys.pop(key, None)


def list_keys():
    now = time.time()
    return [
        {
            "key": key,
            "used": data["used"],
            "expires_in": max(0, int(data["ttl"] - (now - data["created"]))),
        }
        for key, data in _keys.items()
    ]
