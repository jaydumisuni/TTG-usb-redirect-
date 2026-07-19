import threading
import time
import unittest

from network import client, server


class CoreFlowTests(unittest.TestCase):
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

    def test_connect_and_disconnect(self):
        events = []
        statuses = []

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
                "name": "TestClient",
                "device_info": {"name": "Test Device", "id": "USB\\VID_0000&PID_0000"},
                "on_status": statuses.append,
            },
            daemon=True,
        )
        worker.start()

        self.assertTrue(self._wait_for(lambda: any(event == "connected" for event, _ in events)))
        self.assertIn("connected", statuses)
        self.assertIn("redirect_active", statuses)
        self.assertEqual(events[0][1]["name"], "TestClient")

        client.disconnect()
        worker.join(timeout=5)

        self.assertFalse(worker.is_alive())
        self.assertTrue(self._wait_for(lambda: any(event == "disconnected" for event, _ in events)))
        self.assertEqual(statuses[-1], "disconnected")

    def test_chat_round_trip(self):
        server_messages = []
        client_messages = []

        port = server.start(
            host="127.0.0.1",
            port=0,
            on_chat=server_messages.append,
        )

        worker = threading.Thread(
            target=client.connect,
            kwargs={
                "host": "127.0.0.1",
                "port": port,
                "name": "ChatClient",
                "device_info": {"name": "Chat Device", "id": "USB\\VID_1111&PID_2222"},
                "on_chat": client_messages.append,
            },
            daemon=True,
        )
        worker.start()

        self.assertTrue(self._wait_for(lambda: server._conn is not None))

        server.send_chat("Hello client")
        self.assertTrue(self._wait_for(lambda: client_messages == ["Hello client"]))

        client.send_chat("Hello server")
        self.assertTrue(self._wait_for(lambda: server_messages == ["Hello server"]))

        client.disconnect()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
