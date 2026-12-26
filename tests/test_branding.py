from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import test_window as base
from termometri.version import VERSION


class StudioTests(TestCase):
    setUpClass = classmethod(base.WindowTests.setUpClass.__func__)
    setUp = base.WindowTests.setUp
    start = base.WindowTests.start

    def test_badge_contact_and_zoom_without_sensors(self):
        from termometri.branding import StudioDialog, CONTACT
        w = self.start()
        self.assertTrue(w.studio.isVisible())
        self.assertIn(VERSION, w.studio.accessibleName())
        w.studio.click()
        self.app.processEvents()
        dialog = w.findChild(StudioDialog)
        self.assertTrue(dialog.isVisible())
        self.assertFalse(dialog.art.logo.isNull())
        self.assertTrue(dialog.isSizeGripEnabled())
        self.assertEqual(dialog.email.text(), "8odd.studios8@gmail.com")
        with patch("termometri.branding.QDesktopServices.openUrl", return_value=True) as launch:
            dialog.email.click()
            self.assertEqual(launch.call_args.args[0].toString(), "mailto:" + CONTACT)
        with patch.object(QApplication, "clipboard") as clipboard:
            dialog.copy.click()
            clipboard.return_value.setText.assert_called_once_with(CONTACT)
        # Intercetta il cambio di stato per non massimizzare una finestra di test.
        with patch.object(dialog, "showMaximized") as enlarge:
            dialog.art.click()
            enlarge.assert_called_once()
        QTest.keyClick(dialog, Qt.Key_Escape)
        self.assertFalse(dialog.isVisible())

    def test_help_separates_app_contact_from_manufacturer(self):
        from termometri.branding import StudioDialog
        from termometri.support import HelpDialog
        w = self.start()
        help_page = HelpDialog(w)
        self.addCleanup(help_page.close)
        help_page.studio.click()
        self.app.processEvents()
        dialog = help_page.findChild(StudioDialog)
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.email.text(), "8odd.studios8@gmail.com")
        dialog.close()

    def test_badge_compact_window_languages_and_themes(self):
        w = self.start()
        w.receiver.send(self.two)
        w.resize(855, 695)
        for theme in ("Scuro", "Chiaro"):
            w.themes[theme].trigger()
            for code in ("it", "en", "fr", "es", "de"):
                w.set_language(code)
                self.app.processEvents()
                self.assertTrue(w.studio.isVisibleTo(w))
                self.assertLessEqual(w.studio.sizeHint().width(), w.studio.width())
                self.assertTrue(w.centralWidget().rect().contains(w.studio.geometry()))
                self.assertGreater(w.temperature.plot.height(), 0)
                self.assertGreater(w.humidity.plot.height(), 0)
        w.set_language("it")
