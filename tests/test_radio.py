from threading import Event
import unittest
from unittest.mock import patch

from termometri.radio import Receiver


class ScannerStub:
    starts = 0
    stops = 0

    def __init__(self, callback):
        self.callback = callback

    async def __aenter__(self):
        ScannerStub.starts += 1
        if ScannerStub.starts == 1:
            raise OSError("radio assente")
        return self

    async def __aexit__(self, *exc):
        ScannerStub.stops += 1


class RadioTests(unittest.TestCase):
    def test_failure_retry_restart_close(self):
        failed, started, restarted = Event(), Event(), Event()
        ScannerStub.starts = ScannerStub.stops = 0

        def status(message):
            if "non disponibile" in message:
                failed.set()
            elif message == "In ascolto":
                (restarted if started.is_set() else started).set()

        with patch("termometri.radio.BleakScanner", ScannerStub), self.assertLogs(level="ERROR"):
            scanner = Receiver(self.fail, status)
            scanner.start()
            try:
                self.assertTrue(failed.wait(3))
                scanner.restart.set()
                self.assertTrue(started.wait(3))
                scanner.restart.set()
                self.assertTrue(restarted.wait(3))
            finally:
                scanner.close()
        self.assertFalse(scanner.is_alive())
        self.assertEqual((ScannerStub.starts, ScannerStub.stops), (3, 2))
