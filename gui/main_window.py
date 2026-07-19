import toga
from toga.style import Pack
from gui import client_panel, technician_panel

class MainWindow:
    def __init__(self, app):
        self.app = app
        self.box = toga.Box(style=Pack(direction="column", padding=40, alignment="center"))
        title     = toga.Label("TECHGUY USB REDIRECT", style=Pack(font_size=20, font_weight="bold", padding_bottom=30))
        btn_client = toga.Button("Client Mode", on_press=self._go_client, style=Pack(padding=10, width=240))
        btn_tech   = toga.Button("Technician Mode", on_press=self._go_technician, style=Pack(padding=10, width=240))
        self.box.add(title, btn_client, btn_tech)

    def _go_client(self, w):
        self.app.main_window.content = client_panel.ClientPanel(self.app).box
        self.app.main_window.title = "TECHGUY USB REDIRECT — Client"

    def _go_technician(self, w):
        self.app.main_window.content = technician_panel.TechnicianPanel(self.app).box
        self.app.main_window.title = "TECHGUY USB REDIRECT — Technician"

