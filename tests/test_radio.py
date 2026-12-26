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
    def test_reconnect_reuses_only_recent_valid_advertisements(self):
        from dataclasses import replace
        from types import SimpleNamespace

        seen = []
        radio = Receiver(seen.append, self.fail)
        device = SimpleNamespace(address="00:00:00:00:ab:cd")
        packet = SimpleNamespace(local_name="TP351S", rssi=-61,
                                 manufacturer_data={0xC8C2: bytes.fromhex("0032020000")})
        with patch("termometri.radio.monotonic", return_value=100) as clock:
            radio.on_packet(device, packet)
            sample, = seen
            self.assertIs(radio.recent_device(sample), device)
            self.assertIsNone(radio.recent_device(replace(sample, model="TP350S")))
            self.assertIsNone(radio.recent_device(replace(sample, address="00:00:00:00:11:22")))
            clock.return_value += 20
            packet.manufacturer_data.clear()
            radio.on_packet(device, packet)
            self.assertIsNone(radio.recent_device(sample))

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
