import pyautogui

pyautogui.FAILSAFE = True

def handle_input_event(msg):
    try:
        event_type = msg.get("event")
        if event_type == "mouse_move":
            pyautogui.moveTo(msg["x"], msg["y"])
        elif event_type == "mouse_click":
            pyautogui.click(msg["x"], msg["y"], button=msg.get("button","left"))
        elif event_type == "mouse_scroll":
            pyautogui.scroll(msg.get("amount", 1), x=msg["x"], y=msg["y"])
        elif event_type == "key_press":
            pyautogui.press(msg["key"])
        elif event_type == "key_type":
            pyautogui.write(msg["text"], interval=0.01)
    except: pass
