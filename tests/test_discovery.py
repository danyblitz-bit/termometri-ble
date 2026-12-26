"""Ricerca passiva, consenso esplicito e prima sincronizzazione."""

from dataclasses import replace
import sqlite3
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
import test_window as base
from termometri.sync import SensorUnavailable


class DiscoveryTests(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    setUp = base.WindowTests.setUp
    start = base.WindowTests.start
    history_packet = staticmethod(base.WindowTests.history_packet)

    def test_first_run_discovers_without_saving_or_connecting(self):
        with patch("termometri.window.Download") as job, patch("termometri.window.Window.evaluate") as alerts:
            w = self.start()
            for item in (self.one, self.one, self.two):
                w.receiver.send(item)
            self.assertTrue(w.empty.isVisible())
            self.assertEqual(len(w.empty.rows), 2)
            self.assertFalse(w.empty.add.isEnabled())
            self.assertFalse(w.samples)
            self.assertFalse(self.db.last)
            self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 0)
            alerts.assert_not_called()
            job.assert_not_called()
            row = w.empty.rows[self.two.address]
            QTest.mouseClick(row, Qt.LeftButton)
            newer = replace(self.two, at=self.at, celsius=23.8)
            w.receiver.send(newer)
            self.assertTrue(row.isChecked())
            self.assertIn("23,8", row.accessibleName())
            w.empty.add.click()
            self.assertEqual(set(w.tiles), {self.two.address})
            self.assertEqual(self.db.last[self.two.address], newer)
            self.assertEqual(w.selected, self.two.address)
            self.assertTrue(w.detail.isVisible())
            self.assertEqual(job.call_args.args[0], newer)
            self.assertIsNone(job.call_args.kwargs["plan"].anchor)
            self.assertEqual(alerts.call_count, 1)
            w.receiver.send(self.one)
            self.assertNotIn(self.one.address, self.db.last)
            self.assertEqual(job.call_count, 1)

    def test_multiple_selection_queue_and_restart_if_first_download_fails(self):
        with patch("termometri.window.Download") as job:
            w = self.start()
            for s in (self.two, self.one):
                w.receiver.send(s)
                w.empty.rows[s.address].click()
            w.empty.add.click()
            self.assertEqual(len(w.tiles), 2)
            self.assertEqual(job.call_count, 1)
            first = job.call_args.args[0]
            job.call_args.args[2](None, SensorUnavailable("Assente"))
            self.app.processEvents()
            second = job.call_args.args[0]
            self.assertNotEqual(first.address, second.address)
            job.call_args.args[2](self.history_packet(second, self.at), "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 2)
            self.assertIn(first.address, w.recovery.pending)
            w.close()
            reopened = self.start()
            self.assertEqual({s.address for s in reopened.batch.sensors}, {self.one.address, self.two.address})
            self.assertFalse(reopened.empty.isVisible())

    def test_known_devices_keep_recording_while_choosing_and_cancel_is_safe(self):
        self.db.append(self.two)
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.receiver.send(self.two)
            w.receiver.send(self.one)
            self.assertTrue(w.detail.isVisible())
            w.add_sensor.click()
            self.assertTrue(w.empty.isVisible())
            self.assertNotIn(self.two.address, w.empty.rows)
            w.empty.rows[self.one.address].click()
            w.receiver.send(replace(self.two, at=self.at, celsius=25))
            self.assertEqual(self.db.last[self.two.address].celsius, 25)
            w.empty.cancel.click()
            self.assertTrue(w.detail.isVisible())
            self.assertNotIn(self.one.address, self.db.last)
            w.search_action.trigger()
            self.assertFalse(w.empty.rows[self.one.address].isChecked())
            job.assert_not_called()

    def test_stale_and_removed_devices_cannot_be_added_by_mistake(self):
        self.db.append(self.one)
        with patch("termometri.window.time", return_value=self.at) as clock:
            w = self.start()
            self.assertTrue(w.set_archived(self.one.address, True))
            w.receiver.send(self.one)
            w.receiver.send(replace(self.two, radio_time=True, at=self.at - 600))
            self.assertFalse(w.empty.rows)
            w.receiver.send(self.two)
            w.empty.rows[self.two.address].click()
            clock.return_value += 180
            w.empty.add.click()
            self.assertNotIn(self.two.address, self.db.last)
            self.assertFalse(w.empty.rows)
            self.assertFalse(w.empty.add.isEnabled())
            self.assertTrue(w.set_archived(self.one.address, False))

    def test_live_only_models_do_not_start_history_and_qr_can_use_discovery(self):
        with patch("termometri.window.Download") as job:
            w = self.start()
            s = replace(self.two, model="TP349")
            w.receiver.send(s)
            w.empty.rows[s.address].click()
            w.empty.add.click()
            self.assertIn(s.address, w.live)
            job.assert_not_called()
            w.receiver.send(self.one)
            w.add_qr(self.one.address)
            self.assertEqual(w.selected, self.one.address)
            self.assertNotIn(self.one.address, w.qr_pending)
            self.assertEqual(job.call_count, 1)

    def test_selection_rolls_back_if_an_insert_fails(self):
        self.db.db.execute("""CREATE TRIGGER stop_test BEFORE INSERT ON measurements
                              WHEN NEW.address='00:00:00:00:00:01' BEGIN
                              SELECT RAISE(ABORT, 'prova'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.enroll([self.one, self.two])
        self.assertFalse(self.db.last)
        self.assertFalse(self.db.synced_sensors())
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 0)


    def test_selecting_after_a_pause_keeps_choice_and_waits_for_fresh_signal(self):
        with patch("termometri.window.Download") as job, patch("termometri.window.time") as clock:
            clock.return_value = self.at
            w = self.start()
            sample = replace(self.two, radio_time=True)
            w.receiver.send(sample)
            w.empty.rows[sample.address].click()
            clock.return_value += 35
            self.assertTrue(w.enroll_nearby(w.empty.checked()))
            self.assertIn(sample.address, w.tiles)
            self.assertNotIn(sample.address, w.live)
            self.assertIn(sample.address, w.recovery.pending)
            job.assert_not_called()
            w.receiver.send(replace(sample, at=self.at + 36))
            job.assert_called_once()

    def test_add_while_existing_download_runs(self):
        self.db.append(self.two)
        self.db.import_snapshot(self.history_packet(self.two, self.at - 600))
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.assert_called_once()
            w.add_sensor.click()
            w.receiver.send(self.one)
            w.empty.rows[self.one.address].click()
            w.empty.add.click()
            job.assert_called_once()
            job.call_args.args[2](None, "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 2)
            self.assertEqual(job.call_args.args[0], self.one)
            job.call_args.args[2](None, "")
            w.receiver.send(replace(self.one, at=self.at))
            self.assertEqual(job.call_count, 2)

    def test_qr_wait_uses_the_same_entry_point_and_wifi_does_not_enter_search(self):
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.add_qr(self.two.address)
            w.receiver.send(replace(self.two, at=self.at - 300, radio_time=True))
            w.receiver.send(replace(self.one, model="TP361", rssi="Wi-Fi"))
            self.assertFalse(w.nearby.items)
            self.assertFalse(w.samples)
            w.receiver.send(self.two)
            job.assert_called_once()
            self.assertFalse(w.qr_pending)
            self.assertEqual(set(w.samples), {self.two.address})
            self.assertEqual(self.db.synced_sensors(), (self.two,))


    def test_device_lost_during_search_requires_a_new_selection(self):
        w = self.start()
        self.addCleanup(lambda: w.set_language("it"))
        w.receiver.send(self.two)
        w.empty.rows[self.two.address].click()
        w.set_language("en")
        self.assertIn("Add (1)", w.empty.add.text())
        w.unit.click()
        self.assertIn("°F", w.empty.rows[self.two.address].accessibleName())
        w.status.emit("Bluetooth non disponibile · nuovo tentativo tra 10 s")
        self.assertFalse(w.nearby.items)
        self.assertFalse(w.empty.add.isEnabled())
        w.status.emit("In ascolto")
        w.receiver.send(self.two)
        self.assertFalse(w.empty.rows[self.two.address].isChecked())
        w.retry.click()
        self.assertTrue(w.receiver.restart.is_set())
        self.assertFalse(w.empty.rows)

    def test_same_short_code_and_different_full_address_stay_separate(self):
        with patch("termometri.window.Download") as job:
            w = self.start()
            a = self.two
            b = replace(a, address="00:00:00:11:00:01")
            w.receiver.send(a)
            w.receiver.send(b)
            self.assertEqual(len(w.empty.rows), 2)
            w.empty.rows[b.address].click()
            w.empty.add.click()
            self.assertEqual(set(self.db.last), {b.address})
            self.assertEqual(job.call_args.args[0], b)

    def test_selection_does_not_transfer_to_a_different_model(self):
        w = self.start()
        w.receiver.send(self.two)
        w.empty.rows[self.two.address].click()
        w.receiver.send(replace(self.two, model="TP350S", at=self.at))
        self.assertFalse(w.empty.add.isEnabled())
        self.assertFalse(self.db.last)
