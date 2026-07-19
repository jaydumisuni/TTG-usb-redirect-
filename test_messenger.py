import json
import unittest
from unittest.mock import patch

from utils import messenger


class DummyResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class MessengerTests(unittest.TestCase):
    def test_build_access_key_message(self):
        message = messenger.build_access_key_message("TK-12345678", "192.168.1.10", 50000, 60)
        self.assertIn("TK-12345678", message)
        self.assertIn("192.168.1.10:50000", message)
        self.assertIn("60 minute", message)

    @patch("utils.messenger.settings.TELEGRAM_BOT_TOKEN", "test-token")
    @patch("utils.messenger.urllib.request.urlopen")
    def test_telegram_send_uses_bot_api(self, mock_urlopen):
        mock_urlopen.return_value = DummyResponse({"ok": True, "result": {"message_id": 1}})

        messenger.send_telegram_message("12345", "hello world")

        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertIn("/bottest-token/sendMessage", request.full_url)
        self.assertEqual(payload["chat_id"], "12345")
        self.assertEqual(payload["text"], "hello world")

    @patch("utils.messenger.settings.WHATSAPP_ACCESS_TOKEN", "wa-token")
    @patch("utils.messenger.settings.WHATSAPP_PHONE_NUMBER_ID", "123456789")
    @patch("utils.messenger.settings.WHATSAPP_API_VERSION", "v22.0")
    @patch("utils.messenger.urllib.request.urlopen")
    def test_whatsapp_send_uses_graph_api(self, mock_urlopen):
        mock_urlopen.return_value = DummyResponse({"messages": [{"id": "abc"}]})

        messenger.send_whatsapp_message("+260123456789", "hello world")

        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertIn("/v22.0/123456789/messages", request.full_url)
        self.assertEqual(payload["to"], "+260123456789")
        self.assertEqual(payload["text"]["body"], "hello world")
        self.assertEqual(request.headers["Authorization"], "Bearer wa-token")


if __name__ == "__main__":
    unittest.main()
