import datetime

def _out(level, msg):
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{level}] {msg}")

def info(msg):  _out("INFO",  msg)
def error(msg): _out("ERROR", msg)
def log(msg):   _out("LOG",   msg)
def warn(msg):  _out("WARN",  msg)
