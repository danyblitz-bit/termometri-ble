from unittest import TestCase
from unittest.mock import patch, Mock
from threading import Event
from time import monotonic
from PySide6.QtTest import QTest
import test_window as base
from termometri import update_ui
from termometri.updates import Release


class UpdateUI(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    setUp = base.WindowTests.setUp
    start = base.WindowTests.start

    def wait(self, condition):
        end = monotonic() + 5
        while not condition() and monotonic() < end:
            QTest.qWait(20)
        self.assertTrue(condition())

    def setup_controller(self):
        w = self.start()
        controller = update_ui.UpdateController(w, automatic=False)
        self.addCleanup(controller.stop)
        release = Release("3.0.0", "test.exe", 12345678, "0" * 64, "test")
        return w, controller, release

    def test_restart_cleanup_runs_after_the_initial_callback_returns(self):
        import sys
        from PySide6.QtCore import QTimer
        from termometri.update_install import Task

        w = self.start()
        folder = self.root / (".termometri-update-" + "a" * 32)
        folder.mkdir()
        (folder / "applica.exe").touch()
        schedule = QTimer.singleShot
        with (
            patch.object(sys, "argv", ["test.exe", "--updated", folder.name]),
            patch.object(sys, "frozen", True, create=True),
            patch.object(update_ui.install, "acknowledge", side_effect=lambda *args: Task(folder)),
            patch.object(QTimer, "singleShot", new=lambda ms, fn: schedule(30, fn)),
        ):
            update_ui.attach(w)
            QTest.qWait(250)
            self.assertFalse(folder.exists())

    def test_single_background_check_does_not_block_or_autoinstall(self):
        w, c, item = self.setup_controller()
        done = Event()

        def paused():
            done.wait(3)
            return item

        with (
            patch.object(update_ui.updates, "latest", side_effect=paused) as fetch,
            patch.object(c, "ask", return_value=False) as prompt,
            patch.object(update_ui.install, "prepare") as prep,
        ):
            c.check()
            c.check()
            w.observe(self.two)
            self.assertEqual(w.selected, self.two.address)
            self.assertFalse(done.is_set())
            done.set()
            self.wait(lambda: prompt.called)
            fetch.assert_called_once()
            prep.assert_not_called()
            self.assertTrue(w.isVisible())

    def test_no_prompt_if_no_network_or_current(self):
        w, c, _ = self.setup_controller()
        with (
            patch.object(update_ui.updates, "latest", side_effect=[OSError(), None]),
            patch.object(c, "ask") as ask,
            patch.object(update_ui.QMessageBox, "warning") as warn,
        ):
            for _ in range(2):
                c.check()
                self.wait(lambda: c.action.isEnabled())
            ask.assert_not_called()
            warn.assert_not_called()
            self.assertTrue(w.isVisible())

    def test_confirm_waits_for_current_transfer_before_restart(self):
        w, c, item = self.setup_controller()
        task = Mock()
        w.device_busy = True
        with (
            patch.object(update_ui.updates, "latest", return_value=item),
            patch.object(c, "ask", return_value=True),
            patch.object(update_ui.install, "prepare", return_value=task) as prep,
            patch.object(update_ui.install, "handoff") as start,
        ):
            c.check()
            self.wait(lambda: c.pending is not None)
            prep.assert_called_once()
            start.assert_not_called()
            w.device_busy = False
            self.wait(lambda: start.called)
            self.assertTrue(w.closing)
            start.assert_called_once_with(task)
            task.cleanup.assert_not_called()
