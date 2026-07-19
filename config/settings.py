import os

# TECHGUY USB REDIRECT Central Config

APP_NAME = "TECHGUY USB REDIRECT"
VERSION = "1.0.0"
PROTOCOL_V = "1.0"


def _int_env(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


# Network
DEFAULT_PORT = 50000        # USB/IP standard port
DEFAULT_HOST = "0.0.0.0"    # Technician listens on all interfaces
BUFFER_SIZE = 65536
REQUIRE_KEY = False
ACCESS_KEY_TTL_MINUTES = _int_env("TECHGUY_ACCESS_KEY_TTL_MINUTES", 60)

# Relay server
RELAY_URL = os.getenv("TECHGUY_RELAY_URL", "https://robust-peace-production-0630.up.railway.app").strip()

# Messaging
TELEGRAM_BOT_TOKEN = os.getenv("TECHGUY_TELEGRAM_BOT_TOKEN", "8645737634:AAEy7MnHA2CZr5dmBlas6zL84aLFTfCF1X4").strip()
TELEGRAM_BOT_USERNAME = os.getenv("TECHGUY_BOT_USERNAME", "HunterNotify_bot").strip()  # set to your bot @username
WHATSAPP_ACCESS_TOKEN = os.getenv("TECHGUY_WHATSAPP_ACCESS_TOKEN", "").strip()
WHATSAPP_PHONE_NUMBER_ID = os.getenv("TECHGUY_WHATSAPP_PHONE_NUMBER_ID", "").strip()
WHATSAPP_API_VERSION = os.getenv("TECHGUY_WHATSAPP_API_VERSION", "v22.0").strip() or "v22.0"

# Modes
MODE_CLIENT = "client"
MODE_TECHNICIAN = "technician"
MODE_ADMIN = "admin"      # Phase 2 only

# Session status values
STATUS_CONNECTING = "connecting"
STATUS_ACTIVE = "active"
STATUS_DISCONNECTED = "disconnected"
STATUS_ERROR = "error"

# Bot + Auth
ADMIN_CHAT_ID  = os.getenv("TECHGUY_ADMIN_CHAT_ID", "").strip()
BETA_CUTOFF    = "2025-07-30"
REQUIRE_KEY    = False     # set True after beta ends
