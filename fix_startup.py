f = open(r'D:\##usb redirect\techguy-usb-redirect\techguy_usb_redirect\app.py', 'r', encoding='utf-8')
content = f.read()
f.close()

# Print lines 22-42 so we can see exactly what's there
lines = content.splitlines()
print("=== CURRENT STARTUP SECTION ===")
for i, line in enumerate(lines):
    if 22 <= i+1 <= 42:
        print(f"{i+1}: {repr(line)}")

# Fix: replace everything between 'def startup' and 'def _set_icon' with correct code
import re

new_startup = '''    def startup(self):
        self._admin_unlocked = False
        self.transfer_files = []
        self.transfer_save_dir = os.path.expanduser("~")
        self.tech_delivery_channel_value = "Manual"
        self.main_window = toga.MainWindow(title="TECHGUYTOOL REDIRECT")
        self.main_window.size = (860, 620)
        self._set_win_dark()
        self.show_home()
        self.main_window.show()
        self._set_icon()'''

new_content = re.sub(
    r'    def startup\(self\):.*?(?=    def _set_icon)',
    new_startup + '\n\n',
    content,
    flags=re.DOTALL
)

if new_content != content:
    open(r'D:\##usb redirect\techguy-usb-redirect\techguy_usb_redirect\app.py', 'w', encoding='utf-8').write(new_content)
    print("\nFixed! startup() method replaced successfully.")
else:
    print("\nNO CHANGE - regex did not match. See lines above.")
