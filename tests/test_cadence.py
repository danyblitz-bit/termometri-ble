"""Verifica degli avanzamenti dello storico con sequenze sintetiche."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from termometri import history
from termometri.archive import Archive
from termometri.protocol import Sample
from test_history import AT, KEY, data


def series(second=9, flat=False, rolling=False):
    tick = AT // 60 * 60
    initial = [(180, 52)] * 40 if flat else [(180, 52)] * 4 + [(200 + i, 51) for i in range(36)]
    full = initial + [(161, 50)] * 30

    def packet(when, points):
        return history.Snapshot(KEY, when, data(points))

    points = initial.copy()
    samples = []
    for i in range(185):
        when = tick + second - 2 + i
        if i % 60 == 2:
            points = [(180, 52)] + points[:-1]
            full = [(180, 52)] + full
            if rolling:
                full.pop()
        samples.append((when + 0.22, when + 0.39, packet(when, points)))
    return (
        packet(tick + second - 3, initial + [(161, 50)] * 30),
        samples,
        packet(tick + second + 184, full),
    )


class CadenceTests(unittest.TestCase):
    def test_confirm_after_short_read_timeout(self):
        from termometri.cadence import analyze

        before, windows, after = series(15)
        # La conferma della coda può arrivare su una nuova connessione.
        later = history.Snapshot(
            KEY, after.requested_at + 360, data([(180, 52)] * 6 + list(after.records()))
        )
        self.assertIsNotNone(analyze(before, windows, later))

    def test_equal_temperatures_and_rolling_memory(self):
        for rolling in (True, False):
            with self.subTest(rolling=rolling):
                self.assertTrue(hasattr(history, "advance"))
                from termometri.cadence import analyze

                before, windows, after = series(15, rolling=rolling)
                result = analyze(before, windows, after)
                self.assertEqual(result.second, 15)
                self.assertEqual(len(result.edges), 4)
                self.assertEqual(result.address, KEY)
                self.assertAlmostEqual(result.edges[0][1] - result.edges[0][0], 1.17, places=4)

    def test_flat_or_unconfirmed_never_invents_phase(self):
        from termometri.cadence import analyze

        self.assertIsNone(analyze(*series(flat=True)))
        before, windows, after = series()
        self.assertIsNone(analyze(before, windows, before))
        self.assertIsNone(analyze(before, windows[:60], after))
        self.assertIsNone(analyze(before, windows[::2], after))
        windows[70] = (windows[70][0], windows[70][1], windows[0][2])
        self.assertIsNone(analyze(before, windows, after))

    def test_midnight_and_wraparound(self):
        from termometri.cadence import analyze, difference

        a, b, c = [analyze(*series(s)) for s in (59, 0, 3)]
        self.assertEqual([x.second for x in (a, b, c)], [59, 0, 3])
        self.assertEqual(difference(a, b), 1)
        self.assertEqual(difference(a, c), 4)
        self.assertEqual(difference(c, a), -4)

    def test_schedule_persists_each_sensor_and_ignores_failed_measurements(self):
        from termometri.cadence import analyze, PERIOD, RETRY

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            result = analyze(*series(12))
            with closing(Archive(path)) as a:
                a.append(Sample(KEY, "TP351S", AT, 18, 53, 2, -51))
                self.assertTrue(a.checks.due(KEY, AT))
                a.checks.record(result)
                self.assertFalse(a.checks.due(KEY, result.at + PERIOD - 1))
                self.assertTrue(a.checks.due(KEY, result.at + 15, after_clock=result.at + 10))
                self.assertFalse(a.checks.due(KEY, result.at + 15, after_clock=result.at - 1))
            with closing(Archive(path)) as a:
                self.assertFalse(a.checks.due(KEY, result.at + 4))
                self.assertTrue(a.checks.due(KEY, result.at + PERIOD))
                self.assertTrue(a.checks.due("other", result.at + 4))
                a.checks.attempt(KEY, result.at + PERIOD)
                self.assertFalse(a.checks.due(KEY, result.at + PERIOD + 1))
                self.assertFalse(a.checks.due(KEY, result.at + PERIOD + 1, after_clock=result.at + 10))
                self.assertTrue(a.checks.due(KEY, result.at + PERIOD + RETRY))
                self.assertEqual(a.checks.recent(KEY)[0], result)


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_cadence_session_keeps_full_history_and_stops_at_three(self):
        from termometri import sync

        self.assertTrue(hasattr(sync, "measure"))
        before, windows, after = series()
        calls = []

        async def read(n):
            calls.append(n)
            if len(calls) == 1:
                return (before.requested_at, before.requested_at + 0.2, before)
            if n == 28800:
                return (after.requested_at, after.requested_at + 1, after)
            return windows[len(calls) - 2]

        result = await sync.measure(read, lambda _: None, pace=False)
        self.assertEqual(calls, [28800] + [40] * 123 + [28800])
        self.assertEqual(result.snapshot, after)
        self.assertEqual(result.check.second, 9)
        self.assertEqual(len(result.check.edges), 3)

    async def test_no_trust_in_repeated_unchanging_windows(self):
        from termometri import sync

        self.assertTrue(hasattr(sync, "measure"))
        before, windows, after = series(flat=True)

        async def read(n):
            if n == 28800:
                return (before.requested_at, before.requested_at + 0.1, before)
            return windows[0]

        result = await sync.measure(read, lambda _: None, pace=False)
        self.assertIsNone(result.check)
        self.assertEqual(result.snapshot, before)

    def test_comparison_distinguishes_a_change_from_a_close_boundary(self):
        from termometri import cadence

        a, b, c = [cadence.analyze(*series(s)) for s in (15, 16, 19)]
        self.assertTrue(hasattr(cadence, "comparison"))
        self.assertIn("15", cadence.comparison([a]))
        self.assertIn("compatibile", cadence.comparison([b, a]))
        self.assertIn("+4 s", cadence.comparison([c, a]))
