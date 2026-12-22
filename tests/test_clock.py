from unittest import TestCase
from datetime import datetime
from termometri import clock_sync as c


class ClockTests(TestCase):
    def test_packet(self):
        self.assertEqual(
            c.command(datetime(2026, 12, 21, 21, 13, 46), False).hex(), "a51a0c15150d2e01005a"
        )

    def test_windows_only_recent_locked_time(self):
        self.assertTrue(hasattr(c, "parse"))
        raw = """Indicatore di secondo intercalare: 0(nessun avviso)
Strato: 5 (riferimento secondario)
Origine: time.windows.com,0x9
Differenza fase: -0.035s
Ultimo errore di sincronizzazione: 0 (OK)
Tempo trascorso dall'ultima sincronizzazione riuscita: 40.1s"""
        self.assertAlmostEqual(c.parse(raw), -0.035)
        for bad in (
            "",
            raw.replace("40.1s", "9001s"),
            raw.replace("0.035", "0.88"),
            raw.replace("0 (OK)", "9 (errore)"),
            raw.replace("0(nessun", "3(nessun"),
        ):
            with self.assertRaises(ValueError):
                c.parse(bad)
