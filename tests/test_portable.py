from unittest import TestCase
from unittest.mock import patch
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication


class PortableGuideTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_manual_is_readable_without_a_markdown_handler(self):
        from termometri.support import LocalManual

        manual = LocalManual(None)
        self.addCleanup(manual.close)
        self.assertIn("Nome e avvisi", manual.browser.toPlainText())
        with patch("termometri.support.QDesktopServices.openUrl") as open_url:
            manual.follow(QUrl("VERIFICA_FUNZIONI.md"))
            self.assertIn("Confronto operativo", manual.browser.toPlainText())
            manual.follow(QUrl("README.md"))
            self.assertIn("Avvio rapido", manual.browser.toPlainText())
            manual.follow(QUrl("file:///C:/unknown-file"))
            self.assertIn("Avvio rapido", manual.browser.toPlainText())
            open_url.assert_not_called()
            manual.follow(QUrl("https://github.com/danyblitz-bit/termometri-ble"))
            open_url.assert_called_once()
