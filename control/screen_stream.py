import threading, time, socket
from network import protocol
from control import screen_capture

_streaming = False
_sock = None

def start_stream(sock, fps=15):
    global _streaming, _sock
    _streaming = True
    _sock = sock
    threading.Thread(target=_stream_loop, args=(fps,), daemon=True).start()

def stop_stream():
    global _streaming
    _streaming = False

def _stream_loop(fps):
    interval = 1.0 / fps
    while _streaming and _sock:
        try:
            frame_b64, w, h = screen_capture.capture_frame()
            msg = {"type": "screen_frame", "session_id": "control",
                   "frame": frame_b64, "width": w, "height": h}
            protocol.send_message(_sock, msg)
            time.sleep(interval)
        except: break
