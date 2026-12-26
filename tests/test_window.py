from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QDate, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (QApplication, QCalendarWidget, QComboBox, QDialog,
                               QFileDialog, QSystemTrayIcon)

from termometri.app import app_icon
from termometri.archive import Archive, Settings
from termometri.preferences import Preferences
from termometri.protocol import Sample
from termometri.widgets import STYLE
from termometri.window import Window, PICK_DAY
from termometri.history import Snapshot
from termometri.sync import SensorUnavailable


class FakeRadio:
    def __init__(self, send, status):
        self.send, self.status = send, status
        self.restart = Event()
        self.closed = False

    def start(self):
        self.status("In ascolto")

    def close(self):
        self.closed = True


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)
        cls.app.setWindowIcon(app_icon())

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = Archive(self.root / "test.sqlite")
        self.addCleanup(self.db.close)
        self.at = int(time())
        self.one = Sample("00:00:00:00:AB:CD", "TP351S", self.at-3, 10, 52, 0, -70)
        self.two = replace(self.one, address="00:00:00:00:00:01", celsius=23, battery=2)
        tray = patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=False)
        tray.start()
        self.addCleanup(tray.stop)

    def start(self):
        config = QSettings(str(self.root / "settings.ini"), QSettings.IniFormat)
        w = Window(self.db, config, FakeRadio)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def save_current_csv(self,dialog):
        from time import monotonic
        dialog.save.click()
        deadline=monotonic()+8
        while dialog.running and monotonic()<deadline:
            QTest.qWait(20)
        self.assertFalse(dialog.running)
        self.assertIn("salvata",dialog.info.text())
        dialog.accept()
        return dialog.result()

    def prepare_downloads(self):
        three = replace(self.one, address="00:00:00:00:EF:02", model="TP350S")
        # Un quarto sensore è passato a portata, senza importazione esplicita.
        self.db.append(replace(self.one, address="00:00:00:00:FF:FF"))
        for sample in (self.one, self.two, three):
            self.db.append(sample)
            self.db.import_snapshot(self.history_packet(sample, self.at-3600))
        return (self.two, self.one, three)

    @staticmethod
    def history_packet(sample, at):
        return Snapshot(sample.address, at, bytes.fromhex("cccc0104000000c80032ff6666"))

    def test_auto_sync_known_sensors_sequentially_once_per_launch(self):
        known = self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            self.assertEqual(job.call_count, 1)
            w.range.setCurrentText("1 ora")
            for i, sample in enumerate(known):
                launched, progress, done = job.call_args.args
                self.assertEqual(launched.address, sample.address)
                self.assertFalse(w.download.isEnabled())
                w.download_history()
                w.tick()
                w.tiles[known[1].address].click()
                self.assertEqual(job.call_count, i+1)
                progress("Ricezione")
                self.assertIn(f"{i+1}/3", w.footer.text())
                done(self.history_packet(sample, self.at-600), "")
                self.assertEqual(self.db.summary(sample.address)[0], 3)
                self.app.processEvents()
            self.assertEqual(w.selected, known[1].address)
            self.assertEqual(w.range.currentText(), "1 ora")
            self.assertTrue(w.download.isEnabled())
            self.assertTrue(w.retry.isEnabled())
            self.assertIn("3/3", w.footer.text())
            self.assertIn("Nuove misure 3", w.footer.text())
            w.hide()
            w.show()
            self.app.processEvents()
            self.assertEqual(job.call_count, 3)
            w.close()
            reopened = self.start()
            self.assertEqual(job.call_count, 4)
            self.assertEqual(reopened.range.currentText(), "1 ora")
            reopened.close()

    def test_auto_sync_continues_after_unreachable_and_wrong_response(self):
        known = self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.call_args.args[2](None, "Non raggiungibile")
            self.app.processEvents()
            with self.assertLogs(level="ERROR"):
                job.call_args.args[2](self.history_packet(known[0], self.at), "")
            self.app.processEvents()
            job.call_args.args[2](self.history_packet(known[2], self.at-600), "")
            self.assertEqual(job.call_count, 3)
            self.assertEqual([self.db.summary(s.address)[0] for s in known],[2,2,3])
            self.assertIn("1/3",w.footer.text())
            self.assertIn(known[0].code,w.footer.text())
            self.assertIn(known[1].code,w.footer.text())
            self.assertIn("Non raggiungibile",w.footer.toolTip())
            self.assertTrue(w.download.isEnabled())
            w.tiles[known[0].address].click()
            w.download.click()
            self.assertEqual(job.call_count, 4)
            job.call_args.args[2](self.history_packet(known[0], self.at-600), "")
            self.assertEqual(self.db.summary(known[0].address)[0], 3)

    def test_auto_sync_cancels_worker_and_ignores_late_completion(self):
        known = self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            done = job.call_args.args[2]
            w.close()
            job.return_value.close.assert_called_once()
            done(self.history_packet(known[0], self.at), "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 1)
            self.assertEqual(self.db.summary(known[0].address)[0], 2)

    def test_reconnect_after_success_fills_gap_on_first_unchanged_pulse(self):
        now = self.at // 60 * 60 + 15
        old = replace(self.two, at=now - 120)
        self.db.append(old)
        self.db.import_snapshot(self.history_packet(old, old.at))
        with patch("termometri.window.Download") as job, patch("termometri.window.time") as clock:
            clock.return_value = old.at
            w = self.start()
            w.receiver.send(old)
            job.call_args.args[2](None, "")
            self.app.processEvents()
            w.range.setCurrentText("1 ora")
            clock.return_value = now
            # Nessun tick intermedio, come durante la sospensione del PC.
            returned = replace(old, at=now)
            w.receiver.send(returned)
            self.assertEqual(job.call_count, 2)
            self.assertEqual(job.call_args.args[0], returned)
            self.assertEqual(job.call_args.kwargs["plan"].anchor, old.at // 60 * 60)
            w.receiver.send(returned)
            w.receiver.send(replace(returned, at=now + 1))
            middle = now // 60 * 60 - 60
            job.call_args.args[2](self.history_packet(old, middle), "")
            self.app.processEvents()
            self.assertIn((middle, 20, 50), self.db.history(old.address, 0, now))
            self.assertTrue(any(row[0] == middle for row in w.temperature.plot.data))
            self.assertEqual(w.range.currentText(), "1 ora")
            self.assertEqual(job.call_count, 2)
            self.assertFalse(w.recovery.pending)

    def test_reconnect_two_live_sensors_while_busy_and_retry(self):
        first, second, third = self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            for sensor in (first, second, third):
                job.call_args.args[2](None, "")
                self.app.processEvents()
                w.receiver.send(replace(sensor, at=self.at - 500))
            w.tick()
            self.assertIn(first.address, w.out_of_range)
            w.select(third.address)
            w.download.click()
            w.receiver.send(first)
            w.receiver.send(second)
            w.receiver.send(third)
            self.assertEqual(job.call_count, 4)
            job.call_args.args[2](None, "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 5)
            self.assertEqual(job.call_args.args[0], first)
            job.call_args.args[2](None, SensorUnavailable("Interrotto"))
            self.app.processEvents()
            self.assertEqual(job.call_args.args[0], second)
            job.call_args.args[2](None, "")
            self.app.processEvents()
            self.assertEqual(job.call_count, 6)
            self.assertEqual(w.selected, third.address)
            self.assertEqual(set(w.recovery.pending), {first.address})
            w.receiver.send(replace(first, at=self.at + 15))
            self.assertEqual(job.call_count, 7)
            job.call_args.args[2](None, "")
            self.assertFalse(w.recovery.pending)

    def test_reconnect_does_not_enrol_strangers_or_resync_on_normal_pulses(self):
        self.db.append(self.two)
        self.db.import_snapshot(self.history_packet(self.two, self.at - 600))
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.call_args.args[2](None, "")
            for s in (self.one, self.two):
                w.receiver.send(replace(s, at=self.at - 600))
            w.receiver.send(self.one)
            for delta in range(580, 0, -20):
                w.receiver.send(replace(self.two, at=self.at - delta))
            w.receiver.send(replace(self.two, at=self.at + 500, rssi="GATT"))
            self.assertEqual(job.call_count, 1)
            self.assertFalse(w.recovery.pending)

    def test_returning_signal_collects_once_and_only_for_missing_device(self):
        first, second, absent = self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            w.tiles[second.address].click()
            w.range.setCurrentText("24 ore")
            for s in (first, second):
                job.call_args.args[2](self.history_packet(s,self.at), "")
                self.app.processEvents()
            job.call_args.args[2](None, SensorUnavailable("Fuori portata"))
            self.app.processEvents()
            self.assertIn("Recupero automatico", w.footer.text())
            self.assertIn(absent.code, w.footer.text())
            w.receiver.send(first)
            w.receiver.send(replace(absent,address="11:22:33:44:EF:02"))
            w.receiver.send(replace(absent,model="TP351S"))
            self.app.processEvents()
            self.assertEqual(job.call_count,3)
            w.receiver.send(replace(absent,at=self.at))
            self.assertEqual(job.call_count,4)
            self.assertEqual(job.call_args.args[0].address,absent.address)
            for i in range(1,6):
                w.receiver.send(replace(absent,at=self.at+i))
            job.call_args.args[2](self.history_packet(absent,self.at-600),"")
            w.receiver.send(replace(absent,at=self.at+9))
            self.app.processEvents()
            self.assertEqual(job.call_count,4)
            self.assertFalse(w.recovery.pending)
            self.assertEqual(w.selected,second.address)
            self.assertEqual(w.range.currentText(),"24 ore")
            self.assertIn((self.at//60*60-600,20,50),self.db.history(absent.address,0,self.at))

    def test_simultaneous_returns_wait_until_current_transfer_finishes(self):
        first, second, third = self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            for _ in (first,second):
                job.call_args.args[2](None, SensorUnavailable("Segnale assente"))
                self.app.processEvents()
            w.receiver.send(first)
            w.receiver.send(second)
            self.assertEqual(job.call_count,3)
            job.call_args.args[2](self.history_packet(third,self.at),"")
            self.app.processEvents()
            self.assertEqual(job.call_count,4)
            for sensor in (first,second):
                self.assertEqual(job.call_args.args[0].address,sensor.address)
                job.call_args.args[2](self.history_packet(sensor,self.at),"")
                self.app.processEvents()
            self.assertEqual(job.call_count,5)
            self.assertFalse(w.recovery.pending)

    def test_retry_after_second_drop_needs_a_new_signal_and_spacing(self):
        self.db.append(self.one)
        self.db.import_snapshot(self.history_packet(self.one,self.at-3600))
        with patch("termometri.window.Download") as job, patch("termometri.sync_batch.monotonic") as clock:
            clock.return_value=100
            w = self.start()
            job.call_args.args[2](None, SensorUnavailable("Assente"))
            w.receiver.send(self.one)
            self.assertEqual(job.call_count,2)
            job.call_args.args[2](None, SensorUnavailable("Connessione interrotta"))
            clock.return_value=101
            w.receiver.send(replace(self.one,at=self.at))
            self.assertEqual(job.call_count,2)
            clock.return_value=110
            w.tick()
            self.app.processEvents()
            self.assertEqual(job.call_count,2)
            w.receiver.send(replace(self.one,at=self.at+5))
            self.assertEqual(job.call_count,3)
            job.call_args.args[2](self.history_packet(self.one,self.at),"")
            self.assertFalse(w.recovery.pending)

    def test_close_cancels_pending_recovery_and_invalid_data_does_not_retry(self):
        first,second,third=self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.call_args.args[2](None, "Frame non valido")
            self.app.processEvents()
            job.call_args.args[2](None, SensorUnavailable("Assente"))
            self.app.processEvents()
            job.call_args.args[2](self.history_packet(third,self.at),"")
            w.receiver.send(first)
            self.app.processEvents()
            self.assertEqual(job.call_count,3)
            w.close()
            w.receiver.send(second)
            self.app.processEvents()
            self.assertEqual(job.call_count,3)
            self.assertFalse(w.recovery.pending)

    def test_auto_sync_close_between_sensors_discards_next_start(self):
        self.prepare_downloads()
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.call_args.args[2](None, "Errore")
            w.close()
            self.app.processEvents()
            self.assertEqual(job.call_count, 1)

    def test_newly_seen_device_requires_first_manual_download(self):
        self.db.append(self.one)
        with patch("termometri.window.Download") as job:
            w = self.start()
            job.assert_not_called()
            w.receiver.send(self.two)
            job.assert_not_called()
            w.download.click()
            job.assert_called_once()

    def test_periodic_check_after_startup_only_when_live_and_due(self):
        from termometri import cadence
        from test_cadence import series
        self.db.append(self.one)
        self.db.import_snapshot(self.history_packet(self.one,self.at-3600))
        with patch("termometri.window.Download") as job:
            w=self.start()
            self.assertTrue(hasattr(w,"check_due"))
            w.check_due()
            self.assertEqual(job.call_count,1)
            job.call_args.args[2](self.history_packet(self.one,self.at-600),"")
            w.check_due()
            self.assertEqual(job.call_count,1)
            w.receiver.send(replace(self.one,at=self.at))
            w.range.setCurrentText("24 ore")
            w.check_due()
            self.assertTrue(job.call_args.kwargs["check"])
            w.check_due()
            w.download.click()
            self.assertEqual(job.call_count,2)
            from termometri.sync import Measurement
            before,samples,after=series(15)
            check=cadence.analyze(before,samples,after)
            job.call_args.args[2](Measurement(after,check),"")
            self.assertEqual(self.db.checks.recent(self.one.address),[check])
            self.assertEqual(w.range.currentText(),"24 ore")
            self.assertTrue(w.download.isEnabled())
            self.assertIn("15",w.footer.text())
            w.check_due()
            self.assertEqual(job.call_count,2)

    def test_check_does_not_run_on_new_or_unreachable_devices(self):
        with patch("termometri.window.Download") as job:
            w=self.start()
            w.receiver.send(self.one)
            w.check_due()
            job.assert_not_called()
            self.db.import_snapshot(self.history_packet(self.one,self.at-3600))
            w.check_due()
            self.assertEqual(job.call_count,1)
            job.call_args.args[2](None,SensorUnavailable("Assente"))
            self.assertTrue(w.download.isEnabled())
            self.assertIsNone(w.worker)
            self.assertFalse(w.recovery.pending)
            w.check_due()
            self.assertEqual(job.call_count,1)

    def test_timing_dialog_distinguishes_direct_and_estimated(self):
        from termometri import cadence
        from test_cadence import series
        from termometri.register_dialog import TimingDialog
        w=self.start()
        w.receiver.send(self.one)
        self.db.checks.record(cadence.analyze(*series(12)))
        dialog=TimingDialog(w,self.db,w.selected)
        self.assertTrue(hasattr(dialog,"direct"))
        self.assertIn("12",dialog.direct.text())
        self.assertIn("4",dialog.direct.toolTip())
        from PySide6.QtWidgets import QTableWidget
        table=dialog.findChild(QTableWidget)
        self.assertIsNotNone(table)
        self.assertEqual(table.item(0,3).text(),"12 s")
        self.assertEqual(table.item(0,4).text(),"Verificato")
        self.assertEqual(table.item(0,2).text(),"In corso")

    def test_select_switch_units_range_and_export(self):
        w = self.start()
        self.assertTrue(w.empty.isVisible())
        for s in (self.one, self.one, self.two):
            w.receiver.send(s)
        self.assertFalse(w.empty.isVisible())
        self.assertEqual(len(w.tiles), 2)
        self.assertEqual(w.count.text(), "Sensori attivi   2 / 2")
        QTest.mouseClick(w.tiles[self.two.address], Qt.LeftButton)
        self.assertEqual(w.selected, self.two.address)
        self.assertEqual(w.temperature.current.text(), "23,0 °C")
        w.range.setCurrentText("7 giorni")
        QTest.mouseClick(w.unit, Qt.LeftButton)
        self.assertEqual(w.temperature.current.text(), "73,4 °F")
        self.assertEqual(w.humidity.current.text(), "52 %")
        target = self.root / "export.csv"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
            with patch.object(QDialog, "exec",lambda dialog:self.save_current_csv(dialog)):
                w.export.click()
        self.assertIn("0001;23,0;52", target.read_text(encoding="utf-8-sig"))
        self.assertFalse(w.grab().isNull())
        w.retry.click()
        self.assertTrue(w.receiver.restart.is_set())
        w.close()
        self.assertTrue(w.receiver.closed)
        second = self.start()
        self.assertEqual(second.range.currentText(), "7 giorni")
        self.assertEqual(second.selected, self.two.address)
        self.assertTrue(second.unit.isChecked())
        self.assertEqual(second.count.text(), "Sensori attivi   0 / 2")
        self.assertTrue(second.notice.isVisible())

    def test_settings_notification_and_signal_loss(self):
        w = self.start()
        w.receiver.send(self.one)

        # Esercita il salvataggio senza dipendere da una finestra in primo piano.
        def configure(dialog):
            dialog.alias.setText("Camera")
            dialog.fields[1].setText("11,5")
            dialog.accept()
            return dialog.result()

        with patch.object(Preferences, "exec", configure):
            w.edit.click()
        self.assertEqual(self.db.settings(self.one.address).alias, "Camera")
        with patch.object(QSystemTrayIcon, "showMessage") as notify, patch.object(QApplication, "beep"):
            for i, t in enumerate([12, 12, 10, 12], start=1):
                w.receiver.send(replace(self.one, at=self.at-3+i, celsius=t))
            self.assertEqual(notify.call_count, 2)
        with patch("termometri.window.time", return_value=self.at+200):
            w.tick()
            self.assertIn("Nessun segnale", w.notice.text())
            self.assertIn("0 / 1", w.count.text())

    def test_settings_reject_invalid_then_cancel(self):
        w = self.start()
        w.receiver.send(self.one)
        dlg = Preferences(w, self.one, self.db.settings(self.one.address))
        dlg.fields[2].setText("120")
        dlg.accept()
        self.assertFalse(dlg.error.isHidden())
        dlg.reject()
        self.assertEqual(self.db.settings(self.one.address).limits, (None,)*4)

    def test_import_day_and_export_use_the_same_register(self):
        w = self.start()
        w.receiver.send(self.one)
        self.assertEqual(w.findChildren(QComboBox), [w.range])
        with patch("termometri.window.Download") as job:
            w.download.click()
            w.download.click()
            job.return_value.start.assert_called_once()
            self.assertFalse(w.download.isEnabled())
            self.assertFalse(w.retry.isEnabled())
            w.downloaded.emit(None, "Errore simulato")
            self.assertIn("Errore simulato",w.footer.text())
            self.assertTrue(w.download.isEnabled())
            w.download.click()
            snapshot = Snapshot(self.one.address, self.at-3*86400,
                                bytes.fromhex("cccc0104000000c80032ff6666"))
            w.downloaded.emit(snapshot, "")
        self.assertIn("Nuove misure 1",w.footer.text())
        self.assertEqual(w.range.currentText(),"Tutto")
        self.assertEqual(len(w.temperature.plot.data),2)
        self.assertEqual(w.temperature.plot.data[0][1],20.0)
        self.assertEqual(w.temperature.current.text(),"10,0 °C")
        target = self.root / "both.csv"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(target), "")):
            with patch.object(QDialog, "exec",lambda dialog:self.save_current_csv(dialog)):
                w.export.click()
        csv = target.read_text(encoding="utf-8-sig")
        self.assertNotIn("Origine",csv)
        self.assertEqual(len(csv.splitlines()),3)
        self.assertIn(";20,0;50;",csv)
        self.assertIn(";10,0;52;",csv)

        def pick(dialog):
            dialog.findChild(QCalendarWidget).setSelectedDate(QDate.currentDate().addDays(-3))
            return 1

        with patch.object(QDialog, "exec", pick):
            w.range.setCurrentText(PICK_DAY)
        self.assertEqual(len(w.temperature.plot.data),1)
        self.assertEqual(w.period,QDate.currentDate().addDays(-3).toString("dd/MM/yyyy"))
        with patch.object(QDialog, "exec", return_value=0):
            w.range.setCurrentText(PICK_DAY)
        self.assertEqual(w.period,w.range.currentText())
        w.range.setCurrentText("Tutto")
        self.assertEqual(len(w.temperature.plot.data),2)
        self.assertTrue(w.retry.isEnabled())

    def test_rename_from_heading_and_tile_preserves_limits_and_other_sensors(self):
        settings = Settings("Casa", (0, 35, None, 80))
        self.db.save(self.one.address, settings)
        w = self.start()
        w.receiver.send(self.one)
        w.receiver.send(self.two)
        QTest.mouseClick(w.name.button, Qt.LeftButton)
        self.assertTrue(w.name.field.isVisible())
        self.assertEqual(w.name.field.selectedText(), "Casa")
        QTest.keyClicks(w.name.field, "Soggiorno")
        w.receiver.send(replace(self.one, at=self.at, celsius=11))
        self.assertEqual(w.name.field.text(), "Soggiorno")
        QTest.keyClick(w.name.field, Qt.Key_Return)
        self.assertEqual(self.db.settings(self.one.address), replace(settings,alias="Soggiorno"))
        self.assertIn("Soggiorno", w.name.button.text())
        self.assertIn("Soggiorno", w.tiles[self.one.address].name.text())
        tile = w.tiles[self.two.address]
        QTest.mouseClick(tile, Qt.LeftButton)
        self.app.processEvents()
        self.assertEqual(w.selected, self.two.address)
        self.assertFalse(w.name.field.isVisible())
        QTest.mouseClick(tile, Qt.LeftButton, pos=tile.name.geometry().center())
        self.assertTrue(w.name.field.isVisible())
        QTest.keyClicks(w.name.field, "Sala")
        QTest.keyClick(w.name.field, Qt.Key_Escape)
        self.assertEqual(self.db.settings(self.two.address).alias, "")
        QTest.mouseClick(w.name.button, Qt.LeftButton)
        w.name.field.setText("  Caffè & tè  ")
        QTest.keyClick(w.name.field, Qt.Key_Return)
        w.close()
        reopened = self.start()
        self.assertEqual(reopened.preferences[self.one.address].alias, "Soggiorno")
        self.assertEqual(reopened.preferences[self.two.address].alias, "Caffè & tè")
        QTest.mouseClick(reopened.name.button, Qt.LeftButton)
        reopened.name.field.clear()
        QTest.keyClick(reopened.name.field, Qt.Key_Return)
        self.assertEqual(self.db.settings(self.two.address).alias, "")
        self.assertIn("TP351S",reopened.name.button.text())

    def test_replacement_switches_view_and_undo_restores_both_tiles(self):
        w = self.start()
        w.receiver.send(replace(self.one,at=self.at-86400))
        w.receiver.send(self.two)
        self.assertTrue(hasattr(w, "register_button"))
        with patch("termometri.window.RegisterDialog") as dialog, patch("termometri.window.Download") as job:
            dialog.return_value.exec.return_value = True
            dialog.return_value.action = ("replace",self.two.address,self.at//60*60-60)
            w.register_button.click()
            self.assertEqual(w.selected,self.two.address)
            job.assert_called_once()
            job.call_args.args[2](self.history_packet(self.two,self.two.at),"")
            self.assertEqual(set(w.tiles), {self.two.address})
            self.assertEqual(len(w.temperature.plot.data),3)
            self.assertEqual(self.db.summary(self.two.address)[0],2)
            w.receiver.send(replace(self.one,at=self.at))
            self.assertNotIn(self.one.address,w.tiles)
            dialog.return_value.action = ("undo",None,None)
            w.register_button.click()
            self.assertEqual(set(w.tiles), {self.one.address,self.two.address})
            self.assertEqual(w.selected,self.one.address)

    def test_register_exposes_interval_diagnostics_without_editing(self):
        from termometri.register_dialog import RegisterDialog
        w=self.start()
        w.receiver.send(self.one)
        dialog=RegisterDialog(w,self.db,w.selected,True)
        self.assertTrue(hasattr(dialog,"timing_button"))
        with patch("termometri.register_dialog.TimingDialog") as view:
            dialog.timing_button.click()
            view.assert_called_once_with(dialog,self.db,w.selected)
            view.return_value.exec.assert_called_once()
        self.assertIsNone(dialog.action)

    def test_long_view_shows_real_daily_ranges(self):
        w=self.start()
        w.receiver.send(replace(self.one,at=self.at-86400*850))
        w.receiver.send(replace(self.one,celsius=25))
        w.range.setCurrentText("Tutto")
        self.assertTrue(w.temperature.plot.daily)
        self.assertEqual(len(w.temperature.plot.bands),2)
        self.assertIn("25,0",w.temperature.stats.text())
        self.assertFalse(w.grab().isNull())

    def test_rename_stays_with_original_sensor_on_switch(self):
        w = self.start()
        w.receiver.send(self.one)
        w.receiver.send(self.two)
        w.name.button.click()
        QTest.keyClicks(w.name.field, "Cucina")
        w.tiles[self.two.address].click()
        self.assertEqual(self.db.settings(self.one.address).alias, "Cucina")
        self.assertEqual(self.db.settings(self.two.address).alias, "")
        self.assertFalse(w.name.field.isVisible())
        self.assertIn(self.two.code,w.name.button.text())

    def test_period_popup_contrast_with_dark_system_palette(self):
        w = self.start()
        w.receiver.send(self.one)
        combo = w.range
        palette = combo.palette()
        palette.setColor(QPalette.Base, Qt.black)
        palette.setColor(QPalette.Text, Qt.white)
        combo.setPalette(palette)
        view = combo.view()
        view.window().setAttribute(Qt.WA_DontShowOnScreen, True)
        combo.showPopup()
        self.addCleanup(combo.hidePopup)
        self.app.processEvents()
        img = view.viewport().grab().toImage()
        ratio = img.devicePixelRatio()
        for i in range(combo.count()):
            rect = view.visualRect(combo.model().index(i, 0))
            self.assertTrue(view.viewport().rect().contains(rect))
            colors = [img.pixelColor(x,y).lightness() for x in
                      range(int((rect.left()+4)*ratio),int((rect.right()-4)*ratio))
                      for y in range(int((rect.top()+2)*ratio),int((rect.bottom()-2)*ratio))]
            with self.subTest(option=combo.itemText(i)):
                self.assertGreater(max(colors)-min(colors), 150)
