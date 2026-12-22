from datetime import datetime
import csv
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from termometri import charts
from termometri.archive import Archive, Settings
from termometri.history import Snapshot
from termometri.protocol import Sample


def stamp(year, month=1, day=2):
    return int(datetime(year, month, day, 12).timestamp())


A, B, C = ("00:00:00:00:00:01", "00:00:00:00:00:02", "00:00:00:00:00:03")


def sample(key, at, c):
    return Sample(key, "TP351S", at, c, 50, 2, -60)


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "db.sqlite3"
        self.archive = Archive(self.path)
        self.addCleanup(self.archive.close)
        for key, year in ((A, 2020), (B, 2021), (C, 2022)):
            self.archive.append(sample(key, stamp(year), year - 2000))

    def test_device_overwrite_or_shorter_buffer_does_not_prune_old_data(self):
        for year in (2020, 2021, 2026):
            packet = Snapshot(A, stamp(year), bytes.fromhex("cccc0104000000c80032ff6666"))
            self.archive.import_snapshot(packet)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(
                list(db.execute("SELECT at FROM measurements WHERE address=? ORDER BY at", (A,))),
                [(stamp(y),) for y in (2020, 2021, 2026)],
            )
        db.close()

    def test_replacements_preserve_every_row_and_apply_only_from_handover(self):
        a = self.archive
        a.save(A, Settings("Studio"))
        a.append(sample(A, stamp(2021), 35))
        a.append(sample(B, stamp(2022), 36))
        a.append(sample(C, stamp(2023), 23))
        all_rows = list(a.db.execute("SELECT * FROM measurements ORDER BY address,at"))
        self.assertTrue(hasattr(a, "register"), "Manca il registro dei cambi di dispositivo")
        a.register.replace(A, B, stamp(2021))
        a.register.replace(B, C, stamp(2022))
        old = Archive(self.path)
        self.addCleanup(old.close)
        self.assertEqual(old.register.retired(), {A, B})
        self.assertEqual(old.settings(C).alias, "Studio")
        self.assertEqual(old.first(C), stamp(2020))
        self.assertEqual([x[1] for x in old.history(C, 0, stamp(2025))], [20, 21, 22, 23])
        self.assertEqual([s.address for s in old.synced_sensors()], [C])
        dest = self.path.with_suffix(".csv")
        old.export(C, dest)
        with dest.open(encoding="utf-8-sig", newline="") as fp:
            rows = list(csv.DictReader(fp, delimiter=";"))
        self.assertEqual([r["Codice"] for r in rows], ["0001", "0002", "0003", "0003"])
        self.assertEqual(old.register.undo(C), B)
        self.assertEqual(old.register.retired(), {A})
        self.assertEqual([x[1] for x in old.history(B, 0, stamp(2025))], [20, 21, 36])
        self.assertEqual(
            list(a.db.execute("SELECT * FROM measurements ORDER BY address,at")), all_rows
        )

    def test_no_alias_merge_or_ambiguous_links(self):
        a = self.archive
        for key in (A, B, C):
            a.save(key, Settings("Stanza"))
        self.assertEqual(len(a.history(C, 0, stamp(2025))), 1)
        self.assertTrue(hasattr(a, "register"))
        a.register.replace(A, B, stamp(2021))
        for args in [
            (A, A, stamp(2022)),
            (B, A, stamp(2022)),
            (C, B, stamp(2022)),
            (B, C, stamp(2020)),
            (A, C, stamp(2022)),
            (B, "assente", stamp(2023)),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                a.register.replace(*args)
        self.assertEqual(a.register.retired(), {A})

    def test_long_view_preserves_extrema_and_gaps_across_years(self):
        a = self.archive
        a.append(sample(A, stamp(2020) + 60, 5))
        a.append(sample(A, stamp(2020) + 120, 30))
        a.append(sample(A, stamp(2026), -10))
        self.assertIn("2020", charts.fmt_time(stamp(2020), 6 * 365 * 86400))
        days = a.plot_rows(A, stamp(2020) - 3600, stamp(2026))
        self.assertEqual(len(days), 2)
        self.assertEqual((days[0].t_min, days[0].t_max, days[1].t_min), (5, 30, -10))
        self.assertEqual(len(a.history(A, 0, stamp(2026))), 4)
        a.append(sample(A, stamp(2026) + 60, 15))
        self.assertEqual(a.plot_rows(A, stamp(2020) - 3600, stamp(2026) + 60)[-1].t_max, 15)

    def test_verified_copy_with_open_wal_and_unchanged_original_on_error(self):
        from termometri.backups import backup_database
        target = self.path.with_name("copy.sqlite3")
        backup_database(self.path, target)
        self.assertTrue(target.exists())
        self.archive.append(sample(C, stamp(2026), 19))
        with self.assertRaises(ValueError):
            backup_database(self.path, self.path)
        with self.assertRaises((ValueError, sqlite3.Error)):
            backup_database(self.path.with_name("missing.sqlite"), target)
        copy = Archive(target)
        self.addCleanup(copy.close)
        self.assertEqual(copy.last[C].celsius, 22)
        self.assertEqual(self.archive.last[C].celsius, 19)

    def test_backup_rotation_preserves_last_good_copy(self):
        from termometri.backups import daily_backup
        import os

        saved = daily_backup(self.path)
        self.assertEqual(daily_backup(self.path), saved)
        os.utime(saved, (stamp(2020), stamp(2020)))
        self.archive.append(sample(C, stamp(2023), 18))
        second = daily_backup(self.path)
        self.assertNotEqual(second, saved)
        self.assertTrue(saved.exists())
        self.assertTrue(hasattr(self.archive, "backup_location"))
        self.assertEqual(second.parent, self.archive.backup_location)

    def test_scheduled_copy_runs_once_per_day_and_preserves_wal(self):
        from termometri import backups

        self.assertTrue(hasattr(backups, "BackupWorker"))
        with backups.BackupWorker(self.path) as worker:
            result = worker.schedule().result(timeout=10)
            self.assertTrue(result.exists())
            self.assertIsNone(worker.schedule())
        with sqlite3.connect(result) as restored:
            self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(restored.execute("SELECT COUNT(*) FROM measurements").fetchone(), (3,))
        restored.close()
