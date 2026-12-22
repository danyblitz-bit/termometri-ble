from dataclasses import replace
from unittest.mock import patch, AsyncMock
from unittest import IsolatedAsyncioTestCase, TestCase
import asyncio
import test_window as base
from PySide6.QtWidgets import QApplication
from termometri import clock_sync
from termometri.wireless import Source


class Controls(TestCase):
    def test_windows_to_three_device_queue_including_restart(self):
        from contextlib import asynccontextmanager
        from time import time, monotonic, sleep
        from termometri import alarms

        w = self.start()
        samples = [
            self.one,
            self.two,
            replace(self.one, address="00:00:00:00:24:34", model="TP350S"),
        ]
        for sample in samples:
            w.observe(sample)
            w.clocks.request(sample)
        w.close()
        w = self.start()
        sent = []

        @asynccontextmanager
        async def connection(sample, progress, on_live):
            queue = asyncio.Queue()

            async def send(cmd):
                sent.append((sample.address, cmd))
                if cmd.startswith(b"\xa5"):
                    msg = bytes.fromhex("a501135a")
                elif cmd == alarms.READ:
                    msg = bytes.fromhex("cccc04080000f401480d00145a00c46666")
                else:
                    raise ValueError("unexpected command")
                queue.put_nowait((time(), msg))

            yield send, queue

        with (
            patch.object(clock_sync, "require_accurate", return_value=0.005),
            patch("termometri.sync.connection", connection),
        ):
            for sample in samples:
                w.observe(sample)
            deadline = monotonic() + 13
            while monotonic() < deadline and (
                w.device_busy or any(w.clocks.pending(s) for s in samples)
            ):
                w.clocks.tick()
                self.app.processEvents()
                sleep(0.01)
            self.assertFalse(w.device_busy)
        self.assertEqual(len(sent), 3)
        for sample in samples:
            commands = [cmd for key, cmd in sent if key == sample.address]
            self.assertEqual(commands[0][0], 165)
            self.assertNotIn(alarms.READ, commands)
            self.assertIn("risposta ricevuta", w.clocks.status(sample))
        w.close()
        w = self.start()
        for sample in samples:
            self.assertFalse(w.clocks.pending(sample))

    def test_once_per_approved_device_even_after_reopen(self):
        from termometri import clock_queue as clocks
        from datetime import datetime

        w = self.start()
        w.observe(self.one)
        w.observe(self.two)
        w.clocks.request(self.one)
        w.close()
        w = self.start()
        with patch.object(clocks, "Download") as job:
            w.observe(self.two)
            w.clocks.tick()
            job.assert_not_called()
            w.observe(self.one)
            w.clocks.tick()
            self.assertEqual(job.call_args.args[0], self.one)
            self.assertTrue(w.device_busy)
            job.call_args.args[2](None, clocks.WaitForWindows("in correzione"))
            self.assertTrue(w.clocks.pending(self.one))
            self.assertFalse(w.device_busy)
            w.clocks.tick()
            self.assertEqual(job.call_count, 1)
            w.clocks.retry_at = 0
            w.clocks.tick()
            self.assertEqual(job.call_count, 2)
            job.call_args.args[2](clocks.Outcome(datetime.now(), True, "soglie lette"), "")
            self.assertFalse(w.clocks.pending(self.one))
            w.clocks.tick()
            self.assertEqual(job.call_count, 2)
        w.close()
        w = self.start()
        self.assertFalse(w.clocks.pending(self.one))
        self.assertIn("risposta", w.clocks.status(self.one).lower())

    def test_no_retry_after_ambiguous_clock_result(self):
        from termometri import clock_queue as clocks
        from datetime import datetime

        w = self.start()
        w.observe(self.one)
        w.clocks.request(self.one)
        with patch.object(clocks, "Download") as job:
            w.clocks.tick()
            job.call_args.args[2](clocks.Outcome(datetime.now(), False, ""), "")
            self.assertIn("senza conferma", w.clocks.status(self.one))
            w.clocks.tick()
            job.assert_called_once()

    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    setUp = base.WindowTests.setUp
    start = base.WindowTests.start

    def test_selected_model_theme_and_chart(self):
        w = self.start()
        w.observe(self.one)
        self.assertIn("Comfort", w.climate.text())
        self.assertIn("Indice di calore", w.climate.text())
        self.assertTrue(w.edit.isEnabled())
        self.assertFalse(w.humidity.plot.interpolate_gaps)
        w.gaps.trigger()
        self.assertTrue(w.temperature.plot.interpolate_gaps)
        w.themes["Scuro"].trigger()
        self.assertTrue(QApplication.instance().property("themeDark"))
        w.themes["Chiaro"].trigger()
        self.assertFalse(QApplication.instance().property("themeDark"))
        wifi = Source("Test", "Shelly RPC", "127.0.0.1")
        w.observe(replace(self.one, address=wifi.address, model=wifi.kind, rssi="Wi-Fi"))
        w.select(wifi.address)
        self.assertFalse(hasattr(w, "device_action"))
        self.assertFalse(w.download.isEnabled())
        self.assertNotIn("dBm", w.last.text())
        w.close()
        reopened = self.start()
        self.assertTrue(reopened.gaps.isChecked())
        self.assertTrue(reopened.themes["Chiaro"].isChecked())

    def test_incremental_after_reopen_live_and_no_new_minute(self):
        self.db.append(self.one)
        self.db.import_snapshot(base.WindowTests.history_packet(self.one, self.at - 180))
        with patch("termometri.window.Download") as job:
            w = self.start()
            plan = job.call_args.kwargs["plan"]
            self.assertEqual(plan.anchor, (self.at - 180) // 60 * 60)
            job.call_args.kwargs["on_live"](replace(self.one, rssi="GATT", at=self.at))
            self.assertIn("GATT", w.last.text())
            job.call_args.args[2](None, "")
            self.assertIsNone(w.batch)
            self.assertIn("1/1", w.footer.text())

    def test_qr_wait_for_matching_live_device(self):
        w = self.start()
        with patch("termometri.window.Download") as work:
            w.add_qr(self.two.address)
            w.observe(self.one)
            work.assert_not_called()
            w.observe(self.two)
            self.assertEqual(w.selected, self.two.address)
            work.assert_called_once()

    def test_dialog_forms_no_writes_without_reading(self):
        from termometri.preferences import Preferences
        from termometri.export_dialog import ExportDialog
        from termometri.alarms import Limits

        w = self.start()
        w.observe(self.one)
        w.observe(self.two)
        d = Preferences(w, replace(self.one, model="TP359S"), self.db.settings(self.one.address))
        self.assertFalse(d.apply.isEnabled())
        d.completed(Limits(5, 34, 20, 90, True, True), "")
        self.assertTrue(d.apply.isEnabled())
        self.assertTrue(d.device_enabled.isChecked())
        self.assertEqual(d.limits(), (5, 34, 20, 90))
        d.reject()
        e = ExportDialog(w)
        e.all_sensors.click()
        self.assertCountEqual(e.options().keys, (self.one.address, self.two.address))
        e.reject()

    def test_persistent_wifi_and_qr_wait(self):
        from termometri.source_dialogs import save_sources

        w = self.start()
        wifi = Source("Veranda", "HTTP JSON", "127.0.0.1", "/status")
        save_sources(w.config, {wifi.address: wifi})
        w.add_qr(self.one.address)
        w.close()
        with patch("termometri.tools_menu.Listener") as listener:
            w = self.start()
            listener.return_value.start.assert_called_once()
            self.assertIn(self.one.address, w.qr_pending)
            msg = wifi.sample({"temperature": 19.2, "humidity": 54}, self.at)
            listener.call_args.args[1](msg)
            self.assertEqual(self.db.settings(wifi.address).alias, "Veranda")
            w.set_sources({})
            listener.return_value.stop.set.assert_called_once()
            self.assertEqual(self.db.summary(wifi.address)[0], 1)

    def test_both_menu_themes_show_every_option(self):
        w = self.start()
        w.observe(self.one)
        view = w.range.view()
        view.window().setAttribute(base.Qt.WA_DontShowOnScreen, True)
        for mode in ("Chiaro", "Scuro"):
            w.themes[mode].trigger()
            w.range.showPopup()
            self.app.processEvents()
            img = view.viewport().grab().toImage()
            ratio = img.devicePixelRatio()
            for i in range(w.range.count()):
                rect = view.visualRect(w.range.model().index(i, 0))
                colors = [
                    img.pixelColor(x, y).lightness()
                    for x in range(int((rect.left() + 4) * ratio), int((rect.right() - 4) * ratio))
                    for y in range(int((rect.top() + 2) * ratio), int((rect.bottom() - 2) * ratio))
                ]
                self.assertGreater(max(colors) - min(colors), 150, (mode, w.range.itemText(i)))
            w.range.hidePopup()
        w.themes["Automatico"].trigger()


class ClockTransfer(IsolatedAsyncioTestCase):
    async def test_queue_no_connection_when_time_not_ready(self):
        from termometri.sync import set_clock
        from test_extensions import S

        with (
            patch.object(clock_sync, "require_accurate", side_effect=ValueError("clock")),
            patch("termometri.sync.connection") as conn,
        ):
            with self.assertRaises(clock_sync.WaitForWindows):
                await set_clock(S, lambda msg: None)
            conn.assert_not_called()

    async def test_clock_sends_windows_wall_time_only_once(self):
        send = AsyncMock()
        q = asyncio.Queue()
        q.put_nowait((1, b"unrelated"))
        q.put_nowait((2, bytes.fromhex("a501135a")))
        q.put_nowait((float("inf"), bytes.fromhex("a501135a")))
        with patch.object(clock_sync, "require_accurate", return_value=0.004) as check:
            result = await clock_sync.transmit(send, q)
            self.assertTrue(result.reply)
        check.assert_called_once_with()
        send.assert_awaited_once_with(clock_sync.command(result.wall))

    async def test_no_write_when_windows_reports_error(self):
        with patch.object(clock_sync, "require_accurate", side_effect=ValueError("clock")):
            send = AsyncMock()
            with self.assertRaises(ValueError):
                await clock_sync.transmit(send, asyncio.Queue())
            send.assert_not_awaited()
