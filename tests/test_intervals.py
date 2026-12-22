from contextlib import closing
from datetime import datetime
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from termometri.archive import Archive
from termometri.history import Snapshot
from termometri.protocol import Sample
from termometri.storage import events
from test_history import data

DAY = int(datetime(2026, 12, 19).timestamp())
KEY = "00:00:00:00:00:01"
OTHER = "00:00:00:00:00:02"


def value(i):
    return 125 + (i * 7) % 41, 50 + (i * 3) % 11


def record(a, key, start, end, phase):
    for i in range(start, end):
        t, h = value(i)
        at = DAY + i * 60 + phase
        a.append(Sample(key, "TP351S", at, t / 10, h, 2, -60))
        a.append(Sample(key, "TP351S", at + 1, (t + 1) / 10, h, 2, -60))


def packet(key, count, origin=0):
    return Snapshot(
        key, DAY + (count - 1) * 60 + 55, data([value(i) for i in reversed(range(origin, count))])
    )


def historical(a, key):
    rows = a.db.execute(
        "SELECT minute,at,celsius,humidity,battery,rssi,changes FROM measurements "
        "WHERE address=? ORDER BY minute",
        (key,),
    )
    return {
        int((m - DAY) // 60): t % 60
        for m, *row in rows
        for t, c, h, b, r in events(row)
        if r is None
    }


class IntervalTests(unittest.TestCase):
    def setUp(self):
        self.a = Archive(":memory:")
        self.addCleanup(self.a.close)

    def test_two_windows_one_transfer_and_two_devices(self):
        a = self.a
        for key, x, y in ((KEY, 7, 23), (OTHER, 31, 9)):
            record(a, key, 0, 720, x)
            record(a, key, 720, 1440, y)
            a.import_snapshot(packet(key, 1440))
        for key, x, y in ((KEY, 7, 23), (OTHER, 31, 9)):
            seconds = historical(a, key)
            self.assertEqual(len(seconds), 1440)
            for i in range(1440):
                self.assertEqual(seconds[i], x if i < 720 else y, (key, i))

    def test_no_extrapolation_or_reuse_of_latest_value(self):
        record(self.a, KEY, 720, 1440, 17)
        self.a.import_snapshot(packet(KEY, 1440))
        seconds = historical(self.a, KEY)
        self.assertEqual(seconds[0], 0)
        self.assertEqual(seconds[719], 0)
        self.assertEqual(seconds[720], 17)
        self.assertEqual(seconds[1439], 17)

    def test_gap_in_one_window_is_not_calibrated(self):
        record(self.a, KEY, 0, 310, 4)
        record(self.a, KEY, 420, 720, 42)
        self.a.import_snapshot(packet(KEY, 720))
        seconds = historical(self.a, KEY)
        self.assertEqual([seconds[i] for i in (0, 309, 310, 419, 420, 719)], [4, 4, 0, 0, 42, 42])

    def test_new_packet_does_not_move_previous_days_and_csv_matches(self):
        record(self.a, KEY, 0, 720, 15)
        self.a.import_snapshot(packet(KEY, 720))
        before = historical(self.a, KEY)
        record(self.a, KEY, 720, 1440, 32)
        self.a.import_snapshot(packet(KEY, 1440))
        self.assertEqual(before, {i: s for i, s in historical(self.a, KEY).items() if i < 720})
        self.assertEqual(self.a.import_snapshot(packet(KEY, 1440)).new, 0)
        with TemporaryDirectory() as folder:
            out = Path(folder) / "test.csv"
            self.a.export(KEY, out)
            with out.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=";"))
            self.assertEqual(len(rows), 1441)
            self.assertIn("~15s", rows[1][-1])
            self.assertIn("~32s", rows[-1][-1])

    def test_rebuild_old_global_estimates_and_keep_live(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "old.sqlite3"
            with closing(Archive(path)) as old:
                record(old, KEY, 0, 720, 12)
                old.import_snapshot(packet(KEY, 1440))
                with old.db:
                    old.db.execute("DROP TABLE IF EXISTS timing_windows")
                    old.db.execute("UPDATE measurements SET at=minute+12 WHERE rssi IS NULL")
                    old.db.execute("PRAGMA user_version=2")
            with closing(Archive(path)) as current:
                self.assertEqual(historical(current, KEY)[1000], 0)
                self.assertEqual(historical(current, KEY)[100], 12)
                self.assertEqual(current.last[KEY].at, DAY + 719 * 60 + 13)
                self.assertEqual(current.summary(KEY)[0], 1440)
                self.assertTrue((Path(temp) / "Backup" / "prima-intervalli.sqlite3").exists())
            with closing(Archive(path)) as reopened:
                self.assertEqual(historical(reopened, KEY)[100], 12)
                self.assertEqual(historical(reopened, KEY)[1000], 0)

    def test_graph_and_csv_distinguish_unknown_from_second_zero(self):
        record(self.a, KEY, 720, 1440, 0)
        self.a.import_snapshot(packet(KEY, 1440))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "clock.csv"
            self.a.export(KEY, path)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=";"))
            self.assertNotIn("~00s", rows[1][-1])
            self.assertIn("~min", rows[1][-1])
            self.assertIn("~00s", rows[-1][-1])
        points = self.a.plot_rows(KEY, DAY, DAY + 60)
        self.assertTrue(points[0][8])
        self.assertFalse(self.a.plot_rows(KEY, DAY + 720 * 60, DAY + 721 * 60)[0][8])

    def test_flat_half_day_cannot_borrow_valid_neighbour(self):
        record(self.a, KEY, 0, 720, 7)
        for i in range(720, 1440):
            self.a.append(Sample(KEY, "TP351S", DAY + 60 * i + 7, 20, 50, 2, -60))
        p = packet(KEY, 1440)
        readings = [(200, 50)] * 720 + list(p.records())[720:]
        self.a.import_snapshot(Snapshot(KEY, p.requested_at, data(readings)))
        self.assertEqual(historical(self.a, KEY)[719], 7)
        self.assertEqual(historical(self.a, KEY)[720], 0)

    def test_partial_final_minute_never_gets_a_future_time(self):
        record(self.a, KEY, 0, 719, 39)
        end = DAY + 719 * 60
        self.a.append(Sample(KEY, "TP351S", end + 2, 18.3, 64, 2, -60))
        p = packet(KEY, 720)
        self.a.import_snapshot(Snapshot(KEY, end + 4, p.frame))
        seconds = historical(self.a, KEY)
        self.assertEqual(seconds[710], 39)
        self.assertEqual(seconds[719], 0)
