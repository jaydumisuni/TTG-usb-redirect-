import threading

import toga
from toga.style import Pack

from network import server
from usbio import usb_reader


class ClientPanel:
    def __init__(self, app):
        self.app = app
        self._session_code = None

        self.box = toga.Box(style=Pack(direction="column", padding=20,
                                       background_color="#0c0e13"))

        # ── Header ──────────────────────────────────────────────────────────
        self.box.add(toga.Label(
            "CLIENT MODE",
            style=Pack(font_size=13, font_weight="bold", color="#4a7090",
                       background_color="#0c0e13", padding_bottom=2)
        ))
        self.box.add(toga.Label(
            "Share your session code with the technician",
            style=Pack(font_size=10, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=16)
        ))

        # ── Big session-code display ─────────────────────────────────────────
        self.code_label = toga.Label(
            "Getting code…",
            style=Pack(font_size=32, font_weight="bold", color="#00e5ff",
                       background_color="#080c14", padding=14,
                       text_align="center")
        )
        self.code_hint = toga.Label(
            "Starting — please wait",
            style=Pack(font_size=10, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=10,
                       text_align="center")
        )
        self.box.add(self.code_label, self.code_hint)

        # ── Repair-in-progress banner (hidden until technician connects) ─────
        self.repair_banner = toga.Label(
            "",
            style=Pack(font_size=14, font_weight="bold", color="#00ffb3",
                       background_color="#001f14", padding=10,
                       text_align="center")
        )
        self.box.add(self.repair_banner)

        # ── Status ──────────────────────────────────────────────────────────
        self.status_label = toga.Label(
            "Status: Starting server…",
            style=Pack(color="#4a7090", background_color="#0c0e13",
                       padding_bottom=12)
        )
        self.box.add(self.status_label)

        # ── Buttons ──────────────────────────────────────────────────────────
        btn_row = toga.Box(style=Pack(direction="row", padding_bottom=16))
        btn_row.add(toga.Button(
            "Stop Session",
            on_press=self._stop,
            style=Pack(width=160, padding_right=8)
        ))
        btn_row.add(toga.Button(
            "Restart",
            on_press=self._restart,
            style=Pack(width=100)
        ))
        self.box.add(btn_row)

        # ── Chat ─────────────────────────────────────────────────────────────
        self.box.add(toga.Label(
            "CHAT",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=4)
        ))
        self.chat_log = toga.MultilineTextInput(
            readonly=True,
            style=Pack(height=140, background_color="#080c14",
                       color="#e8ecf4", padding_bottom=8)
        )
        chat_row = toga.Box(style=Pack(direction="row"))
        self.chat_input = toga.TextInput(
            placeholder="Type a message…",
            style=Pack(flex=1)
        )
        chat_row.add(self.chat_input)
        chat_row.add(toga.Button(
            "Send",
            on_press=self._send_chat,
            style=Pack(width=80, padding_left=8)
        ))
        self.box.add(self.chat_log, chat_row)

        # Auto-start
        self._start_server()

    # ─────────────────────────────────────────────────── server lifecycle

    def _start_server(self):
        self.status_label.text = "Status: Registering with relay…"
        self.code_label.text = "Getting code…"
        self.code_hint.text = "Please wait"
        server.start_with_code(
            on_client_event=self._on_client_event,
            on_chat=self._on_chat,
            on_code=self._on_code_ready,
        )

    def _stop(self, widget):
        server.stop()
        usb_reader.stop_stream()
        self._session_code = None
        self.code_label.text = "──────────"
        self.code_hint.text = "Press Restart to begin a new session"
        self.repair_banner.text = ""
        self.status_label.text = "Status: Stopped"

    def _restart(self, widget):
        server.stop()
        usb_reader.stop_stream()
        self.repair_banner.text = ""
        self._start_server()

    # ─────────────────────────────────────────────────── callbacks (bg thread)

    def _on_code_ready(self, code, method):
        self._session_code = code
        if not code or method == "error":
            self.code_label.text = "NO CODE"
            self.code_hint.text = "Could not reach relay — check your connection"
            self.status_label.text = "Status: Relay unreachable"
        else:
            self.code_label.text = code
            self.code_hint.text = "Give this code to your technician"
            self.status_label.text = "Status: Waiting for technician…"

    def _on_client_event(self, event, session):
        if event == "connected":
            tech = session.get("name", "Technician")
            self.status_label.text = f"Status: {tech} is connected"
            self.repair_banner.text = "  ★  REPAIR IN PROGRESS  ★  "
        else:
            self.status_label.text = "Status: Technician disconnected"
            self.repair_banner.text = ""
            if self._session_code:
                self.code_hint.text = "Waiting for next connection…"

    def _on_chat(self, msg):
        self.chat_log.value += f"Technician: {msg}\n"

    def _send_chat(self, widget):
        msg = (self.chat_input.value or "").strip()
        if not msg:
            return
        self.chat_log.value += f"You: {msg}\n"
        self.chat_input.value = ""
        threading.Thread(target=server.send_chat, args=(msg,), daemon=True).start()
