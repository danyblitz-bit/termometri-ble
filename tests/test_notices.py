from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import test_window as base
from PySide6.QtWidgets import QSystemTrayIcon, QPushButton, QApplication
from termometri.archive import Settings
from termometri.preferences import Preferences
from termometri.protocol import decode


class NoticeTest(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    start = base.WindowTests.start

    def setUp(self):
        base.WindowTests.setUp(self)
        self.notify = self.enterContext(patch.object(QSystemTrayIcon, "showMessage"))
        self.enterContext(patch.object(QApplication, "beep"))

    def test_battery_real_packet_layout_single_low_unknown_recovery_restart(self):
        key = self.one.address
        self.db.save(key, Settings("Ingresso"))
        w = self.start()

        def send(flags, second):
            s = decode(
                "TP351S", key, {0xB6C2: bytes([0, 68, flags, 0x33, 1])}, -61, self.at - 30 + second
            )
            w.observe(s)

        send(0x22, 1)
        send(0x21, 2)
        self.notify.assert_not_called()
        send(0x20, 3)
        send(0x20, 4)
        self.notify.assert_called_once()
        self.assertIn("Ingresso", self.notify.call_args.args[0])
        self.assertIn("Batteria scarica", w.notice.text())
        self.assertIn("Batteria scarica", w.tiles[key].details.text())
        send(0x24, 5)
        send(0x20, 6)
        self.notify.assert_called_once()
        w.close()
        w = self.start()
        send(0x20, 7)
        self.notify.assert_called_once()
        send(0x22, 8)
        self.assertNotIn("scarica", w.notice.text())
        send(0x20, 9)
        self.assertEqual(self.notify.call_count, 2)
        self.assertEqual(len(self.db.notices.recent(key)), 2)
        self.assertEqual(self.db.notices.unread(), 2)
        self.db.notices.mark_read()
        self.assertEqual(self.db.notices.unread(), 0)

    def test_separate_rearm_and_battery_independent(self):
        key = self.one.address
        self.db.save(key, Settings("Sala", (10, 20, 30, 60)))
        w = self.start()
        for i, (t, h, b) in enumerate(
            [
                (10, 60, 2),
                (21, 60, 2),
                (22, 61, 2),
                (23, 60, 2),
                (21, 60, 0),
                (20, 59, 0),
                (21, 59, 0),
            ]
        ):
            w.observe(replace(self.one, at=self.at - 20 + i, celsius=t, humidity=h, battery=b))
        self.assertEqual(self.notify.call_count, 4)
        messages = [c.args[1] for c in self.notify.call_args_list]
        self.assertIn("21,0", messages[0])
        self.assertIn("20,0", messages[0])
        self.assertNotIn("Temperatura", messages[1])
        self.assertIn("Batteria", messages[2])
        self.assertNotIn("Batteria", messages[3])
        self.assertEqual(self.db.notices.unread(), 4)

    def test_single_dialog_saves_switches_without_ble(self):
        w = self.start()
        w.observe(replace(self.one, battery=2))
        key = self.one.address
        for model in ["TP350S", "TP351S"]:
            d = Preferences(w, replace(self.one, model=model), self.db.settings(key))
            self.assertTrue(d.app_enabled.isEnabled())
            self.assertTrue(d.low_battery.isChecked())
            self.assertFalse(d.device_enabled.isEnabled())
            self.assertFalse(
                any("Leggi le soglie" in b.text() for b in d.findChildren(QPushButton))
            )
            d.reject()
        self.assertFalse(any("allarmi" in a.text().lower() for a in w.tools.menu().actions()))

        def configure(d):
            d.fields[1].setText("11")
            d.app_enabled.setChecked(False)
            d.low_battery.setChecked(True)
            d.accept()
            return d.result()

        with (
            patch.object(Preferences, "exec", configure),
            patch("termometri.window.Download") as ble,
        ):
            w.edit.click()
            ble.assert_not_called()
        self.assertEqual(self.db.settings(key).limits[1], 11)
        self.assertFalse(self.db.settings(key).app_enabled)
        w.observe(replace(self.one, celsius=15, at=self.at))
        self.notify.assert_called_once()
        self.assertIn("Batteria", self.notify.call_args.args[1])
        self.assertNotIn("Temperatura", self.notify.call_args.args[1])

    def test_remove_restore_sensor_without_losing_record_or_alerting(self):
        w = self.start()
        w.observe(self.one)
        w.observe(self.two)
        w.set_archived(self.one.address, True)
        self.assertNotIn(self.one.address, w.tiles)
        self.assertEqual(w.selected, self.two.address)
        w.observe(replace(self.one, at=self.at, celsius=15))
        self.assertEqual(self.db.last[self.one.address].celsius, self.one.celsius)
        w.close()
        w = self.start()
        self.assertNotIn(self.one.address, w.tiles)
        self.assertNotIn(self.one.address, self.db.register.candidates(self.two.address))
        w.set_archived(self.two.address, True)
        self.assertIsNone(w.selected)
        self.assertTrue(w.empty.isVisible())
        w.set_archived(self.one.address, False)
        self.assertEqual(w.selected, self.one.address)
        self.assertTrue(self.db.summary(self.one.address)[0])
        self.assertEqual(self.notify.call_count, 1)

    def test_languages_keep_sensor_names_and_selected_range(self):
        w = self.start()
        self.addCleanup(lambda: w.set_language("it"))
        w.observe(self.one)
        w.rename_sensor(self.one.address, "Umidità")
        w.range.setCurrentText("1 ora")
        for code, caption in (
            ("en", "History"),
            ("de", "Verlauf"),
            ("fr", "Historique"),
            ("es", "Historial"),
            ("it", "Storico"),
        ):
            w.set_language(code)
            self.assertEqual(w.period, "1 ora")
            self.assertEqual(w.history_label.text(), caption)
            self.assertIn("Umidità", w.name.button.text())
            w.range.setCurrentIndex(1)
            self.assertEqual(w.period, "15 minuti")
            w.range.setCurrentIndex(2)
        w.set_language("en")
        w.close()
        w = self.start()
        self.assertEqual(w.range.currentText(), "1 hour")
        self.assertEqual(w.period, "1 ora")
        self.assertTrue(w.inbox.text().startswith("Messages"))
        w.set_language("it")

    def test_reversible_reset_preserves_all_received_values(self):
        s = replace(self.two, at=self.at // 60 * 60)
        key = s.address
        first = replace(s, at=s.at - 60)
        self.db.append(first)
        self.db.append(s)
        self.db.set_visible_from(key, s.at)
        self.assertEqual(self.db.summary(key)[0], 1)
        self.assertEqual(self.db.first(key), s.at)
        self.assertEqual(len(self.db.plot_rows(key, first.at, s.at)), 1)
        self.assertEqual(len(list(self.db.export_rows(key, first.at, s.at))), 2)
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM measurements").fetchone()[0], 2)
        self.db.set_visible_from(key, 0)
        self.assertEqual(self.db.summary(key)[0], 2)
        self.assertEqual(self.db.first(key), first.at)

    def test_support_no_external_action_on_open(self):
        from termometri.support import HelpDialog
        from PySide6.QtGui import QDesktopServices

        w = self.start()
        with patch.object(QDesktopServices, "openUrl", return_value=True) as open_url:
            d = HelpDialog(w)
            open_url.assert_not_called()
            self.assertIn("TP371", d.wifi.text())
            d.register.click()
            self.assertEqual(
                open_url.call_args.args[0].toString(),
                "https://temppro.com/pages/product-registration",
            )
            d.reject()
        self.assertNotIn("Orologio e allarmi", str([a.text() for a in w.tools.menu().actions()]))

    def test_visible_battery_on_each_device_and_unknown(self):
        w=self.start()
        w.observe(self.one)
        w.observe(self.two)
        self.assertIn("Batteria bassa", w.tiles[self.one.address].accessibleName())
        self.assertIn("Batteria alta", w.tiles[self.two.address].accessibleName())
        w.observe(replace(self.two,at=self.at,battery=None))
        self.assertIn("n.d.", w.tiles[self.two.address].accessibleName())

    def test_preview_explicit_tray_but_no_false_history(self):
        w = self.start()
        w.observe(self.two)
        d = Preferences(w, self.two, self.db.settings(self.two.address))
        d.preview.click()
        self.assertIn("Prova", self.notify.call_args.args[1])
        self.assertEqual(self.db.notices.unread(), 0)
        d.reject()

    def test_signal_absence_once_and_rearm_without_duplicate_battery(self):
        w = self.start()
        s = replace(self.two, at=self.at - 181)
        w.observe(s)
        w.save_settings(s.address, Settings("Prova", disconnected=True))
        with patch("termometri.window.time", return_value=self.at + 5):
            w.tick()
            w.tick()
        self.notify.assert_called_once()
        self.assertIn("Segnale assente", self.notify.call_args.args[1])
        w.observe(replace(s, at=self.at))
        with patch("termometri.window.time", return_value=self.at + 181):
            w.tick()
        self.assertEqual(self.notify.call_count, 2)

    def test_ui_import_does_not_fire_real_time_alerts(self):
        from termometri.import_dialog import ImportDialog
        from PySide6.QtWidgets import QMessageBox
        from time import monotonic, sleep

        w = self.start()
        d = ImportDialog(w)
        d.mac.setText(self.two.address)
        d.model.setCurrentText("TP371S")
        d.name.setText("TempPro")
        d.path = self.root / "sensor.csv"
        d.path.write_text(
            "Every minute\\nDate,Time,Temperature_Celsius,Relative_Humidity(%)\\n01-12-2026,16:30,20.0,45\\n".replace(
                "\\n", "\n"
            ),
            encoding="utf-8-sig",
        )
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            d.load()
            deadline = monotonic() + 7
            while d.busy and monotonic() < deadline:
                self.app.processEvents()
                sleep(0.01)
        self.assertEqual(w.selected, self.two.address, d.info.text())
        self.assertEqual(w.preferences[self.two.address].alias, "TempPro")
        self.assertFalse(w.download.isEnabled())
        self.assertFalse(w.live)
        self.notify.assert_not_called()

    def test_no_battery_alert_from_gatt_history_unknown_or_disabled(self):
        key = self.one.address
        self.db.save(key, Settings("Prova", low_battery=False))
        w = self.start()
        w.observe(self.one)
        self.notify.assert_not_called()
        w.save_settings(key, Settings("Prova"))
        w.observe(replace(self.one, at=self.at - 2, battery=None))
        w.observe(replace(self.one, at=self.at - 1, rssi="GATT"))
        self.notify.assert_not_called()
        w.observe(replace(self.one, at=self.at))
        self.notify.assert_called_once()
