"""
gui/technician_panel.py — TECHNICIAN side

Flow:
  1. Technician needs bot activation (beta = free until July 30, then 1 USDT = 5h)
  2. Client gives technician a session code (TG-XXXXXX)
  3. Technician enters code here → connects to client
  4. Receives USB data from client, can request screen share
  5. Admin section: generate/list access keys, open Telegram bot
"""
import threading
import webbrowser
import datetime

import toga
from toga.style import Pack

from admin import key_manager
from config import settings
from network import client as net_client

BETA_CUTOFF = datetime.date(2025, 7, 30)


def _is_beta():
    return datetime.date.today() <= BETA_CUTOFF


def _beta_notice():
    if _is_beta():
        days = (BETA_CUTOFF - datetime.date.today()).days
        return f"Beta active — FREE until July 30, 2025  ({days}d left)"
    return "Beta ended — 1 USDT = 5 hours  |  /register in bot to activate"


class TechnicianPanel:
    def __init__(self, app):
        self.app = app
        self._connected = False

        self.box = toga.Box(style=Pack(direction="column", padding=16,
                                       background_color="#0c0e13"))

        # ── Beta / activation notice ──────────────────────────────────────────
        notice_color = "#00ffb3" if _is_beta() else "#ff4444"
        self.beta_notice = toga.Label(
            _beta_notice(),
            style=Pack(font_size=10, color=notice_color,
                       background_color="#001a10" if _is_beta() else "#1a0000",
                       padding=6, padding_bottom=10, text_align="center")
        )
        self.box.add(self.beta_notice)

        # ── Header ───────────────────────────────────────────────────────────
        self.box.add(toga.Label(
            "TECHNICIAN MODE",
            style=Pack(font_size=13, font_weight="bold", color="#4a7090",
                       background_color="#0c0e13", padding_bottom=2)
        ))
        self.box.add(toga.Label(
            "Enter the session code from your client",
            style=Pack(font_size=10, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=10)
        ))

        # ── Session code input ───────────────────────────────────────────────
        self.code_input = toga.TextInput(
            placeholder="e.g. TG-ABC123",
            style=Pack(font_size=18, padding_bottom=10, width=280)
        )
        self.box.add(self.code_input)

        conn_row = toga.Box(style=Pack(direction="row", padding_bottom=10))
        conn_row.add(toga.Button(
            "Connect",
            on_press=self._connect,
            style=Pack(width=130, padding_right=8)
        ))
        conn_row.add(toga.Button(
            "Disconnect",
            on_press=self._disconnect,
            style=Pack(width=130)
        ))
        self.box.add(conn_row)

        # ── Status ───────────────────────────────────────────────────────────
        self.status_label = toga.Label(
            "Status: Not connected",
            style=Pack(color="#4a7090", background_color="#0c0e13",
                       padding_bottom=2)
        )
        self.client_label = toga.Label(
            "Client: —",
            style=Pack(color="#ffb347", background_color="#0c0e13",
                       padding_bottom=12)
        )
        self.box.add(self.status_label, self.client_label)

        # ── Screen share ─────────────────────────────────────────────────────
        screen_row = toga.Box(style=Pack(direction="row", padding_bottom=4))
        screen_row.add(toga.Button(
            "View Screen",
            on_press=self._request_screen,
            style=Pack(width=140, padding_right=8)
        ))
        screen_row.add(toga.Button(
            "Stop Screen",
            on_press=self._stop_screen,
            style=Pack(width=130)
        ))
        self.box.add(screen_row)

        self.screen_status = toga.Label(
            "Screen: not streaming",
            style=Pack(font_size=10, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=12)
        )
        self.box.add(self.screen_status)

        # ── Chat ─────────────────────────────────────────────────────────────
        self.box.add(toga.Label(
            "CHAT",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=4)
        ))
        self.chat_log = toga.MultilineTextInput(
            readonly=True,
            style=Pack(height=100, background_color="#080c14",
                       color="#e8ecf4", padding_bottom=6)
        )
        chat_row = toga.Box(style=Pack(direction="row", padding_bottom=14))
        self.chat_input = toga.TextInput(
            placeholder="Type a message for the client…",
            style=Pack(flex=1)
        )
        chat_row.add(self.chat_input)
        chat_row.add(toga.Button(
            "Send",
            on_press=self._send_chat,
            style=Pack(width=80, padding_left=8)
        ))
        self.box.add(self.chat_log, chat_row)

        # ── Admin section ────────────────────────────────────────────────────
        self.box.add(toga.Label(
            "─── ADMIN ───",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", padding_bottom=6,
                       text_align="center")
        ))

        admin_row = toga.Box(style=Pack(direction="row", padding_bottom=6))
        admin_row.add(toga.Button(
            "Generate Key",
            on_press=self._gen_key,
            style=Pack(width=130, padding_right=8)
        ))
        admin_row.add(toga.Button(
            "List Keys",
            on_press=self._list_keys,
            style=Pack(width=100)
        ))
        self.box.add(admin_row)

        self.key_label = toga.Label(
            "",
            style=Pack(font_size=11, color="#00ffb3",
                       background_color="#001a10", padding=6,
                       padding_bottom=10)
        )
        self.box.add(self.key_label)

        # ── Telegram activation button ────────────────────────────────────────
        self.box.add(toga.Button(
            "Activate / Get Key via Telegram",
            on_press=self._open_telegram_bot,
            style=Pack(width=260, padding_bottom=2)
        ))
        self.box.add(toga.Label(
            "/register in the bot → free beta access until July 30",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13")
        ))

    # ─────────────────────────────────────── connect / disconnect

    def _connect(self, widget):
        code = (self.code_input.value or "").strip().upper()
        if not code:
            self.status_label.text = "Status: Enter the client's session code first"
            return

        if not _is_beta():
            # Post-beta: remind to register first (enforcement added later)
            self.status_label.text = "Status: Connecting… (ensure bot activation)"

        self._connected = False
        self.status_label.text = "Status: Connecting…"
        threading.Thread(
            target=net_client.connect_via_code,
            kwargs={
                "code":            code,
                "name":            "Technician",
                "on_status":       self._on_status,
                "on_chat":         self._on_chat,
                "on_screen_frame": self._on_screen_frame,
            },
            daemon=True,
        ).start()

    def _disconnect(self, widget):
        net_client.disconnect()

    # ─────────────────────────────────────── callbacks (bg thread)

    def _on_status(self, status):
        self.status_label.text = f"Status: {status}"
        if status == "connected":
            self._connected = True
            self.client_label.text = "Client: connected — repair active"
        elif "disconnected" in status or "error" in status:
            self._connected = False
            self.client_label.text = "Client: —"
            self.screen_status.text = "Screen: not streaming"

    # ─────────────────────────────────────── screen

    def _request_screen(self, widget):
        if not self._connected:
            self.screen_status.text = "Screen: connect first"
            return
        net_client.request_screen()
        self.screen_status.text = "Screen: requesting…"

    def _stop_screen(self, widget):
        net_client.stop_screen()
        self.screen_status.text = "Screen: stopped"

    def _on_screen_frame(self, frame_b64, width, height):
        self.screen_status.text = f"Screen: live {width}×{height}"

    # ─────────────────────────────────────── chat

    def _on_chat(self, msg):
        self.chat_log.value += f"Client: {msg}\n"

    def _send_chat(self, widget):
        msg = (self.chat_input.value or "").strip()
        if not msg:
            return
        net_client.send_chat(msg)
        self.chat_log.value += f"You: {msg}\n"
        self.chat_input.value = ""

    # ─────────────────────────────────────── admin

    def _gen_key(self, widget):
        key = key_manager.generate_key(ttl_minutes=60)
        self.key_label.text = f"New key:  {key}"

    def _list_keys(self, widget):
        keys = key_manager.list_keys()
        if not keys:
            self.key_label.text = "No active keys"
            return
        lines = [f"{k['key']}  (exp {k['expires_in']}s)" for k in keys[:6]]
        self.key_label.text = "\n".join(lines)

    def _open_telegram_bot(self, widget):
        username = (settings.TELEGRAM_BOT_USERNAME or "").strip()
        if username:
            # Deep-link straight to the bot — /register auto-activates during beta
            webbrowser.open(f"https://t.me/{username}?start=register")
        else:
            self.key_label.text = (
                "Bot username not set.\n"
                "Set TECHGUY_BOT_USERNAME env var or config/settings.py\n"
                "then restart the app."
            )
