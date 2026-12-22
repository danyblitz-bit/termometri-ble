from unittest import TestCase
from termometri import history, timing
from termometri.archive import Archive
from termometri.protocol import Sample
from test_history import data, KEY, AT


class TimingTests(TestCase):
    def test_find_phase_and_validate_on_later_values(self):
        points = [(150 + (i * 7) % 29, 50 + i % 5) for i in range(500)]
        live = sorted(
            row
            for i, (t, h) in enumerate(points)
            for row in [(AT - 60 * i - 24, t, h), (AT - 60 * i - 23, t + 1, h)]
        )
        result = timing.fit_clock(AT, points, live)
        self.assertTrue(result.accepted)
        self.assertLessEqual(abs(result.offset + 24), 1)
        self.assertGreater(result.matches, result.baseline)

    def test_flat_data_cannot_establish_lag(self):
        points = [(150, 50)] * 500
        live = sorted((AT - 60 * i, 150, 50) for i in range(500))
        self.assertFalse(timing.fit_clock(AT, points, live).accepted)

    def test_long_plateaus_need_independent_transition_support(self):
        points = [(150 + (i // 50) % 4, 56) for i in range(600)]
        live = sorted(
            row
            for i, (t, h) in enumerate(points)
            for row in [(AT - 60 * i - 20, t, h), (AT - 60 * i - 19, t + 1, h)]
        )
        self.assertFalse(timing.fit_clock(AT, points, live).accepted)

    def test_real_clock_order_and_reversal_are_never_smoothed(self):
        points = [(1, 12.5, 50), (2, 12.8, 51), (3, 12.4, 50), (4, 12.5, 51)]
        self.assertEqual(timing.order_curve(points), points)

    def test_same_sampling_second_despite_different_request_times(self):
        points = [(150 + (i * 7) % 29, 50 + i % 5) for i in range(500)]
        live = sorted(
            row
            for i, (t, h) in enumerate(points)
            for row in [(AT - 60 * i - 21, t, h), (AT - 60 * i - 20, t + 1, h)]
        )
        for delta in (0, 14):
            fit = timing.fit_clock(AT + delta, points, live)
            self.assertTrue(fit.accepted)
            self.assertEqual(fit.offset + delta, -21)
            self.assertGreater(fit.changed, 100)

    def test_keep_memory_and_live_variations_in_either_order(self):
        for first in (True, False):
            a = Archive(":memory:")
            self.addCleanup(a.close)
            minute = AT // 60 * 60
            a.append(Sample(KEY, "TP351S", minute - 20, 16.7, 50, 2, -65))
            snap = history.Snapshot(KEY, minute + 20, data([(166, 50)]))
            if first:
                a.import_snapshot(snap)
            a.append(Sample(KEY, "TP351S", minute + 36, 16.5, 50, 2, -65))
            a.append(Sample(KEY, "TP351S", minute + 70, 16.4, 50, 2, -65))
            if not first:
                a.import_snapshot(snap)
            a.import_snapshot(snap)
            self.assertEqual(a.summary(KEY)[0], 3)
            self.assertEqual(
                [x[1] for x in a.plot_rows(KEY, minute - 60, minute + 120)],
                [16.7, 16.6, 16.5, 16.4],
            )

    def test_tied_seconds_use_both_neighbours_without_inventing_values(self):
        points = [(1, 16.7, 61), (2, 16.5, 61), (2, 16.6, 61), (3, 16.4, 61)]
        self.assertEqual(timing.order_curve(points), [points[i] for i in (0, 2, 1, 3)])
        self.assertEqual(
            timing.order_curve(points + [points[3]]), [points[i] for i in (0, 2, 1, 3)]
        )
