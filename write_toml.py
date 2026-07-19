import pathlib
content = """[tool.briefcase]
project_name = "TECHGUYTOOL USB REDIRECT"
bundle = "com.techguy712"
version = "1.0.0"
license.text = "Private"
author = "THETECHGUY Digtal Solutions"

[tool.briefcase.app.techguy-usb-redirect]
formal_name = "TECHGUYTOOL USB REDIRECT"
description = "Remote USB device sharing for technicians"
icon = "techguy_usb_redirect/resources/techguy-usb-redirect"
sources = ["techguy_usb_redirect", "config", "core", "network", "usbio", "gui", "admin", "utils"]
requires = ["toga", "pyusb"]

[tool.briefcase.app.techguy-usb-redirect.windows]
requires = ["toga-winforms"]

[tool.briefcase.app.techguy-usb-redirect.macOS]
requires = ["toga-cocoa"]

[tool.briefcase.app.techguy-usb-redirect.android]
requires = ["toga-android"]
"""
pathlib.Path("pyproject.toml").write_text(content, encoding="utf-8")
print("Written OK")
