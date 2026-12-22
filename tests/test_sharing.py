from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
from unittest import TestCase
from unittest.mock import patch
from dataclasses import replace
from termometri.archive import Archive, Settings
from test_extensions import S, KEY
from termometri import charts


class ExportTests(TestCase):
    def test_interpolation_is_bounded_and_separate(self):
        self.assertTrue(hasattr(charts, "interpolate"))
        self.assertAlmostEqual(charts.interpolate((0, 18.9), (180, 20.1), 60), 19.3)
        self.assertIsNone(charts.interpolate((0, 18), (6000, 25), 60))
        self.assertIsNone(charts.interpolate((0, 18), (180, 25), 200))

    def test_all_and_resolution(self):
        from termometri import sharing

        with closing(Archive(":memory:")) as a, TemporaryDirectory() as tmp:
            a.save(KEY, Settings("=Cucina"))
            for k in (KEY, "00:01:02:03:04:05"):
                for i in [0, 1, 2, 16]:
                    a.append(replace(S, address=k, at=1800000000 + 60 * i, celsius=20 + i))
            file = Path(tmp) / "all.csv"
            opts = sharing.Options(tuple(a.last), 1800000000, 1800000000 + 900, 15)
            count = sharing.export(a, opts, file)
            self.assertEqual(count, 2)
            with file.open(encoding="utf-8-sig", newline="") as fp:
                rows = list(csv.DictReader(fp, delimiter=";"))
            self.assertEqual({r["Media °C"] for r in rows}, {"21,0"})
            self.assertTrue(all(not r["Nome"].startswith("=") for r in rows))
            self.assertTrue(all(r["Minuti"] == "3" for r in rows))
            self.assertEqual(sharing.export(a, replace(opts, step=1), file), 6)
            self.assertEqual(sharing.export(a, replace(opts, step=1, end=1800000000 + 59), file), 2)

    def test_temppro_roundtrip_single_and_zip_multiple(self):
        from termometri import sharing, temppro
        from termometri.export_dialog import deliver
        from zipfile import ZipFile

        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "source.db"
            with closing(Archive(db)) as a:
                for k in (KEY, "00:01:02:03:04:05"):
                    for i in [0, 1, 2, 16]:
                        a.append(replace(S, address=k, at=1800000000 + 60 * i, celsius=20 + i))
                keys = tuple(a.last)
            opts = sharing.Options(
                (KEY,), 1800000000, 1800001800, 15, temppro=True, fahrenheit=True
            )
            out = Path(tmp) / "result.csv"
            self.assertEqual(deliver(db, opts, out, None), 2)
            records = list(temppro.read_csv(out.read_text(encoding="utf-8-sig"), KEY, S.model))
            self.assertEqual([r.sample.celsius for r in records], [20, 36])
            self.assertEqual([r.sample.at for r in records], [1800000000, 1800000960])
            archive = out.with_suffix(".zip")
            self.assertEqual(deliver(db, replace(opts, keys=keys), archive, None), 4)
            with ZipFile(archive) as z:
                self.assertEqual(len(z.namelist()), 2)
                for name in z.namelist():
                    self.assertIn(b"Temperature_Fahrenheit", z.read(name))

    def test_mail_attachment_tls_no_real_recipient(self):
        from termometri import sharing

        msg = sharing.message("user@example.org", "test@example.org", b"data")
        self.assertEqual(next(msg.iter_attachments()).get_payload(decode=True), b"data")
        with self.assertRaises(ValueError):
            sharing.message("user@example.org", "test@example.org\nBcc: other@example.org", b"data")
        with patch("termometri.sharing.smtplib.SMTP_SSL") as smtp:
            smtp.return_value.__enter__.return_value.send_message.return_value = {}
            sharing.send(msg, "smtp.example.org", 465, "test", "secret", True)
            client = smtp.return_value.__enter__.return_value
            client.login.assert_called_once()
            client.send_message.assert_called_once_with(msg)
        self.assertNotIn("secret", msg.as_string())
