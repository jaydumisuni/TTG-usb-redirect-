import threading
import time
import unittest

from admin import key_manager
from network import client, server


class AuthFlowTests(unittest.TestCase):
    def tearDown(self):
        client.disconnect()
        server.stop()
        time.sleep(0.2)

    def _wait_for(self, predicate, timeout=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(0.05)
        return False

    def test_key_manager_lifecycle(self):
        key = key_manager.generate_key(ttl_minutes=1)
        self.assertTrue(key.startswith("TK-"))
        self.assertTrue(key_manager.validate_key(key))
        self.assertFalse(key_manager.validate_key("bad-key"))
        self.assertTrue(any(item["key"] == key for item in key_manager.list_keys()))
        key_manager.revoke_key(key)
        self.assertFalse(any(item["key"] == key for item in key_manager.list_keys()))

    def test_invalid_key_is_rejected(self):
        statuses = []
        events = []
        port = server.start(
            host="127.0.0.1",
            port=0,
            on_client_event=lambda event, sess: events.append((event, sess)),
        )

        worker = threading.Thread(
            target=client.connect,
            kwargs={
                "host": "127.0.0.1",
                "port": port,
                "name": "BadKeyClient",
                "device_info": {"name": "Test Device", "id": "USB\\VID_0000&PID_0000"},
                "on_status": statuses.append,
                "auth_key": "BAD-KEY",
            },
            daemon=True,
        )
        worker.start()
        worker.join(timeout=5)

        self.assertFalse(worker.is_alive())
        self.assertFalse(any(event == "connected" for event, _ in events))
        self.assertTrue(any("invalid_key" in status for status in statuses))

    def test_valid_key_connects(self):
        statuses = []
        events = []
        key = key_manager.generate_key(ttl_minutes=1)
        port = server.start(
            host="127.0.0.1",
            port=0,
            on_client_event=lambda event, sess: events.append((event, sess)),
        )

        worker = threading.Thread(
            target=client.connect,
            kwargs={
                "host": "127.0.0.1",
                "port": port,
                "name": "GoodKeyClient",
                "device_info": {"name": "Test Device", "id": "USB\\VID_0000&PID_0000"},
                "on_status": statuses.append,
                "auth_key": key,
            },
            daemon=True,
        )
        worker.start()

        self.assertTrue(self._wait_for(lambda: any(event == "connected" for event, _ in events)))
        self.assertIn("connected", statuses)
        self.assertIn("redirect_active", statuses)

        client.disconnect()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())

    def test_missing_key_is_rejected_when_required(self):
        statuses = []
        events = []
        port = server.start(
            host="127.0.0.1",
            port=0,
            require_key=True,
            on_client_event=lambda event, sess: events.append((event, sess)),
        )

        worker = threading.Thread(
            target=client.connect,
            kwargs={
                "host": "127.0.0.1",
                "port": port,
                "name": "NoKeyClient",
                "device_info": {"name": "Test Device", "id": "USB\\VID_0000&PID_0000"},
                "on_status": statuses.append,
            },
            daemon=True,
        )
        worker.start()
        worker.join(timeout=5)

        self.assertFalse(worker.is_alive())
        self.assertFalse(any(event == "connected" for event, _ in events))
        self.assertTrue(any("key_required" in status for status in statuses))


if __name__ == "__main__":
    unittest.main()
