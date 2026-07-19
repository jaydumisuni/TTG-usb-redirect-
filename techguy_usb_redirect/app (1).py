import toga
from toga.style import Pack
import threading, os, random, socket, string, json, datetime, webbrowser
import urllib.request as _urllib_req
from admin import key_manager
from config.settings import ACCESS_KEY_TTL_MINUTES, DEFAULT_PORT, RELAY_URL
from network import server, client
from transfer import receiver, sender
from usbio import usb_reader
from utils import messenger
from utils.machine_id import get_machine_uid

_TECH_CFG = os.path.join(os.path.expanduser("~"), ".techguytool", "tech_config.json")
_BETA_CUTOFF = datetime.date(2025, 7, 30)

RESOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources")


def gen_id():
    return "TG-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def get_share_host():
    try:
        host = socket.gethostbyname(socket.gethostname())
        if host and not host.startswith("127."):
            return host
    except OSError:
        pass
    return "127.0.0.1"


SESSION_ID = gen_id()


class TechGuyApp(toga.App):
    def startup(self):
        self.transfer_files = []
        self.transfer_save_dir = os.path.expanduser("~")
        self.tech_delivery_channel_value = "Manual"
        self.main_window = toga.MainWindow(title="TECHGUYTOOL REDIRECT")
        self.main_window.size = (860, 620)
        self._set_win_dark()
        self.show_home()
        self.main_window.show()
        self._set_icon()

    def _set_icon(self):
        try:
            import clr
            clr.AddReference("System.Drawing")
            clr.AddReference("System.Windows.Forms")
            from System.Drawing import Icon
            from System.Windows.Forms import Application
            ico = os.path.join(RESOURCES, "techguy-usb-redirect.ico")
            if os.path.exists(ico):
                icon = Icon(ico)
                self.main_window._impl.native.Icon = icon
                try:
                    import ctypes
                    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                        u"TechGuyTool.USBRedirect.App"
                    )
                    hwnd = self.main_window._impl.native.Handle.ToInt64()
                    hicon = icon.Handle.ToInt64()
                    WM_SETICON = 0x0080
                    ICON_SMALL = 0
                    ICON_BIG = 1
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon)
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon)
                except: pass
        except: pass

    def _set_win_dark(self):
        try:
            import clr
            clr.AddReference("System.Drawing")
            from System.Drawing import Color
            self.main_window._impl.native.BackColor = Color.FromArgb(12, 14, 19)
        except:
            pass

    def _dark(self, direction="column"):
        return toga.Box(style=Pack(direction=direction, background_color="#0c0e13"))

    def _switch(self, content):
        self._set_win_dark()
        self.main_window.content = content

    def _append_log(self, widget, text):
        if not text:
            return
        current = widget.value.strip()
        widget.value = f"{current}\n{text}".strip() if current else text

    # ------------------------------------------------------------------ home

    def show_home(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        try:
            import clr
            clr.AddReference("System.Windows.Forms")
            clr.AddReference("System.Drawing")
            from System.Windows.Forms import (Panel, Button, PictureBox, PictureBoxSizeMode,
                                               FlatStyle, DockStyle, Cursors)
            from System.Drawing import Image as DImage, Color, Font, FontStyle, Size, Point

            bg_path = os.path.join(RESOURCES, "background.png")
            panel = Panel()
            panel.Dock = DockStyle.Fill
            panel.BackColor = Color.FromArgb(2, 10, 27)

            pb = PictureBox()
            if os.path.exists(bg_path):
                pb.Image = DImage.FromFile(bg_path)
            pb.SizeMode = PictureBoxSizeMode.StretchImage
            pb.Dock = DockStyle.Fill
            panel.Controls.Add(pb)

            def make_btn(text, handler, enabled=True):
                btn = Button()
                btn.Text = text
                btn.Size = Size(280, 48)
                btn.FlatStyle = FlatStyle.Flat
                btn.BackColor = Color.FromArgb(5, 25, 50)
                btn.ForeColor = Color.FromArgb(0, 229, 255) if enabled else Color.FromArgb(40, 60, 80)
                btn.FlatAppearance.BorderColor = Color.FromArgb(0, 229, 255) if enabled else Color.FromArgb(20, 40, 60)
                btn.FlatAppearance.BorderSize = 1
                btn.FlatAppearance.MouseOverBackColor = Color.FromArgb(0, 40, 70) if enabled else Color.FromArgb(5, 25, 50)
                btn.Font = Font("Segoe UI", 11, FontStyle.Bold)
                btn.Cursor = Cursors.Hand
                if handler:
                    btn.Click += handler
                return btn

            def on_repair(s, e):   self.show_repair_select()
            def on_transfer(s, e): self.show_transfer_select()
            def on_control(s, e):  self.show_control_select()

            btn_repair   = make_btn("REPAIR", on_repair)
            btn_transfer = make_btn("TRANSFER", on_transfer)
            btn_control  = make_btn("CONTROL", on_control)

            def position_buttons():
                pw = panel.Width  if panel.Width  > 0 else 860
                ph = panel.Height if panel.Height > 0 else 580
                bx = (pw - 280) // 2
                btn_repair.Location   = Point(bx, ph - 210)
                btn_transfer.Location = Point(bx, ph - 148)
                btn_control.Location  = Point(bx, ph - 86)

            panel.Resize += lambda s, e: position_buttons()
            position_buttons()

            for btn in [btn_repair, btn_transfer, btn_control]:
                panel.Controls.Add(btn)
                btn.BringToFront()

            outer = toga.Box(style=Pack(flex=1, background_color="#020a1b"))
            outer._impl.native.Controls.Add(panel)
            self.main_window.content = outer

        except Exception:
            outer = self._dark()
            inner = self._dark()
            inner.style.update(margin=60, align_items="center", flex=1)
            inner.add(toga.Label("TECHGUYTOOL REDIRECT",
                style=Pack(font_size=20, font_weight="bold", color="#00e5ff",
                           background_color="#0c0e13", margin_bottom=40)))
            inner.add(toga.Button("REPAIR",
                on_press=lambda w: self.show_repair_select(),
                style=Pack(margin=8, width=280)))
            inner.add(toga.Button("TRANSFER",
                on_press=lambda w: self.show_transfer_select(),
                style=Pack(margin=8, width=280)))
            inner.add(toga.Button("CONTROL",
                on_press=lambda w: self.show_control_select(),
                style=Pack(margin=8, width=280)))
            outer.add(inner)
            self.main_window.content = outer

    # ---------------------------------------------------------- repair select

    def show_repair_select(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        try:
            import clr
            clr.AddReference("System.Windows.Forms")
            clr.AddReference("System.Drawing")
            from System.Windows.Forms import (Panel, Button, PictureBox, PictureBoxSizeMode,
                                               FlatStyle, DockStyle, Cursors)
            from System.Drawing import Image as DImage, Color, Font, FontStyle, Size, Point

            bg_path = os.path.join(RESOURCES, "background.png")
            panel = Panel()
            panel.Dock = DockStyle.Fill
            panel.BackColor = Color.FromArgb(2, 10, 27)

            pb = PictureBox()
            if os.path.exists(bg_path):
                pb.Image = DImage.FromFile(bg_path)
            pb.SizeMode = PictureBoxSizeMode.StretchImage
            pb.Dock = DockStyle.Fill
            panel.Controls.Add(pb)

            def make_btn(text, handler):
                btn = Button()
                btn.Text = text
                btn.Size = Size(280, 48)
                btn.FlatStyle = FlatStyle.Flat
                btn.BackColor = Color.FromArgb(5, 25, 50)
                btn.ForeColor = Color.FromArgb(0, 229, 255)
                btn.FlatAppearance.BorderColor = Color.FromArgb(0, 229, 255)
                btn.FlatAppearance.BorderSize = 1
                btn.FlatAppearance.MouseOverBackColor = Color.FromArgb(0, 40, 70)
                btn.Font = Font("Segoe UI", 11, FontStyle.Bold)
                btn.Cursor = Cursors.Hand
                btn.Click += handler
                return btn

            def on_client(s, e): self.show_repair_client()
            def on_tech(s, e):   self.show_repair_technician()
            def on_back(s, e):   self.show_home()

            btn_client = make_btn("CLIENT MODE", on_client)
            btn_tech   = make_btn("TECHNICIAN MODE", on_tech)
            btn_back   = make_btn("<- Back", on_back)
            btn_back.Size = Size(120, 40)
            btn_back.ForeColor = Color.FromArgb(100, 150, 180)
            btn_back.FlatAppearance.BorderColor = Color.FromArgb(40, 70, 100)

            btn_tech.Visible = False
            self._ctrl_t = False

            def on_keydown(s, e):
                kc = str(e.KeyCode)
                if e.Control and kc == "T":
                    self._ctrl_t = True
                elif e.Control and kc == "G" and self._ctrl_t:
                    self._ctrl_t = False
                    self._admin_unlocked = True
                    btn_tech.Visible = True
                    position_buttons()
                else:
                    self._ctrl_t = False

            def on_keyup(s, e):
                if str(e.KeyCode) == "ControlKey":
                    self._ctrl_t = False

            panel.KeyDown += on_keydown
            panel.KeyUp   += on_keyup
            panel.TabStop  = True
            panel.Click   += lambda s, e: panel.Focus()
            pb.Click      += lambda s, e: panel.Focus()

            def position_buttons():
                pw = panel.Width  if panel.Width  > 0 else 860
                ph = panel.Height if panel.Height > 0 else 580
                bx = (pw - 280) // 2
                if btn_tech.Visible:
                    btn_client.Location = Point(bx, ph - 210)
                    btn_tech.Location   = Point(bx, ph - 148)
                    btn_back.Location   = Point(bx - 80, ph - 80)
                else:
                    btn_client.Location = Point(bx, ph - 148)
                    btn_back.Location   = Point(bx - 80, ph - 80)

            panel.Resize += lambda s, e: position_buttons()
            position_buttons()

            for btn in [btn_client, btn_tech, btn_back]:
                panel.Controls.Add(btn)
                btn.BringToFront()

            outer = toga.Box(style=Pack(flex=1, background_color="#020a1b"))
            outer._impl.native.Controls.Add(panel)
            self._switch(outer)

        except:
            outer = self._dark()
            inner = self._dark()
            inner.style.update(margin=60, align_items="center", flex=1)
            inner.add(toga.Label("REPAIR MODE",
                style=Pack(font_size=18, font_weight="bold", color="#00e5ff",
                           background_color="#0c0e13", margin_bottom=40)))
            inner.add(toga.Button("CLIENT MODE",
                on_press=lambda w: self.show_repair_client(),
                style=Pack(margin=8, width=280)))
            inner.add(toga.Button("<- Back",
                on_press=lambda w: self.show_home(),
                style=Pack(margin_top=20, width=120)))
            outer.add(inner)
            self._switch(outer)

    # --------------------------------------------------------- transfer select

    def show_transfer_select(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        try:
            import clr
            clr.AddReference("System.Windows.Forms")
            clr.AddReference("System.Drawing")
            from System.Windows.Forms import (Panel, Button, PictureBox, PictureBoxSizeMode,
                                               FlatStyle, DockStyle, Cursors)
            from System.Drawing import Image as DImage, Color, Font, FontStyle, Size, Point

            bg_path = os.path.join(RESOURCES, "background.png")
            panel = Panel()
            panel.Dock = DockStyle.Fill
            panel.BackColor = Color.FromArgb(2, 10, 27)

            pb = PictureBox()
            if os.path.exists(bg_path):
                pb.Image = DImage.FromFile(bg_path)
            pb.SizeMode = PictureBoxSizeMode.StretchImage
            pb.Dock = DockStyle.Fill
            panel.Controls.Add(pb)

            def make_btn(text, handler):
                btn = Button()
                btn.Text = text
                btn.Size = Size(280, 48)
                btn.FlatStyle = FlatStyle.Flat
                btn.BackColor = Color.FromArgb(5, 25, 50)
                btn.ForeColor = Color.FromArgb(0, 229, 255)
                btn.FlatAppearance.BorderColor = Color.FromArgb(0, 229, 255)
                btn.FlatAppearance.BorderSize = 1
                btn.FlatAppearance.MouseOverBackColor = Color.FromArgb(0, 40, 70)
                btn.Font = Font("Segoe UI", 11, FontStyle.Bold)
                btn.Cursor = Cursors.Hand
                btn.Click += handler
                return btn

            def on_sender(s, e):   self.show_transfer_sender()
            def on_receiver(s, e): self.show_transfer_receiver()
            def on_back(s, e):     self.show_home()

            btn_sender   = make_btn("SENDER", on_sender)
            btn_receiver = make_btn("RECEIVER", on_receiver)
            btn_back     = make_btn("<- Back", on_back)
            btn_back.Size = Size(120, 40)
            btn_back.ForeColor = Color.FromArgb(100, 150, 180)
            btn_back.FlatAppearance.BorderColor = Color.FromArgb(40, 70, 100)

            def position_buttons():
                pw = panel.Width  if panel.Width  > 0 else 860
                ph = panel.Height if panel.Height > 0 else 580
                bx = (pw - 280) // 2
                btn_sender.Location   = Point(bx, ph - 210)
                btn_receiver.Location = Point(bx, ph - 148)
                btn_back.Location     = Point(bx - 80, ph - 80)

            panel.Resize += lambda s, e: position_buttons()
            position_buttons()

            for btn in [btn_sender, btn_receiver, btn_back]:
                panel.Controls.Add(btn)
                btn.BringToFront()

            outer = toga.Box(style=Pack(flex=1, background_color="#020a1b"))
            outer._impl.native.Controls.Add(panel)
            self._switch(outer)

        except:
            outer = self._dark()
            inner = self._dark()
            inner.style.update(margin=60, align_items="center", flex=1)
            inner.add(toga.Label("TRANSFER MODE",
                style=Pack(font_size=18, font_weight="bold", color="#00e5ff",
                           background_color="#0c0e13", margin_bottom=40)))
            inner.add(toga.Button("SENDER",
                on_press=lambda w: self.show_transfer_sender(),
                style=Pack(margin=8, width=280)))
            inner.add(toga.Button("RECEIVER",
                on_press=lambda w: self.show_transfer_receiver(),
                style=Pack(margin=8, width=280)))
            inner.add(toga.Button("<- Back",
                on_press=lambda w: self.show_home(),
                style=Pack(margin_top=20, width=120)))
            outer.add(inner)
            self._switch(outer)

    # ---------------------------------------------------------- repair client
    # CLIENT = TCP server. Generates a code and shows it to the user.
    # The user shares the code with their technician.
    # When the technician connects, client sees a confirmation prompt.

    def show_repair_client(self):
        self._awaiting_confirm  = False
        self._confirm_tech_name = ""
        self.main_window.title  = "TECHGUYTOOL REDIRECT"
        outer = self._dark()
        box   = self._dark()
        box.style.update(margin=30, flex=1)
        box.add(toga.Label("REPAIR - CLIENT",
            style=Pack(font_size=15, font_weight="bold", color="#00e5ff",
                       background_color="#0c0e13", margin_bottom=6)))

        # ── YOUR code block ──────────────────────────────────────────
        box.add(toga.Label("YOUR SESSION CODE",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=4)))
        self.client_code_label = toga.Label("Generating…",
            style=Pack(font_size=24, font_weight="bold", color="#00ffb3",
                       background_color="#0c0e13", margin_bottom=4))
        box.add(self.client_code_label)
        box.add(toga.Label("Share this code with your technician",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=14)))

        # ── Status / confirmation ─────────────────────────────────────
        self.client_status = toga.Label("Status: Registering with relay…",
            style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=6))
        self.client_repair_banner = toga.Label("",
            style=Pack(font_size=13, font_weight="bold", color="#00ffb3",
                       background_color="#001a10", margin_bottom=14))
        box.add(self.client_status, self.client_repair_banner)

        # ── Chat (Yes/No doubles as confirm buttons) ──────────────────
        box.add(toga.Label("CHAT  —  click Yes to allow / No to deny when technician connects",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=6)))
        self.client_chat_log = toga.MultilineTextInput(readonly=True,
            style=Pack(height=130, margin_bottom=10,
                       background_color="#080c14", color="#e8ecf4"))
        chat_btns = self._dark("row")
        chat_btns.style.update(margin_bottom=8)
        for lbl in ["Yes", "No", "OK"]:
            chat_btns.add(toga.Button(lbl,
                on_press=lambda w, l=lbl: self.client_send(l),
                style=Pack(margin_right=8, width=70)))
        self.client_custom_input = toga.TextInput(
            placeholder="Type a message…", style=Pack(flex=1))
        custom_row = self._dark("row")
        custom_row.style.update(margin_bottom=6)
        custom_row.add(self.client_custom_input)
        custom_row.add(toga.Button("Send",
            on_press=lambda w: self.client_send(self.client_custom_input.value),
            style=Pack(margin_left=8, width=80)))
        box.add(self.client_chat_log, chat_btns, custom_row)

        fin_row = self._dark("row")
        fin_row.style.update(margin_top=10, margin_bottom=4)
        fin_row.add(toga.Button("Finish / Disconnect",
            on_press=self._client_stop,
            style=Pack(margin_right=10, width=180)))
        fin_row.add(toga.Button("<- Back",
            on_press=lambda w: (self._client_stop(None), self.show_repair_select()),
            style=Pack(width=120)))
        box.add(fin_row)
        outer.add(box)
        self._switch(outer)
        # Auto-start the relay server immediately
        self._client_start_server()

    def _client_start_server(self):
        def _on_code(code, method="relay"):
            try:
                if code:
                    self.client_code_label.text = code
                    self.client_status.text = "Status: Waiting for technician…"
                else:
                    self.client_code_label.text = "OFFLINE"
                    self.client_status.text = "Status: Relay unavailable — cannot generate code"
            except Exception:
                pass

        def _on_chat(msg):
            try:
                self._append_log(self.client_chat_log, f"Tech: {msg}")
            except Exception:
                pass

        try:
            server.start_with_code(
                on_client_event=self._server_event,
                on_chat=_on_chat,
                on_code=_on_code)
        except OSError as exc:
            try:
                self.client_status.text = f"Status: Error: {exc}"
            except Exception:
                pass

    def _client_stop(self, widget):
        server.stop()
        try:
            self.client_repair_banner.text = ""
            self.client_code_label.text    = "—"
            self.client_status.text        = "Status: Disconnected"
            self._awaiting_confirm         = False
        except Exception:
            pass

    def client_send(self, msg):
        if not msg:
            return
        msg = (msg or "").strip()
        if not msg:
            return
        # Confirmation intercept — Yes/No when technician connects
        if self._awaiting_confirm:
            if msg.lower() in ("yes", "y"):
                self._awaiting_confirm         = False
                self.client_repair_banner.text = "⚡  REPAIR IN PROGRESS"
                self.client_status.text        = "Status: Repair in progress"
                self._append_log(self.client_chat_log,
                    f"[SYSTEM] Connected to {self._confirm_tech_name}")
            else:
                self._awaiting_confirm         = False
                server.stop()
                self.client_code_label.text    = "—"
                self.client_status.text        = "Status: Connection denied"
                self._append_log(self.client_chat_log, "[SYSTEM] Connection denied")
            try:
                self.client_custom_input.value = ""
            except Exception:
                pass
            return
        # Normal chat send
        self._append_log(self.client_chat_log, f"You: {msg}")
        try:
            self.client_custom_input.value = ""
        except Exception:
            pass
        threading.Thread(target=server.send_chat, args=(msg,), daemon=True).start()

    # ------------------------------------------------------- repair technician
    # TECHNICIAN = TCP client. Enters the code the client shared with them.
    # Requires bot activation (auto-active during beta; paid after July 30).

    def show_repair_technician(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        self._tech_activated   = False
        outer = self._dark()
        box   = self._dark()
        box.style.update(margin=30, flex=1)
        box.add(toga.Label("REPAIR - TECHNICIAN",
            style=Pack(font_size=15, font_weight="bold", color="#00e5ff",
                       background_color="#0c0e13", margin_bottom=10)))
        box.add(toga.Label("ENTER CLIENT CODE",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=4)))
        self.tech_code_input = toga.TextInput(placeholder="e.g. TG-ABC123",
            style=Pack(font_size=18, margin_bottom=4, width=300))
        box.add(self.tech_code_input)
        box.add(toga.Label("Ask your client to share their session code with you",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=14)))
        self.tech_repair_banner = toga.Label("",
            style=Pack(font_size=13, font_weight="bold", color="#00ffb3",
                       background_color="#001a10", margin_bottom=6))
        box.add(self.tech_repair_banner)
        self.tech_status = toga.Label("Status: Not connected",
            style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=14))
        box.add(self.tech_status)
        action_row = self._dark("row")
        action_row.style.update(margin_bottom=12)
        action_row.add(toga.Button("Start Repair",
            on_press=self.tech_start_repair,
            style=Pack(margin_right=8, width=130)))
        action_row.add(toga.Button("Finish Repair",
            on_press=self.tech_finish_repair,
            style=Pack(margin_right=8, width=130)))
        action_row.add(toga.Button("Refresh",
            on_press=lambda w: self._tech_refresh(),
            style=Pack(width=80)))
        box.add(action_row)
        box.add(toga.Label("INSTRUCTIONS TO CLIENT",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=6)))
        self.tech_chat_log = toga.MultilineTextInput(readonly=True,
            style=Pack(height=120, margin_bottom=10,
                       background_color="#080c14", color="#e8ecf4"))
        chat_btns = self._dark("row")
        chat_btns.style.update(margin_bottom=8)
        for lbl in ["Yes", "No", "OK"]:
            chat_btns.add(toga.Button(lbl,
                on_press=lambda w, l=lbl: self.tech_send(l),
                style=Pack(margin_right=8, width=70)))
        self.tech_custom_input = toga.TextInput(
            placeholder="Type an instruction…", style=Pack(flex=1))
        custom_row = self._dark("row")
        custom_row.style.update(margin_bottom=6)
        custom_row.add(self.tech_custom_input)
        custom_row.add(toga.Button("Send",
            on_press=lambda w: self.tech_send(self.tech_custom_input.value),
            style=Pack(margin_left=8, width=80)))
        box.add(self.tech_chat_log, chat_btns, custom_row)
        box.add(toga.Button("<- Back",
            on_press=lambda w: (self.tech_finish_repair(None), self.show_repair_select()),
            style=Pack(margin_top=16, width=120)))
        outer.add(box)
        self._switch(outer)
        threading.Thread(target=self._tech_check_on_load, daemon=True).start()

    def tech_start_repair(self, widget):
        if not getattr(self, "_tech_activated", False):
            self._tech_open_bot()
            self.tech_status.text = "Status: Opening Telegram - tap Start in bot, then press Start Repair again"
            return
        code = (self.tech_code_input.value or "").strip().upper()
        if not code:
            self.tech_status.text = "Status: Enter the client code first"
            return
        self.tech_status.text        = "Status: Connecting…"
        self.tech_repair_banner.text = ""

        def _on_status(s):
            try:
                self.tech_status.text = f"Status: {s}"
                if s == "connected":
                    self.tech_repair_banner.text = "⚡  REPAIR IN PROGRESS"
                elif s in ("disconnected", "done", "error"):
                    self.tech_repair_banner.text = ""
            except Exception:
                pass

        def _on_chat(msg):
            try:
                self._append_log(self.tech_chat_log, f"Client: {msg}")
            except Exception:
                pass

        threading.Thread(target=client.connect_via_code, kwargs=dict(
            code=code, name="Technician",
            on_status=_on_status, on_chat=_on_chat),
            daemon=True).start()

    def tech_finish_repair(self, widget):
        client.disconnect()
        try:
            self.tech_repair_banner.text = ""
            self.tech_status.text        = "Status: Repair finished"
        except Exception:
            pass

    def _tech_refresh(self):
        client.disconnect()
        try:
            self.tech_repair_banner.text = ""
            self.tech_status.text        = "Status: Disconnected — press Start Repair to reconnect"
        except Exception:
            pass



    def _tech_check_activation(self):
        import time as _time
        import webbrowser
        while True:
            uid    = get_machine_uid()
            active = self._check_uid_active(uid)
            self._tech_activated = active
            try:
                box = self._tech_panel_box
                # Clear everything below status
                children = list(box.children)
                for child in children[2:]:
                    box.remove(child)
                if active:
                    self.tech_status.text = "Status: Activated \u2705"
                    box.add(toga.Label("ENTER CLIENT CODE",
                        style=Pack(font_size=9, color="#4a7090",
                                   background_color="#0c0e13", margin_bottom=4)))
                    self.tech_code_input = toga.TextInput(placeholder="e.g. TG-ABC123",
                        style=Pack(font_size=18, margin_bottom=14, width=300))
                    box.add(self.tech_code_input)
                    self.tech_repair_banner = toga.Label("",
                        style=Pack(font_size=13, font_weight="bold", color="#00ffb3",
                                   background_color="#001a10", margin_bottom=6))
                    box.add(self.tech_repair_banner)
                    action_row = self._dark("row")
                    action_row.style.update(margin_bottom=12)
                    action_row.add(toga.Button("Start Repair",
                        on_press=self.tech_start_repair,
                        style=Pack(margin_right=8, width=130)))
                    action_row.add(toga.Button("Finish Repair",
                        on_press=self.tech_finish_repair,
                        style=Pack(margin_right=8, width=130)))
                    action_row.add(toga.Button("Refresh",
                        on_press=lambda w: self._tech_refresh(),
                        style=Pack(width=80)))
                    box.add(action_row)
                    self.tech_chat_log = toga.MultilineTextInput(readonly=True,
                        style=Pack(height=120, margin_bottom=10,
                                   background_color="#080c14", color="#e8ecf4"))
                    self.tech_custom_input = toga.TextInput(
                        placeholder="Type an instruction\u2026", style=Pack(flex=1))
                    chat_row = self._dark("row")
                    chat_row.add(self.tech_custom_input)
                    chat_row.add(toga.Button("Send",
                        on_press=lambda w: self.tech_send(self.tech_custom_input.value),
                        style=Pack(margin_left=8, width=80)))
                    box.add(self.tech_chat_log, chat_row)
                else:
                    self.tech_status.text = "Status: Not activated"
                    box.add(toga.Button("Activate via Telegram",
                        on_press=lambda w: self._tech_open_bot(),
                        style=Pack(width=260, margin_bottom=10)))
                box.add(toga.Button("<- Back",
                    on_press=lambda w: (self.tech_finish_repair(None), self.show_repair_select()),
                    style=Pack(margin_top=16, width=120)))
            except Exception:
                pass
            _time.sleep(30)

    def _tech_check_activation_UNUSED(self):
        import time as _time
        while True:
            uid = get_machine_uid()
            active = self._check_uid_active(uid)
            self._tech_activated = active
            try:
                if active:
                    self.tech_status.text = "Status: Activated \u2705 \u2014 enter code and press Start Repair"
                else:
                    self.tech_status.text = "Status: Not activated \u2014 press Start Repair to open Telegram"
            except Exception:
                pass
            _time.sleep(30)

    def _tech_check_on_load(self):
        self._tech_activated = self._check_uid_active(get_machine_uid())

    def _check_uid_active(self, uid: str) -> bool:
        try:
            url = f"{RELAY_URL}/api/check-uid?uid={uid}"
            resp = _urllib_req.urlopen(url, timeout=5)
            data = json.loads(resp.read())
            return bool(data.get("active", False))
        except Exception:
            return datetime.date.today() <= _BETA_CUTOFF

    def _tech_open_bot(self):
        uid = get_machine_uid()
        bot = "HunterNotify_bot"
        webbrowser.open(f"https://t.me/{bot}?start={uid}")
        try:
            self.tech_status.text = "Status: Opening Telegram \u2014 tap Start in the bot, then press Start Repair again"
        except Exception:
            pass

    # \u2500\u2500 Local config helpers ──────────────────────────────────────────────────

    def _load_tech_config(self):
        try:
            with open(_TECH_CFG) as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_tech_config(self, data):
        os.makedirs(os.path.dirname(_TECH_CFG), exist_ok=True)
        existing = self._load_tech_config()
        existing.update(data)
        with open(_TECH_CFG, "w") as f:
            json.dump(existing, f)



    def _selected_delivery_channel(self):
        if hasattr(self, "tech_delivery_channel") and self.tech_delivery_channel.value:
            return str(self.tech_delivery_channel.value).strip().lower()
        return self.tech_delivery_channel_value.lower()

    def _on_delivery_channel_change(self, widget):
        value = str(widget.value or "Manual")
        self.tech_delivery_channel_value = value
        if hasattr(self, "tech_contact_input"):
            self.tech_contact_input.placeholder = self._contact_placeholder(value)
        if hasattr(self, "tech_delivery_hint"):
            self.tech_delivery_hint.text = self._delivery_hint_text(value)

    def _contact_placeholder(self, channel):
        value = str(channel or "Manual").strip().lower()
        if value == "telegram":
            return "Telegram chat ID"
        if value == "whatsapp":
            return "WhatsApp number e.g. +260..."
        return "Leave blank for manual sharing"

    def _delivery_hint_text(self, channel):
        value = str(channel or "Manual").strip().lower()
        if value == "telegram":
            return "Telegram bots usually need the recipient chat ID after they start your bot."
        if value == "whatsapp":
            return "WhatsApp uses Cloud API credentials and usually needs a valid business setup."
        return "Manual mode keeps access keys optional until you generate one yourself."

    def _server_event(self, event, sess):
        """Fires on the CLIENT panel when the technician connects/disconnects."""
        try:
            name = (sess or {}).get("name", "Technician")
            if event == "connected":
                self._awaiting_confirm         = True
                self._confirm_tech_name        = name
                self.client_status.text        = (
                    f"'{name}' wants to start a repair — Yes to allow, No to deny")
                self.client_repair_banner.text = ""
            elif event == "disconnected":
                self._awaiting_confirm         = False
                self.client_repair_banner.text = ""
                self.client_status.text        = "Status: Technician disconnected"
        except Exception:
            pass



    def tech_send(self, msg):
        msg = (msg or "").strip()
        if not msg:
            return
        self._append_log(self.tech_chat_log, f"You: {msg}")
        try:
            self.tech_custom_input.value = ""
        except Exception:
            pass
        threading.Thread(target=client.send_chat, args=(msg,), daemon=True).start()



    # -------------------------------------------------------- transfer sender

    def show_transfer_sender(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        outer = self._dark(); box = self._dark(); box.style.update(margin=30, flex=1)
        box.add(toga.Label("TRANSFER - SENDER", style=Pack(font_size=15, font_weight="bold", color="#00e5ff", background_color="#0c0e13", margin_bottom=20)))
        box.add(toga.Label("RECEIVER TG CODE", style=Pack(font_size=9, color="#4a7090", background_color="#0c0e13", margin_bottom=4)))
        self.transfer_code_input = toga.TextInput(placeholder="e.g. TG-ABC123", style=Pack(margin_bottom=12, width=300))
        box.add(self.transfer_code_input)
        self.transfer_file_label = toga.Label("No files selected", style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=8))
        box.add(self.transfer_file_label)
        btn_row = self._dark("row"); btn_row.style.update(margin_bottom=12)
        btn_row.add(toga.Button("Select Files", on_press=self._transfer_select_files, style=Pack(margin_right=8, width=140)))
        btn_row.add(toga.Button("SEND", on_press=self._transfer_send, style=Pack(width=140)))
        box.add(btn_row)
        self.transfer_progress = toga.Label("", style=Pack(color="#00ffb3", background_color="#0c0e13", margin_bottom=8))
        self.transfer_status = toga.MultilineTextInput(readonly=True, style=Pack(height=120, background_color="#080c14", color="#e8ecf4"))
        box.add(self.transfer_progress, self.transfer_status)
        box.add(toga.Button("<- Back", on_press=lambda w: self.show_transfer_select(), style=Pack(margin_top=16, width=120)))
        outer.add(box); self._switch(outer)

    async def _transfer_select_files(self, widget):
        try:
            paths = await self.main_window.open_file_dialog("Select files to send", multiple_select=True)
            if paths:
                self.transfer_files = [str(p) for p in paths]
                names = ", ".join(p.name for p in paths)
                self.transfer_file_label.text = f"Selected: {names}"
        except:
            pass

    def _transfer_send(self, widget):
        code = self.transfer_code_input.value.strip()
        if not code:
            self.transfer_status.value += "Enter a TG code first\n"
            return
        if not getattr(self, "transfer_files", []):
            self.transfer_status.value += "Select files first\n"
            return
        from transfer import sender

        def _on_progress(filename, sent, total):
            try:
                pct = int(sent / total * 100)
                self.transfer_progress.text = f"{filename}: {pct}%"
            except:
                pass

        def _on_status(s):
            try:
                self.transfer_status.value += f"{s}\n"
            except:
                pass

        threading.Thread(target=sender.send_files, kwargs=dict(
            host=None, files=self.transfer_files, tg_code=code,
            on_progress=_on_progress, on_status=_on_status), daemon=True).start()

    # ------------------------------------------------------- transfer receiver

    def show_transfer_receiver(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        outer = self._dark(); box = self._dark(); box.style.update(margin=30, flex=1)
        box.add(toga.Label("TRANSFER - RECEIVER", style=Pack(font_size=15, font_weight="bold", color="#00e5ff", background_color="#0c0e13", margin_bottom=20)))
        self.recv_session_label = toga.Label("Session ID: --", style=Pack(font_size=13, font_weight="bold", color="#00ffb3", background_color="#0c0e13", margin_bottom=4))
        box.add(self.recv_session_label)
        box.add(toga.Label("Share this ID with the sender", style=Pack(font_size=9, color="#4a7090", background_color="#0c0e13", margin_bottom=16)))
        self.recv_status = toga.Label("Status: Not listening", style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=8))
        box.add(self.recv_status)
        btn_row = self._dark("row"); btn_row.style.update(margin_bottom=12)
        btn_row.add(toga.Button("Start Receiving", on_press=self._start_receiver, style=Pack(margin_right=8, width=160)))
        btn_row.add(toga.Button("Stop", on_press=self._stop_receiver, style=Pack(width=100)))
        box.add(btn_row)
        self.recv_progress = toga.Label("", style=Pack(color="#00ffb3", background_color="#0c0e13", margin_bottom=8))
        self.recv_log = toga.MultilineTextInput(readonly=True, style=Pack(height=160, background_color="#080c14", color="#e8ecf4"))
        box.add(self.recv_progress, self.recv_log)
        box.add(toga.Button("<- Back", on_press=lambda w: self.show_transfer_select(), style=Pack(margin_top=16, width=120)))
        outer.add(box); self._switch(outer)

    def _start_receiver(self, widget):
        from transfer import receiver
        from relay import relay_client

        def _on_status(s):
            try: self.recv_status.text = f"Status: {s}"
            except: pass

        def _on_progress(filename, sent, total):
            try:
                pct = int(sent / total * 100)
                self.recv_progress.text = f"{filename}: {pct}%"
            except: pass

        def _on_incoming(filename, filesize):
            self.recv_log.value += f"Incoming: {filename} ({filesize} bytes) — auto-approved\n"
            return True

        def _on_listening(port):
            try:
                code = relay_client.register(port)
                self.recv_session_label.text = f"Session ID: {code}"
                relay_client.start_heartbeat(code)
            except Exception as e:
                self.recv_session_label.text = "Session ID: offline mode"

        save_dir = os.path.expanduser("~\\Downloads")
        threading.Thread(target=receiver.start, kwargs=dict(
            save_dir=save_dir, on_status=_on_status, on_progress=_on_progress,
            on_incoming=_on_incoming, on_listening=_on_listening), daemon=True).start()

    def _stop_receiver(self, widget):
        from transfer import receiver
        receiver.stop()
        try: self.recv_status.text = "Status: Stopped"
        except: pass

    # --------------------------------------------------------- control select

    def show_control_select(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        try:
            import clr
            clr.AddReference("System.Windows.Forms"); clr.AddReference("System.Drawing")
            from System.Windows.Forms import (Panel, Button, PictureBox, PictureBoxSizeMode,
                                               FlatStyle, DockStyle, Cursors)
            from System.Drawing import Image as DImage, Color, Font, FontStyle, Size, Point
            panel = Panel(); panel.Dock = DockStyle.Fill; panel.BackColor = Color.FromArgb(2, 10, 27)
            pb = PictureBox()
            bg = os.path.join(RESOURCES, "background.png")
            if os.path.exists(bg): pb.Image = DImage.FromFile(bg)
            pb.SizeMode = PictureBoxSizeMode.StretchImage; pb.Dock = DockStyle.Fill
            panel.Controls.Add(pb)
            def make_btn(text, handler):
                btn = Button(); btn.Text = text; btn.Size = Size(280, 48)
                btn.FlatStyle = FlatStyle.Flat; btn.BackColor = Color.FromArgb(5, 25, 50)
                btn.ForeColor = Color.FromArgb(0, 229, 255)
                btn.FlatAppearance.BorderColor = Color.FromArgb(0, 229, 255)
                btn.FlatAppearance.BorderSize = 1
                btn.FlatAppearance.MouseOverBackColor = Color.FromArgb(0, 40, 70)
                btn.Font = Font("Segoe UI", 11, FontStyle.Bold); btn.Cursor = Cursors.Hand
                btn.Click += handler; return btn
            def on_client(s, e): self.show_control_client()
            def on_tech(s, e):   self.show_control_technician()
            def on_back(s, e):   self.show_home()
            btn_client = make_btn("SHARE MY SCREEN", on_client)
            btn_tech   = make_btn("VIEW REMOTE SCREEN", on_tech)
            btn_back   = make_btn("<- Back", on_back)
            btn_back.Size = Size(120, 40)
            btn_back.ForeColor = Color.FromArgb(100, 150, 180)
            btn_back.FlatAppearance.BorderColor = Color.FromArgb(40, 70, 100)
            def position_buttons():
                pw = panel.Width if panel.Width > 0 else 860
                ph = panel.Height if panel.Height > 0 else 580
                bx = (pw - 280) // 2
                btn_client.Location = Point(bx, ph - 210)
                btn_tech.Location   = Point(bx, ph - 148)
                btn_back.Location   = Point(bx - 80, ph - 80)
            panel.Resize += lambda s, e: position_buttons()
            position_buttons()
            for btn in [btn_client, btn_tech, btn_back]:
                panel.Controls.Add(btn); btn.BringToFront()
            outer = toga.Box(style=Pack(flex=1, background_color="#020a1b"))
            outer._impl.native.Controls.Add(panel)
            self._switch(outer)
        except:
            outer = self._dark(); inner = self._dark()
            inner.style.update(margin=60, align_items="center", flex=1)
            inner.add(toga.Label("CONTROL MODE", style=Pack(font_size=18, font_weight="bold", color="#00e5ff", background_color="#0c0e13", margin_bottom=40)))
            inner.add(toga.Button("SHARE MY SCREEN", on_press=lambda w: self.show_control_client(), style=Pack(margin=8, width=280)))
            inner.add(toga.Button("VIEW REMOTE SCREEN", on_press=lambda w: self.show_control_technician(), style=Pack(margin=8, width=280)))
            inner.add(toga.Button("<- Back", on_press=lambda w: self.show_home(), style=Pack(margin_top=20, width=120)))
            outer.add(inner); self._switch(outer)

    def show_control_client(self):
        from control import permission, screen_stream
        from relay import relay_client
        outer = self._dark(); box = self._dark(); box.style.update(margin=30, flex=1)
        box.add(toga.Label("CONTROL - SHARE SCREEN", style=Pack(font_size=15, font_weight="bold", color="#00e5ff", background_color="#0c0e13", margin_bottom=20)))
        self.ctrl_client_status = toga.Label("Status: Waiting for technician...", style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=16))
        box.add(self.ctrl_client_status)
        def start_share(w):
            approved = permission.request_permission()
            if not approved:
                self.ctrl_client_status.text = "Status: Permission denied"
                return
            self.ctrl_client_status.text = "Status: Sharing screen..."
        box.add(toga.Button("Start Sharing", on_press=start_share, style=Pack(margin_bottom=12, width=200)))
        box.add(toga.Button("<- Back", on_press=lambda w: self.show_control_select(), style=Pack(margin_top=16, width=120)))
        outer.add(box); self._switch(outer)

    def show_control_technician(self):
        outer = self._dark(); box = self._dark(); box.style.update(margin=30, flex=1)
        box.add(toga.Label("CONTROL - REMOTE VIEW", style=Pack(font_size=15, font_weight="bold", color="#00e5ff", background_color="#0c0e13", margin_bottom=10)))
        box.add(toga.Label("Enter client TG code to connect:", style=Pack(font_size=9, color="#4a7090", background_color="#0c0e13", margin_bottom=6)))
        self.ctrl_tech_code = toga.TextInput(placeholder="TG-XXXXXX", style=Pack(margin_bottom=12, width=200))
        self.ctrl_tech_status = toga.Label("Status: Not connected", style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=12))
        box.add(self.ctrl_tech_code, self.ctrl_tech_status)
        box.add(toga.Button("Connect", on_press=lambda w: self.ctrl_tech_status.__setattr__("text", "Status: Connecting..."), style=Pack(margin_bottom=12, width=160)))
        box.add(toga.Label("Screen view coming in full build — connection layer ready.", style=Pack(font_size=11, color="#2e5070", background_color="#0c0e13", margin_bottom=20)))
        box.add(toga.Button("<- Back", on_press=lambda w: self.show_control_select(), style=Pack(margin_top=16, width=120)))
        outer.add(box); self._switch(outer)


def main():
    app = TechGuyApp("TECHGUYTOOL REDIRECT", "com.techguy712")
    app.main_loop()