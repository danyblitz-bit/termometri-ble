from unittest import TestCase
from dataclasses import replace
from termometri.history import Snapshot, BadFrame
from termometri.protocol import Sample
from termometri.storage import events
from termometri.archive import Archive
from termometri.cadence import Check
from test_history import KEY, data
from test_intervals import DAY


class BoundaryTests(TestCase):
    def setUp(self):
        self.a = Archive(":memory:")
        self.addCleanup(self.a.close)
        self.live = Sample(KEY, "TP351S", DAY, 21, 70, 2, -52)
        self.a.append(self.live)
        self.before = [(110 + i % 20, 32 + i // 7) for i in range(70)]
        self.check(0, 10)
        self.add(self.before, 69, second=11)
        # Una richiesta incrementale corta non offre una firma utile.
        self.add(self.before[-3:], 69, second=20)

    def check(self, index, second):
        c = self.proof(index, second)
        self.a.checks.record(c)

    def proof(self, index, second=0):
        at = DAY + index * 60 + second
        return Check(
            KEY,
            at + 120,
            second,
            tuple((at + i * 60 - 0.8, at + i * 60 + 0.4) for i in range(3)),
            130,
        )

    def add(self, rows, last, second=0, **kwargs):
        return self.a.import_snapshot(
            Snapshot(KEY, DAY + last * 60 + second, data(rows[::-1])), **kwargs
        )

    def rows(self):
        result = {}
        for m, *row in self.a.db.execute(
            "SELECT minute,at,celsius,humidity,battery,rssi,changes FROM measurements ORDER BY minute"
        ):
            for p in events(row):
                if p[-1] is None:
                    result.setdefault((m - DAY) // 60, []).append(
                        (p[0] % 60, round(p[1] * 10), p[2])
                    )
        return result

    def test_skip_at_setting_preserves_prior_and_live_then_full_again(self):
        self.a.append(replace(self.live, at=DAY + 71 * 60 + 15))
        old = self.rows()
        values = self.before + [(188, 52), (189, 50), (190, 51), (192, 50)]
        report = self.add(values, 74, check=self.proof(72), clock_set_at=DAY + 71 * 60 + 3)
        self.assertEqual((report.conflicts, report.new, report.repeated), (0, 4, 70))
        current = self.rows()
        self.assertEqual({m: current[m] for m in old}, old)
        self.assertEqual(current[70], [(10, 188, 52)])
        self.assertNotIn(71, current)
        self.assertEqual(current[72], [(0, 189, 50)])
        self.assertEqual(current[74], [(0, 192, 50)])
        self.assertEqual(
            self.a.history(KEY, DAY + 71 * 60, DAY + 72 * 60 - 1), [(DAY + 71 * 60 + 15, 21, 70)]
        )
        self.add([(193, 49)], 75)
        next_report = self.add(values + [(193, 49), (194, 48)], 76)
        self.assertEqual((next_report.conflicts, next_report.new), (0, 1))
        self.assertEqual(self.rows()[74], [(0, 192, 50)])
        self.assertNotIn(71, self.rows())

    def test_phase_change_without_gap_does_not_remove_minute(self):
        values = self.before + [(188, 52), (189, 50), (190, 51), (192, 50), (193, 49)]
        self.add(values, 74, check=self.proof(72), clock_set_at=DAY + 71 * 60 + 55)
        self.assertEqual(self.rows()[71], [(10, 189, 50)])
        self.assertEqual(self.rows()[72], [(0, 190, 51)])

    def test_prior_incremental_one_minute_late_keeps_both_observations(self):
        # Le misure più vecchie sono ancora esatte. I 17 record dell'ultimo
        # trasferimento si trovano integralmente e una sola volta un minuto prima.
        new = [(200 + i, 55) for i in range(20)]
        self.add(new[:17], 87, second=30)
        frame = self.before + new + [(221, 56), (222, 56), (223, 56)]
        result = self.add(frame, 92, check=self.proof(90), clock_set_at=DAY + 89 * 60 + 55)
        self.assertGreater(result.conflicts, 0)
        self.assertEqual(self.rows()[90], [(0, 221, 56)])
        self.assertEqual(self.rows()[20], [(10, *self.before[20])])
        self.assertCountEqual(self.rows()[71], [(10, 200, 55), (10, 201, 55)])

    def test_unverified_change_never_advances_cursor(self):
        old = self.rows()
        with self.assertRaises(BadFrame):
            self.add(self.before + [(190, 65)], 72, clock_set_at=DAY + 71 * 60 + 2)
        self.assertEqual(self.rows(), old)
        self.assertEqual(self.a.history_position(KEY, DAY + 72 * 60)[0], DAY + 69 * 60)

    def test_unrelated_data_is_not_silently_realigned(self):
        old = self.rows()
        with self.assertRaises(BadFrame):
            self.add([(380, 50)] * 74, 74, check=self.proof(72), clock_set_at=DAY + 71 * 60 + 3)
        self.assertEqual(self.rows(), old)
        self.assertEqual(self.a.checks.recent(KEY)[0].second, 10)
