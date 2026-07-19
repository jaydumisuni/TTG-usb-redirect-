# =============================================================================
#  TechGuyTool — Auto-Patcher
#  Run from the root of your project folder:
#      powershell -ExecutionPolicy Bypass -File apply_patches.ps1
# =============================================================================

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

function Patch-File {
    param(
        [string]$RelPath,
        [string]$OldText,
        [string]$NewText,
        [string]$Label
    )
    $path = Join-Path $root $RelPath
    if (-not (Test-Path $path)) {
        Write-Host "  [SKIP] $RelPath not found — skipping '$Label'" -ForegroundColor Yellow
        return
    }
    $content = [System.IO.File]::ReadAllText($path)
    if ($content.Contains($OldText)) {
        $patched = $content.Replace($OldText, $NewText)
        [System.IO.File]::WriteAllText($path, $patched, [System.Text.Encoding]::UTF8)
        Write-Host "  [OK]   $Label" -ForegroundColor Green
    } elseif ($content.Contains($NewText.Substring(0, [Math]::Min(60, $NewText.Length)))) {
        Write-Host "  [SKIP] '$Label' already applied" -ForegroundColor Cyan
    } else {
        Write-Host "  [WARN] '$Label' — anchor text not found in $RelPath" -ForegroundColor Red
        Write-Host "         Check the file manually." -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host "  TechGuyTool Auto-Patcher" -ForegroundColor Cyan
Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host ""

# -----------------------------------------------------------------------------
# PATCH 1 — relay_server/server.py
#   Add beta-cutoff guard at the top (after the existing imports block)
# -----------------------------------------------------------------------------
Write-Host "[ PATCH 1 ]  relay_server/server.py — beta cutoff guard" -ForegroundColor White

$p1_old = @'
from flask import Flask
'@

$p1_new = @'
from flask import Flask
import datetime

BETA_CUTOFF = datetime.date(2025, 7, 30)  # change to your go-live cutoff date

def is_beta_active():
    return datetime.date.today() <= BETA_CUTOFF

'@

Patch-File "relay_server/server.py" $p1_old $p1_new "Add is_beta_active() + BETA_CUTOFF"

# Also wire the guard into the /register endpoint
$p1b_old = @'
@app.route("/register", methods=["POST"])
def register():
'@

$p1b_new = @'
@app.route("/register", methods=["POST"])
def register():
    if not is_beta_active():
        return jsonify({"error": "beta ended, subscription required"}), 403
'@

Patch-File "relay_server/server.py" $p1b_old $p1b_new "Wire beta guard into /register endpoint"

# -----------------------------------------------------------------------------
# PATCH 2 — app.py
#   Replace the old show_transfer_sender (IP-based) with the new TG-code version
#   and replace the old pick/start transfer helpers with the new async versions
# -----------------------------------------------------------------------------
Write-Host ""
Write-Host "[ PATCH 2 ]  app.py — replace show_transfer_sender + helpers" -ForegroundColor White

$p2_old = @'
    def show_transfer_sender(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        outer = self._dark()
        box = self._dark()
        box.style.update(margin=30, flex=1)
        box.add(toga.Label("TRANSFER - SENDER",
            style=Pack(font_size=15, font_weight="bold", color="#00e5ff",
                       background_color="#0c0e13", margin_bottom=20)))
        box.add(toga.Label("RECEIVER HOST / IP",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=4)))
        self.transfer_host_input = toga.TextInput(placeholder="e.g. 192.168.1.20",
            style=Pack(margin_bottom=16, width=300))
        self.transfer_sender_status = toga.Label("Status: Select files to send",
            style=Pack(color="#4a7090", background_color="#0c0e13", margin_bottom=16))
        box.add(self.transfer_host_input, self.transfer_sender_status)
        actions = self._dark("row")
        actions.style.update(margin_bottom=12)
        actions.add(toga.Button("Choose Files",
            on_press=self.pick_transfer_files,
            style=Pack(margin_right=8, width=150)))
        actions.add(toga.Button("Send Files",
            on_press=self.start_transfer_sender,
            style=Pack(width=150)))
        box.add(actions)
        box.add(toga.Label("SELECTED FILES",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=6)))
        self.transfer_files_log = toga.MultilineTextInput(readonly=True,
            style=Pack(height=120, margin_bottom=10,
                       background_color="#080c14", color="#e8ecf4"))
        self.transfer_files_log.value = "No files selected"
        box.add(self.transfer_files_log)
        box.add(toga.Label("TRANSFER LOG",
            style=Pack(font_size=9, color="#4a7090",
                       background_color="#0c0e13", margin_bottom=6)))
        self.transfer_sender_log = toga.MultilineTextInput(readonly=True,
            style=Pack(height=120, margin_bottom=10,
                       background_color="#080c14", color="#e8ecf4"))
        box.add(self.transfer_sender_log)
        box.add(toga.Button("<- Back",
            on_press=lambda w: self.show_transfer_select(),
            style=Pack(margin_top=16, width=120)))
        outer.add(box)
        self._switch(outer)

    def pick_transfer_files(self, widget):
        self.main_window.open_file_dialog(
            "Select files to send",
            multiple_select=True,
            on_result=self._on_transfer_files_selected)

    def _on_transfer_files_selected(self, result, exception=None):
        if exception:
            self.transfer_sender_status.text = f"Status: Error: {exception}"
            return
        if not result:
            return
        if not isinstance(result, list):
            result = [result]
        self.transfer_files = [str(p) for p in result]
        self.transfer_files_log.value = "\n".join(self.transfer_files)
        self.transfer_sender_status.text = f"Status: {len(self.transfer_files)} file(s) ready"

    def start_transfer_sender(self, widget):
        target_host = (self.transfer_host_input.value or "").strip()
        if not target_host:
            self.transfer_sender_status.text = "Status: Enter a receiver host first"
            return
        if not self.transfer_files:
            self.transfer_sender_status.text = "Status: Choose at least one file"
            return
        self.transfer_sender_status.text = "Status: Connecting..."
        threading.Thread(
            target=sender.send_files,
            kwargs={
                "host": target_host,
                "files": list(self.transfer_files),
                "on_progress": self._transfer_sender_progress,
                "on_status": self._transfer_sender_status,
            }, daemon=True).start()

    def _transfer_sender_status(self, status):
        self.transfer_sender_status.text = f"Status: {status}"
        self._append_log(self.transfer_sender_log, status)

    def _transfer_sender_progress(self, filename, sent, total):
        self.transfer_sender_status.text = f"Status: Sending {filename} ({sent}/{total} bytes)"
'@

$p2_new = @'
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
'@

Patch-File "app.py" $p2_old $p2_new "Replace show_transfer_sender with TG-code version"

# -----------------------------------------------------------------------------
# PATCH 3 — app.py
#   Add show_control_select / show_control_client / show_control_technician
#   Inserted just before the closing  def main():  at the bottom of the class
# -----------------------------------------------------------------------------
Write-Host ""
Write-Host "[ PATCH 3 ]  app.py — add control-mode methods" -ForegroundColor White

$p3_old = @'
def main():
    app = TechGuyApp("TECHGUYTOOL REDIRECT", "com.techguy712")
    app.main_loop()
'@

$p3_new = @'
    # --------------------------------------------------------- control select

    def show_control_select(self):
        self.main_window.title = "TECHGUYTOOL REDIRECT"
        try:
            import clr
            clr.AddReference("System.Windows.Forms"); clr.AddReference("System.Drawing")
            from System.Windows.Forms import Panel, Button, PictureBox, PictureBoxSizeMode, FlatStyle, DockStyle, Cursors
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
            def on_tech(s, e): self.show_control_technician()
            def on_back(s, e): self.show_home()
            btn_client = make_btn("SHARE MY SCREEN", on_client)
            btn_tech = make_btn("VIEW REMOTE SCREEN", on_tech)
            btn_back = make_btn("<- Back", on_back)
            btn_back.Size = Size(120, 40)
            btn_back.ForeColor = Color.FromArgb(100, 150, 180)
            btn_back.FlatAppearance.BorderColor = Color.FromArgb(40, 70, 100)
            def position_buttons():
                pw = panel.Width if panel.Width > 0 else 860
                ph = panel.Height if panel.Height > 0 else 580
                bx = (pw - 280) // 2
                btn_client.Location = Point(bx, ph - 210)
                btn_tech.Location = Point(bx, ph - 148)
                btn_back.Location = Point(bx - 80, ph - 80)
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
'@

Patch-File "app.py" $p3_old $p3_new "Add show_control_select / show_control_client / show_control_technician"

# -----------------------------------------------------------------------------
# PATCH 4 — app.py  (home screen — wire CONTROL button to show_control_select)
#   The home screen defines on_control but the function reference was missing.
# -----------------------------------------------------------------------------
Write-Host ""
Write-Host "[ PATCH 4 ]  app.py — wire CONTROL button on home screen" -ForegroundColor White

$p4_old = @'
            def on_repair(s, e):   self.show_repair_select()
            def on_transfer(s, e): self.show_transfer_select()
'@

$p4_new = @'
            def on_repair(s, e):   self.show_repair_select()
            def on_transfer(s, e): self.show_transfer_select()
            def on_control(s, e):  self.show_control_select()
'@

Patch-File "app.py" $p4_old $p4_new "Wire on_control handler on home screen"

# -----------------------------------------------------------------------------
Write-Host ""
Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host "  All patches applied. Review any [WARN] lines above." -ForegroundColor Cyan
Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host ""
