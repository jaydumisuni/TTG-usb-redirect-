import tempfile
import threading
import time
import unittest
from pathlib import Path

from transfer import receiver, sender


class TransferFlowTests(unittest.TestCase):
    def tearDown(self):
        receiver.stop()
        time.sleep(0.2)

    def _wait_for(self, predicate, timeout=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(0.05)
        return False

    def test_file_transfer_round_trip(self):
        statuses = []
        ports = []

        with tempfile.TemporaryDirectory() as source_dir, tempfile.TemporaryDirectory() as target_dir:
            source_path = Path(source_dir) / "sample.bin"
            source_path.write_bytes(b"transfer-test" * 8192)

            worker = threading.Thread(
                target=receiver.start,
                kwargs={
                    "save_dir": target_dir,
                    "on_status": statuses.append,
                    "on_incoming": lambda filename, filesize: True,
                    "port": 0,
                    "on_listening": ports.append,
                },
                daemon=True,
            )
            worker.start()

            self.assertTrue(self._wait_for(lambda: bool(ports)))

            sender.send_files("127.0.0.1", [str(source_path)], port=ports[0], on_status=statuses.append)

            received_path = Path(target_dir) / source_path.name
            self.assertTrue(self._wait_for(received_path.exists))
            self.assertEqual(source_path.read_bytes(), received_path.read_bytes())
            self.assertTrue(any(status.startswith("Saved:") for status in statuses))

            receiver.stop()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())

    def test_rejected_file_is_not_saved(self):
        statuses = []
        ports = []

        with tempfile.TemporaryDirectory() as source_dir, tempfile.TemporaryDirectory() as target_dir:
            source_path = Path(source_dir) / "rejected.txt"
            source_path.write_text("no thanks", encoding="utf-8")

            worker = threading.Thread(
                target=receiver.start,
                kwargs={
                    "save_dir": target_dir,
                    "on_status": statuses.append,
                    "on_incoming": lambda filename, filesize: False,
                    "port": 0,
                    "on_listening": ports.append,
                },
                daemon=True,
            )
            worker.start()

            self.assertTrue(self._wait_for(lambda: bool(ports)))

            sender.send_files("127.0.0.1", [str(source_path)], port=ports[0], on_status=statuses.append)

            received_path = Path(target_dir) / source_path.name
            time.sleep(0.3)
            self.assertFalse(received_path.exists())
            self.assertTrue(any("Rejected:" in status for status in statuses))

            receiver.stop()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
