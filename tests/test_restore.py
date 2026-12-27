"""Ripristino esplicito dalla ricerca BLE, senza ricreare l'identità salvata."""

from dataclasses import replace
import sqlite3
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

import test_window as base
from termometri.archive import Settings
from termometri.sync import SensorUnavailable


class RestoreTests(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    setUp = base.WindowTests.setUp
    start = base.WindowTests.start
    history_packet = staticmethod(base.WindowTests.history_packet)

    def removed(self, sensor, *, sync=True):
        self.db.append(replace(sensor, at=self.at - 3600))
        settings = Settings("Veranda", (4, 32, 30, 82), False, False, True, False)
        self.db.save(sensor.address, settings)
        if sync:
            self.db.import_snapshot(self.history_packet(sensor, self.at - 600))
        self.db.register.archive_sensor(sensor.address, True)
        return settings

    def test_removed_device_shows_saved_name_and_resumes_incrementally(self):
        sensor = self.two
        key = sensor.address
        pref = self.removed(sensor)
        before = self.db.history(key, 0, self.at)
        position = self.db.history_position(key, self.at)
        with patch("termometri.window.Download") as job:
            w = self.start()
            for _ in range(2):
                w.receiver.send(sensor)
            self.app.processEvents()
            self.assertNotIn(key, w.empty.rows)
            row = w.empty.restores[key]
            self.assertTrue(row.isVisible())
            self.assertIn(pref.alias, row.title.text())
            self.assertEqual(row.restore.text(), "Ripristina")
            self.assertFalse(w.empty.add.isEnabled())
            self.assertEqual(self.db.history(key, 0, self.at), before)
            job.assert_not_called()
            self.assertNotIn(key, w.live)
            QTest.mouseClick(row.restore, Qt.LeftButton)
            self.assertEqual(w.selected, key)
            self.assertTrue(w.detail.isVisible())
            self.assertEqual(w.preferences[key], pref)
            self.assertNotIn(key, self.db.register.archived())
            self.assertEqual(self.db.history(key, 0, self.at - 60), before)
            self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 1)
            job.assert_called_once()
            self.assertEqual(job.call_args.kwargs["plan"].anchor, position[0])
            self.assertFalse(w.restore_nearby(key))
            job.call_args.args[2](None, SensorUnavailable("Interrotto"))
            w.receiver.send(replace(sensor, at=self.at + 1))
            self.assertEqual(job.call_count, 2)
            job.call_args.args[2](self.history_packet(sensor, self.at - 120), "")
            w.close()
            reopened = self.start()
            self.assertEqual(reopened.preferences[key], pref)
            self.assertEqual(set(reopened.tiles), {key})
            self.assertTrue(set(before).issubset(self.db.history(key, 0, self.at)))
            live_minutes = {sensor.at // 60, (self.at + 1) // 60}
            self.assertEqual(self.db.summary(key)[0], len(before) + 1 + len(live_minutes))

    def test_cancel_does_not_restore_and_other_settings_are_independent(self):
        self.db.append(self.one)
        self.removed(self.two)
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.receiver.send(self.two)
            w.add_sensor.click()
            w.empty.cancel.click()
            self.assertIn(self.two.address, self.db.register.archived())
            self.assertNotIn(self.two.address, w.samples)
            w.show_search()
            self.assertIn(self.two.address, w.empty.restores)
            self.assertTrue(w.set_archived(self.two.address, False))
            self.assertNotIn(self.two.address, w.nearby.items)
            w.show_search()
            self.assertFalse(w.empty.restores)
            job.assert_not_called()

    def test_wrong_model_replaced_and_same_short_code_never_claim_saved_data(self):
        self.removed(self.two)
        self.db.append(replace(self.one, at=self.at - 900))
        successor = replace(self.one, address="00:00:00:00:DD:EE", model="TP349")
        self.db.append(successor)
        self.db.register.replace(self.one.address, successor.address, self.at // 60 * 60 - 60)
        w = self.start()
        w.show_search()
        other = replace(self.two, address="00:00:00:11:00:01")
        w.receiver.send(self.one)
        w.receiver.send(replace(self.two, model="TP350S"))
        w.receiver.send(other)
        self.assertEqual(set(w.nearby.items), {other.address})
        self.assertFalse(w.empty.restores)
        self.assertFalse(w.restore_nearby(self.one.address))
        w.receiver.send(self.two)
        self.assertIn(self.two.address, w.empty.restores)
        self.assertFalse(w.enroll_nearby([self.two.address]))
        self.assertEqual(self.db.register.periods(successor.address)[0].address, self.one.address)

    def test_elapsed_selection_and_stale_packet_wait_for_fresh_ble(self):
        s = replace(self.two, radio_time=True)
        self.removed(s, sync=False)
        with (patch("termometri.window.Download") as job,
              patch("termometri.window.time", return_value=self.at) as clock):
            w = self.start()
            w.receiver.send(replace(s, at=self.at - 1200))
            self.assertFalse(w.nearby.items)
            w.receiver.send(s)
            clock.return_value += 91
            self.assertFalse(w.restore_nearby(s.address))
            self.assertIn(s.address, self.db.register.archived())
            w.receiver.send(replace(s, at=self.at + 91))
            clock.return_value += 30
            self.assertTrue(w.restore_nearby(s.address))
            job.assert_not_called()
            self.assertNotIn(s.address, w.live)
            self.assertIn(s.address, w.recovery.pending)
            self.assertEqual(len(self.db.synced_sensors()), 1)
            w.receiver.send(replace(s, at=self.at + 121))
            job.assert_called_once()

    def test_restoring_live_only_preserves_other_choices(self):
        sensor = replace(self.two, model="TP349")
        self.removed(sensor, sync=False)
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.receiver.send(sensor)
            w.receiver.send(self.one)
            w.empty.rows[self.one.address].click()
            w.empty.restores[sensor.address].restore.click()
            self.assertEqual(set(w.tiles), {sensor.address})
            self.assertEqual(w.empty.checked(), [self.one.address])
            self.assertTrue(w.empty.isVisible())
            job.assert_not_called()

    def test_rollback_leaves_archived_sensor_and_preferences_untouched(self):
        pref = self.removed(self.two, sync=False)
        self.db.db.execute("""CREATE TRIGGER reject_test BEFORE INSERT ON history_enrollment
                           BEGIN SELECT RAISE(ABORT, 'prova'); END""")
        w = self.start()
        w.receiver.send(self.two)
        with self.assertLogs(level="ERROR"):
            self.assertFalse(w.restore_nearby(self.two.address))
        self.assertIn(self.two.address, self.db.register.archived())
        self.assertNotIn(self.two.address, w.tiles)
        self.assertEqual(self.db.settings(self.two.address), pref)

    def test_removal_then_rediscovery_while_other_transfer_runs(self):
        self.db.append(self.two)
        self.db.append(self.one)
        with patch("termometri.window.Download") as job:
            w = self.start()
            self.assertTrue(w.set_archived(self.two.address, True))
            w.download.click()
            w.receiver.send(self.two)
            w.show_search()
            w.empty.restores[self.two.address].restore.click()
            job.assert_called_once()
            job.call_args.args[2](None, "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 2)
            self.assertEqual(job.call_args.args[0].address, self.two.address)
