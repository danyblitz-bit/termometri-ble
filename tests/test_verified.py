"""Orari verificati, con confini per minuto e dispositivo fisico."""

import csv
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from termometri.archive import Archive
from termometri.cadence import Check
from termometri.history import Snapshot
from termometri.protocol import Sample
from test_history import data
from test_intervals import DAY, KEY, OTHER, historical, packet, record


def check(key, index, second, *, delay=184):
    first = DAY + index * 60 + second
    edges = tuple((first + 60 * i - 0.78, first + 60 * i + 0.38) for i in range(3))
    return Check(key, first + delay, second, edges, 180)


class VerifiedTests(unittest.TestCase):
    def setUp(self):
        self.a = Archive(":memory:")
        self.addCleanup(self.a.close)
        for key in (KEY, OTHER):
            self.a.append(Sample(key, "TP351S", DAY - 3600, 17, 50, 2, -70))

    def test_existing_minutes_before_first_edge_are_preserved(self):
        a = self.a
        record(a, KEY, 0, 500, 7)
        a.import_snapshot(packet(KEY, 500))
        before = historical(a, KEY)
        self.assertEqual(before[350], 7)
        a.checks.record(check(KEY, 368, 10, delay=450))
        result = historical(a, KEY)
        self.assertEqual(result[368], 10)
        self.assertEqual(result[499], 10)
        self.assertEqual(result[367], 7)
        self.assertTrue(all(result[m] == before[m] for m in range(368)))
        self.assertTrue(all(r[2] < DAY + 368 * 60 for r in a.timing_windows(KEY)))
        rows = a.plot_rows(KEY, DAY + 368 * 60, DAY + 368 * 60 + 59)
        self.assertEqual([r[0] % 60 for r in rows], [7, 8, 10])
        self.assertFalse(any(r[7] or r[8] for r in rows))

    def test_changed_second_affects_only_its_period_and_does_not_run_estimator(self):
        a = self.a
        a.checks.record(check(KEY, 0, 10))
        a.checks.record(check(OTHER, 0, 21))
        with (
            patch(
                "termometri.sensor_store.fit_clock",
                side_effect=AssertionError("stima dopo verifica"),
            ),
            patch(
                "termometri.intervals.local_fit",
                side_effect=AssertionError("ricalcolo dopo verifica"),
            ),
        ):
            a.import_snapshot(packet(KEY, 18))
            old = historical(a, KEY)
            a.checks.record(check(KEY, 18, 14))
            a.import_snapshot(packet(KEY, 27))
            a.import_snapshot(packet(OTHER, 27))
        self.assertTrue(all(s == 10 for s in old.values()))
        self.assertEqual(historical(a, KEY), {i: 10 if i < 18 else 14 for i in range(27)})
        self.assertEqual(set(historical(a, OTHER).values()), {21})
        with TemporaryDirectory() as folder:
            out = Path(folder) / "clock.csv"
            a.export(KEY, out)
            with out.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=";"))
            self.assertIn("10s", rows[-10][-1])
            self.assertNotIn("~", rows[-10][-1])
            self.assertIn("14s", rows[-1][-1])
            self.assertNotIn("~", rows[-1][-1])

    def test_late_backfill_obeys_each_period_even_across_zero(self):
        self.a.checks.record(check(KEY, 5, 59))
        self.a.checks.record(check(KEY, 12, 0))
        self.a.import_snapshot(packet(KEY, 18))
        self.assertEqual(historical(self.a, KEY), {i: 59 if 5 <= i < 12 else 0 for i in range(18)})
        rows = self.a.plot_rows(KEY, DAY, DAY + 17 * 60)
        self.assertTrue(rows[0][8])
        self.assertFalse(rows[-1][7])
        self.assertFalse(rows[-1][8])

    def test_request_before_second_uses_last_available_minute(self):
        self.a.checks.record(check(KEY, 1, 21))
        self.a.import_snapshot(Snapshot(KEY, DAY + 600 + 20, data([(199, 40)])))
        self.assertEqual(historical(self.a, KEY), {9: 21})
        self.a.import_snapshot(Snapshot(KEY, DAY + 600 + 21, data([(198, 40), (199, 40)])))
        self.assertEqual(historical(self.a, KEY), {9: 21, 10: 21})

    def test_replacement_does_not_inherit_the_previous_clock(self):
        a = self.a
        a.checks.record(check(KEY, 2, 15))
        a.import_snapshot(packet(KEY, 12))
        a.import_snapshot(packet(OTHER, 20))
        a.register.replace(KEY, OTHER, DAY + 12 * 60)
        rows = a.plot_rows(OTHER, DAY, DAY + 20 * 60)
        self.assertEqual(rows[10][0] % 60, 15)
        self.assertTrue(rows[-1][8])

    def test_new_check_and_snapshot_commit_together(self):
        a = self.a
        first = check(KEY, 1, 10)
        a.checks.record(first)
        a.import_snapshot(packet(KEY, 14))
        prior = historical(a, KEY)
        new = check(KEY, 11, 17)
        frame = Snapshot(KEY, new.at, data([(201, 42)]))
        a.db.execute(
            "CREATE TRIGGER reject_sync BEFORE INSERT ON sync_state "
            "BEGIN SELECT RAISE(ABORT,'errore test'); END"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            a.import_snapshot(frame, check=new)
        self.assertEqual(a.checks.recent(KEY), [first])
        self.assertEqual(historical(a, KEY), prior)
        a.db.execute("DROP TRIGGER reject_sync")
        a.import_snapshot(frame, check=new)
        self.assertEqual(historical(a, KEY)[10], 10)
        self.assertEqual(historical(a, KEY)[11], 17)

    def test_backfill_with_a_changed_check_preserves_existing_estimates(self):
        a = self.a
        record(a, KEY, 0, 500, 7)
        a.import_snapshot(packet(KEY, 500, origin=50))
        a.checks.record(check(KEY, 368, 10))
        before = historical(a, KEY)
        next_check = check(KEY, 503, 15, delay=3 * 60 + 40)
        new = packet(KEY, 507)
        self.assertEqual(new.requested_at, next_check.at)
        with patch(
            "termometri.intervals.local_fit",
            side_effect=AssertionError("ricalcolo di stime congelate"),
        ):
            a.import_snapshot(new, check=next_check)
        self.assertEqual({m: s for m, s in historical(a, KEY).items() if m in before}, before)
        self.assertEqual(historical(a, KEY)[506], 15)

    def test_upgrade_v3_reanchors_once_only_and_keeps_backup(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            with closing(Archive(path)) as old:
                old.append(Sample(KEY, "TP351S", DAY - 60, 18, 40, 2, -55))
                old.import_snapshot(packet(KEY, 20))
                old.checks.record(check(KEY, 3, 15))
                old.checks.record(check(KEY, 10, 13))
                with old.db:
                    old.db.execute("UPDATE measurements SET at=minute+5 WHERE rssi IS NULL")
                    old.db.execute("PRAGMA user_version=3")
            for _ in range(2):
                with closing(Archive(path)) as a:
                    s = historical(a, KEY)
                    self.assertEqual([s[i] for i in (0, 2, 3, 9, 10, 19)], [5, 5, 15, 15, 13, 13])
                    self.assertEqual(a.summary(KEY)[0], 21)
            self.assertEqual(len(list((Path(folder) / "Backup").glob("prima-secondi*.sqlite3"))), 1)
