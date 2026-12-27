"""Continuità della stanza, scelta da Bluetooth, annullamento e integrità."""

from dataclasses import replace
import sqlite3
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtTest import QTest

import test_window as base
from termometri.archive import Archive, Settings
from termometri.sync import SensorUnavailable


class RoomTests(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    start = base.WindowTests.start

    def setUp(self):
        base.WindowTests.setUp(self)
        self.minute = self.at // 60 * 60
        self.old = replace(self.one, at=self.minute-3600, battery=2)
        self.fresh = replace(self.two, model="TP350S", at=self.at)
        self.a, self.b = self.old.address, self.fresh.address
        self.pref = Settings("Veranda", (-5.5, 28.7, 26, 82), False, False, True, False)
        self.db.append(self.old)
        self.db.save(self.a, self.pref)
        self.db.set_visible_from(self.a, self.old.at-60)

    def test_existing_sensor_uses_room_and_gets_original_settings_on_undo(self):
        other = Settings("Prova", (1, 35, None, 96))
        self.db.append(self.fresh)
        self.db.save(self.b, other)
        self.db.set_visible_from(self.b, self.minute)
        self.db.register.replace(self.a, self.b, self.minute)
        self.assertEqual(self.db.settings(self.b), self.pref)
        self.assertEqual(self.db.visible_from(self.b), self.old.at-60)
        changed = replace(self.pref, sound=True, alias="Esterno")
        self.db.save(self.b, changed)
        self.db.set_visible_from(self.b, 0)
        self.db.register.undo(self.b)
        self.assertEqual(self.db.settings(self.a), changed)
        self.assertEqual(self.db.settings(self.b), other)
        self.assertEqual(self.db.visible_from(self.b), self.minute)
        self.assertEqual(self.db.visible_from(self.a), 0)

    def test_repeated_replacement_sqlite_csv_and_reopening(self):
        self.db.replace_nearby(self.a, self.fresh, self.minute-60)
        third = replace(self.fresh, address="00:00:00:00:AA:BB", celsius=29)
        self.db.append(replace(self.fresh, at=self.minute-45), backfill=True)
        self.db.replace_nearby(self.b, third, self.minute)
        reopened = Archive(self.db.path)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.settings(third.address), self.pref)
        self.assertEqual(reopened.register.retired(), {self.a, self.b})
        self.assertEqual(reopened.visible_from(third.address), self.old.at-60)
        self.assertEqual([r[1] for r in reopened.history(third.address, 0, self.at)], [10, 23, 29])
        rows = list(reopened.export_rows(third.address, 0, self.at))[1:]
        self.assertEqual([r[2] for r in rows], [self.old.code, self.fresh.code, third.code])
        self.assertEqual(reopened.register.undo(third.address), self.b)
        self.assertEqual(reopened.settings(self.b), self.pref)
        self.assertEqual(reopened.settings(third.address), Settings())
        self.assertEqual(reopened.register.undo(self.b), self.a)
        self.assertEqual(reopened.settings(self.a), self.pref)
        self.assertEqual(reopened.settings(self.b), Settings())
        self.assertFalse(reopened.db.execute("PRAGMA foreign_key_check").fetchall())

    def test_new_sensor_is_not_added_when_switch_fails(self):
        self.db.db.execute("""CREATE TRIGGER refused BEFORE INSERT ON replacements
                            BEGIN SELECT RAISE(ABORT, 'prova'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.replace_nearby(self.a, self.fresh, self.minute)
        self.assertNotIn(self.b, self.db.last)
        for table in ("measurements", "devices", "history_enrollment"):
            self.assertFalse(self.db.db.execute(
                f"SELECT 1 FROM {table} WHERE address=?", (self.b,)
            ).fetchone())
        self.assertEqual(self.db.settings(self.a), self.pref)
        self.assertFalse(self.db.register.retired())

    def test_invalid_boundary_does_not_link_or_register(self):
        for since in (self.old.at, self.minute+120, self.minute+1):
            with self.assertRaises(ValueError):
                self.db.replace_nearby(self.a, self.fresh, since)
            self.assertNotIn(self.b, self.db.last)
        with self.assertRaises(ValueError):
            self.db.replace_nearby(self.a, self.old, self.minute)
        self.assertEqual(self.db.settings(self.a), self.pref)

    def test_search_dialog_cancel_and_then_confirm(self):
        from termometri.replacement import ReplacementDialog
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.range.setCurrentText("24 ore")
            w.show_search()
            w.receiver.send(self.fresh)
            self.app.processEvents()
            row = w.empty.rows[self.b]
            self.assertTrue(row.replace_button.isVisible())
            QTest.mouseClick(row.replace_button, Qt.LeftButton)
            self.app.processEvents()
            dialog = w.findChild(ReplacementDialog)
            self.assertFalse(dialog.confirm.isEnabled())
            self.assertFalse(w.empty.checked())
            dialog.reject()
            self.assertFalse(self.b in self.db.last)
            job.assert_not_called()
            row.replace_button.click()
            self.app.processEvents()
            dialog = next(d for d in w.findChildren(ReplacementDialog) if d.isVisible())
            dialog.previous.setCurrentIndex(dialog.previous.findData(self.a))
            self.assertIn(self.pref.alias, dialog.previous.currentText())
            dialog.since.setDateTime(QDateTime.fromSecsSinceEpoch(self.minute))
            dialog.confirm.click()
            self.assertFalse(dialog.isVisible())
            self.assertEqual(w.preferences[self.b], self.pref)
            self.assertEqual(w.selected, self.b)
            self.assertEqual(w.range.currentText(), "24 ore")
            self.assertEqual(set(w.tiles), {self.b})
            self.assertEqual([x[1] for x in self.db.history(self.b, 0, self.at)], [10, 23])
            self.assertEqual(self.db.history_position(self.b, self.at), (None, None))
            self.assertEqual(job.call_count, 1)
            self.assertEqual(job.call_args.args[0], self.fresh)
            self.assertIsNone(job.call_args.kwargs["plan"].anchor)
            job.call_args.args[2](None, "")
            w.receiver.send(replace(self.old, at=self.at))
            self.assertNotIn(self.a, w.nearby.items)

    def test_archived_predecessor_and_undo(self):
        self.db.register.archive_sensor(self.a, True)
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.receiver.send(self.fresh)
            self.assertIn(self.a, w.replacement_candidates())
            w.replace_nearby(self.a, self.fresh, self.minute)
            self.assertEqual(w.preferences[self.b], self.pref)
            self.assertEqual(set(w.tiles), {self.b})
            self.assertNotIn(self.a, self.db.register.archived())
            job.call_args.args[2](None, "")
            with patch("termometri.window.RegisterDialog") as reg:
                reg.return_value.action = ("undo", None, None)
                w.open_register()
            self.assertIn(self.a, self.db.register.archived())
            self.assertEqual(w.selected, self.b)
            self.assertEqual(w.preferences[self.b], Settings())

    def test_changed_model_and_expiry_cannot_replace(self):
        w = self.start()
        w.receiver.send(self.fresh)
        w.receiver.send(replace(self.fresh, model="TP351S"))
        with self.assertRaises(ValueError):
            w.replace_nearby(self.a, self.fresh, self.minute)
        w.receiver.send(self.fresh)
        with patch("termometri.window.time", return_value=self.at+95):
            with self.assertRaises(ValueError):
                w.replace_nearby(self.a, self.fresh, self.minute)
        self.assertEqual(set(self.db.last), {self.a})
        self.assertFalse(self.db.register.retired())

    def test_old_transfer_cannot_revive_broken_sensor(self):
        self.db.import_snapshot(base.WindowTests.history_packet(self.old, self.old.at-60))
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.assert_called_once()
            w.receiver.send(self.fresh)
            w.replace_nearby(self.a, self.fresh, self.minute)
            job.assert_called_once()
            job.call_args.args[2](None, SensorUnavailable("offline"))
            self.app.processEvents()
            self.assertEqual(job.call_count, 2)
            self.assertNotIn(self.a, w.recovery.pending)
            self.assertEqual(job.call_args.args[0].address, self.b)

    def test_live_only_has_no_history_request(self):
        w = self.start()
        with patch("termometri.window.Download") as job:
            sensor = replace(self.fresh, model="TP349")
            w.receiver.send(sensor)
            w.replace_nearby(self.a, sensor, self.minute)
            job.assert_not_called()
            self.assertEqual(w.preferences[self.b], self.pref)
            self.assertFalse(w.recovery.pending)

    def test_room_limits_trigger_and_do_not_leak_after_undo(self):
        old = replace(self.pref, app_enabled=True, limits=(None, 21, 20, 98))
        self.db.save(self.a, old)
        new = replace(self.fresh, model="TP349")
        with patch("termometri.window.QSystemTrayIcon.showMessage") as notify:
            w = self.start()
            w.receiver.send(new)
            w.replace_nearby(self.a, new, self.minute)
            self.assertIn("Temperatura alta", w.notice.text())
            self.assertEqual(notify.call_args.args[0], old.alias)
            with patch("termometri.window.RegisterDialog") as reg:
                reg.return_value.action = ("undo", None, None)
                w.open_register()
            self.assertEqual(w.preferences[self.b], Settings())
            self.assertFalse(w.alerts.get(self.b))
            self.assertEqual(w.preferences[self.a], old)

    def test_legacy_link_preserves_prior_choices_when_opened(self):
        self.db.append(self.fresh)
        previous_choices = Settings("Sensore B", (None, 30, None, 70), sound=False)
        self.db.save(self.b, previous_choices)
        with self.db.db:
            self.db.db.execute("INSERT INTO replacements VALUES (?,?,?)",
                               (self.a, self.b, self.minute))
            self.db.db.execute("DROP TABLE room_settings_owner")
        reopened = Archive(self.db.path)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.settings(self.b), previous_choices)
        self.assertEqual(reopened.settings(self.a), self.pref)

    def test_late_confirmation_waits_for_new_signal(self):
        with patch("termometri.window.Download") as job, patch("termometri.window.time") as clock:
            clock.return_value = self.at
            w = self.start()
            w.receiver.send(self.fresh)
            clock.return_value += 32
            w.replace_nearby(self.a, self.fresh, self.minute)
            self.assertEqual(w.preferences[self.b], self.pref)
            self.assertNotIn(self.b, w.live)
            job.assert_not_called()
            w.receiver.send(replace(self.fresh, at=self.at+32))
            job.assert_called_once()

    def test_only_new_device_is_queued_when_old_has_not_started(self):
        other = replace(self.old, address="00:00:00:00:00:00", battery=2)
        for sensor in (other, self.old):
            self.db.append(sensor)
            self.db.import_snapshot(base.WindowTests.history_packet(sensor, self.old.at-120))
        with patch("termometri.window.Download") as job:
            w = self.start()
            self.assertEqual(job.call_args.args[0], other)
            w.receiver.send(self.fresh)
            w.replace_nearby(self.a, self.fresh, self.minute)
            job.call_args.args[2](None, "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 2)
            self.assertEqual(job.call_args.args[0], self.fresh)

    def test_existing_register_uses_same_alerts_and_chart_boundary(self):
        self.db.append(replace(self.fresh, at=self.minute-60, celsius=50))
        self.db.append(self.fresh)
        self.db.save(self.b, Settings("Laboratorio"))
        with patch("termometri.window.RegisterDialog") as reg:
            w = self.start()
            w.select(self.a)
            reg.return_value.action = ("replace", self.b, self.minute)
            w.open_register()
            self.assertEqual(w.preferences[self.b], self.pref)
            points = self.db.plot_rows(self.b, self.old.at-60, self.at)
            self.assertEqual([r[1] for r in points], [10, 23])
            self.assertEqual([r[1] for r in w.temperature.plot.data], [10, 23])

    def test_existing_linked_sensor_cannot_be_chosen_twice(self):
        self.db.replace_nearby(self.a, self.fresh, self.minute)
        with patch("termometri.window.Download"):
            w = self.start()
        self.assertNotIn(self.a, w.replacement_candidates())
        self.assertIn(self.b, w.replacement_candidates())
