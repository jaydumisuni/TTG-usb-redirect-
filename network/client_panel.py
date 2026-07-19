import threading

import toga
from toga.style import Pack

from network import client
from usbio import usb_reader


class ClientPanel:
    def __init__(self, app):
        self.app = app
        self._device_info = None

        self.box = toga.Box(style=Pack(direction="column", padding=24))

        self.box.add(toga.Label(
            "Enter the code from your technician",
            style=Pack(font_size=11, color="#4a7090", background_color="#0c0e13", padding_bottom=8)
        ))

        # Big code input — the only thing the client needs to type
        self.code_input = toga.TextInput(
            placeholder="e.g. TG-ABC123",
            style=Pack(font_size=18, padding_bottom=16, width=300)
        )
        self.box.add(self.code_input)

        self.device_label = toga.Label(
            "Device: Not detected",
            style=Pack(color="#4a7090", background_color="#0c0e13", padding_bottom=4)
        )
        self.status_label = toga.Label(
            "Status: Waiting",
            style=Pack(color="#4a7090", background_color="#0c0e13", padding_bottom=16)
        )
        self.box.add(self.device_label, self.status_label)

        btn_row = toga.Box(style=Pack(direction="row", padding_bottom=16))
        btn_row.add(toga.Button(
            "Connect",
            on_press=self._start,
            style=Pack(padding_right=8, width=140)
        ))
        btn_row.add(toga.Button(
            "Stop",
            on_press=self._stop,
            style=Pack(width=100)
        ))
        self.box.add(btn_row)

        self.box.add(toga.Label(
            "CHAT",
            style=Pack(font_size=9, color="#4a7090", background_color="#0c0e13", padding_bottom=4)
        ))
        self.chat_log = toga.MultilineTextInput(
            readonly=True,
            style=Pack(height=140, background_color="#080c14", color="#e8ecf4", padding_bottom=8)
        )
        self.chat_input = toga.TextInput(
            placeholder="Type a message...",
            style=Pack(flex=1, padding_bottom=8)
        )
        chat_send_row = toga.Box(style=Pack(direction="row"))
        chat_send_row.add(self.chat_input)
        chat_send_row.add(toga.Button(
            "Send",
            on_press=self._send_chat,
            style=Pack(width=80, padding_left=8)
        ))
        self.box.add(self.chat_log, chat_send_row)

    # ---------------------------------------------------------------- connect

    def _start(self, widget):
        code = (self.code_input.value or "").strip()
        if not code:
            self.status_label.text = "Status: Enter the code from your technician"
            return

        # Auto-detect device
        info = usb_reader.detect()
        if not info:
            self.status_label.text = "Status: No USB device found"
            return
        self._device_info = info
        self.device_label.text = f"Device: {info['name']}"
        self.status_label.text = "Status: Connecting..."

        threading.Thread(
            target=client.connect_via_code,
            kwargs={
                "code": code,
                "name": "Client",
                "device_info": info,
                "on_status": self._on_status,
                "on_chat": self._on_chat,
            },
            daemon=True,
        ).start()

    def _stop(self, widget):
        usb_reader.stop_stream()
        client.disconnect()
        self.status_label.text = "Status: Stopped"

    # ---------------------------------------------------------------- callbacks

    def _on_status(self, status):
        self.status_label.text = f"Status: {status}"
        if status == "redirect_active":
            self.status_label.text = "Repair in progress — awaiting instructions"
            usb_reader.start_stream(
                on_data=self._send_usb_data,
                device_info=self._device_info
            )
        elif status in ("disconnected", "stopped"):
            usb_reader.stop_stream()

    def _send_usb_data(self, payload_b64):
        try:
            client.send_usb(payload_b64)
        except Exception:
            pass

    def _on_chat(self, msg):
        self.chat_log.value += f"Technician: {msg}\n"

    def _send_chat(self, widget):
        msg = (self.chat_input.value or "").strip()
        if not msg:
            return
        self.chat_log.value += f"You: {msg}\n"
        self.chat_input.value = ""
        threading.Thread(target=client.send_chat, args=(msg,), daemon=True).start()
