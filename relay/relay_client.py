import urllib.request, json, threading, time

RELAY_URL = "https://robust-peace-production-0630.up.railway.app"

def register(port, public_ip=""):
    data = json.dumps({"port": port, "public_ip": public_ip}).encode()
    req = urllib.request.Request(f"{RELAY_URL}/register", data=data,
          headers={"Content-Type":"application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())["code"]

def resolve(code):
    with urllib.request.urlopen(f"{RELAY_URL}/resolve/{code}", timeout=10) as r:
        data = json.loads(r.read())
        return data["host"], data["port"]

def heartbeat(code):
    data = json.dumps({"code": code}).encode()
    req = urllib.request.Request(f"{RELAY_URL}/heartbeat", data=data,
          headers={"Content-Type":"application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
    except: pass

def unregister(code):
    data = json.dumps({"code": code}).encode()
    req = urllib.request.Request(f"{RELAY_URL}/unregister", data=data,
          headers={"Content-Type":"application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
    except: pass

def start_heartbeat(code, interval=30):
    def _loop():
        while True:
            time.sleep(interval)
            heartbeat(code)
    threading.Thread(target=_loop, daemon=True).start()
