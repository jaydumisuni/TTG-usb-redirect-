import urllib.request, json
from config import settings


class DeliveryError(Exception):
    pass


def send_telegram_message(chat_id, text):
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    data = json.dumps({"chat_id": chat_id, "text": text}).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
        data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)
    except Exception as e:
        raise DeliveryError(str(e))


def notify_admin(text):
    send_telegram_message(settings.ADMIN_CHAT_ID, text)


def build_access_key_message(key, host, port, ttl_minutes):
    return (f"New TechGuyTool access key generated:\n"
            f"Key: {key}\n"
            f"Connect: {host}:{port}\n"
            f"Expires: {ttl_minutes} minute(s)")


def send_access_key(channel, recipient, key, host, port, ttl_minutes):
    msg = build_access_key_message(key, host, port, ttl_minutes)
    channel = str(channel or "").strip().lower()
    if channel == "telegram":
        send_telegram_message(recipient, msg)
    elif channel == "whatsapp":
        raise DeliveryError("WhatsApp delivery not configured")
    # manual — do nothing, technician shares key themselves