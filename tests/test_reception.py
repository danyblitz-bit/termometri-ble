"""Ricezione Windows in ritardo, anche con una risposta di scansione più recente."""

from dataclasses import replace
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from termometri.radio import Receiver, receive
import test_window as base


def announcement(sample, capture, scan, *, payload_on_scan=False):
    data = b"\x00\x3e\x02\x00\x00"
    section = SimpleNamespace(company_id=0xC8C2, data=data)

    def event(at, content):
        return SimpleNamespace(
            advertisement=SimpleNamespace(manufacturer_data=content),
            timestamp=datetime.fromtimestamp(at, timezone.utc),
            raw_signal_strength_in_dbm=-71,
        )

    pair = SimpleNamespace(adv=event(capture, [] if payload_on_scan else [section]),
                           scan=event(scan, [section] if payload_on_scan else []))
    adv = SimpleNamespace(local_name=sample.model, rssi=-50,
                          manufacturer_data={section.company_id: data}, platform_data=(None, pair))
    return SimpleNamespace(address=sample.address), adv


class Reception(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    setUp = base.WindowTests.setUp
    start = base.WindowTests.start
    history_packet = staticmethod(base.WindowTests.history_packet)

    def test_windows_uses_data_event_even_if_scan_response_is_fresh(self):
        data = []
        radio = Receiver(data.append, self.fail)
        with patch("termometri.radio.time", return_value=self.at):
            dev, adv = announcement(self.two, self.at - 1200, self.at)
            radio.on_packet(dev, adv)
            self.assertEqual(data[0].at, self.at - 1200)
            self.assertEqual(data[0].rssi, -71)
            self.assertIsNone(radio.recent_device(self.two))
            self.assertIsNone(receive(dev, adv))
            dev, adv = announcement(self.two, self.at - 2, self.at - 100)
            radio.on_packet(dev, adv)
            self.assertEqual(data[-1].at, self.at - 2)
            self.assertEqual(receive(dev, adv).at, self.at - 2)
            self.assertIs(radio.recent_device(self.two), dev)

    def test_payload_on_scan_response_and_invalid_windows_timestamp(self):
        data = []
        radio = Receiver(data.append, self.fail)
        with patch("termometri.radio.time", return_value=self.at):
            dev, adv = announcement(self.two, self.at - 80, self.at - 3, payload_on_scan=True)
            radio.on_packet(dev, adv)
            self.assertEqual(data[-1].at, self.at - 3)
            adv.platform_data[1].scan.timestamp = None
            radio.on_packet(dev, adv)
            self.assertEqual(len(data), 1)
            dev, adv = announcement(self.two, self.at + 900, self.at)
            radio.on_packet(dev, adv)
            self.assertEqual(len(data), 1)

    def test_late_event_preserves_real_extremes_and_current_value(self):
        sample = replace(self.two, at=self.at // 60 * 60 + 50)
        self.db.append(sample)
        before = self.db.summary(sample.address)
        late = replace(sample, at=sample.at - 40, celsius=29.4, humidity=70)
        self.assertTrue(self.db.append(late, backfill=True))
        self.assertFalse(self.db.append(late, backfill=True))
        self.assertEqual(self.db.last[sample.address], sample)
        self.assertEqual(self.db.summary(sample.address), before)
        points = self.db.plot_rows(sample.address, sample.at - 50, sample.at)
        self.assertEqual([p[1] for p in points], [29.4, sample.celsius])
        _, row = self.db.export_rows(sample.address, sample.at - 50, sample.at)
        self.assertEqual(row[8], "29,4")
        self.assertEqual(row[11], 2)

    def test_delayed_packets_fill_history_without_alerts_or_spurious_reconnect(self):
        old = replace(self.two, at=self.at - 1300)
        self.db.append(old)
        self.db.import_snapshot(self.history_packet(old, old.at - 180))
        with (patch("termometri.window.Download") as job,
              patch("termometri.window.time", return_value=self.at),
              patch("termometri.radio.time", return_value=self.at)):
            w = self.start()
            job.call_args.args[2](None, "")
            w.observe(old)
            radio = Receiver(w.packet.emit, self.fail)
            late = announcement(old, self.at - 1195, self.at)
            with patch.object(w, "evaluate") as alert:
                radio.on_packet(*late)
                radio.on_packet(*late)
                self.assertEqual(job.call_count, 1)
                self.assertEqual(w.samples[old.address], old)
                self.assertIn(old.address, w.out_of_range)
                alert.assert_not_called()
            self.assertEqual(self.db.history(old.address, self.at-1200, self.at-1190),
                             [(self.at - 1195, 20, 62)])
            radio.on_packet(*announcement(old, self.at, self.at))
            self.assertEqual(job.call_count, 2)
            self.assertEqual(w.samples[old.address].at, self.at)
            self.assertNotIn(old.address, w.out_of_range)
            job.call_args.args[2](None, "")
            radio.on_packet(*announcement(old, self.at - 600, self.at))
            self.assertEqual(w.samples[old.address].at, self.at)
            self.assertEqual(self.db.last[old.address].at, self.at)
            self.assertEqual(self.db.history(old.address, self.at-605, self.at-590),
                             [(self.at - 600, 20, 62)])
            self.assertEqual(job.call_count, 2)
            self.assertEqual(len(self.db.plot_rows(old.address, self.at-1200, self.at)), 3)
