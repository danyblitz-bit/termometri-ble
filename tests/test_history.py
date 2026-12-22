from dataclasses import replace
from datetime import datetime
import csv
from pathlib import Path
import sqlite3
import struct
from tempfile import TemporaryDirectory
import unittest

from termometri.history import Snapshot, Transfer, BadFrame, request
from termometri.archive import Archive
from termometri.protocol import Sample
from termometri.sensor_store import Report
from termometri.charts import segments

AT = int(datetime(2026, 12, 18, 15, 36, 3).timestamp())
KEY = "00:00:00:00:AB:CD"
LIVE = Sample(KEY, "TP351S", AT, 21.3, 42, 2, -60)


def data(points):
    body = bytearray([1])
    body.extend((3*len(points)+1).to_bytes(3, "little"))
    body.append(0)
    for temp, hum in points:
        body.extend(struct.pack("<hB", temp, hum))
    return b"\xcc\xcc" + body + bytes([sum(body)%256]) + b"\x66\x66"


class HistoryProtocolTests(unittest.TestCase):
    def test_long_graph_breaks_only_on_real_gaps(self):
        points = [(n*60, 200) for n in range(20352)]
        reduced = list(segments(points, 0, 20352*60, 420))
        self.assertEqual(len(reduced), 1)
        self.assertLess(len(reduced[0]), 1000)
        del points[50:60]
        self.assertEqual(len(list(segments(points,0,20352*60,420))), 2)

    def test_request(self):
        # Valori costruiti dal formato dell'app, inclusi 28800 = 0x7080 e somma.
        self.assertEqual(request(AT).hex(), "cccc01090000001a0c120f24038070686666")
        for invalid in [0, -1, 28801]:
            with self.assertRaises(ValueError):
                request(AT, invalid)

    def test_fragments_and_live_before_stream(self):
        points = [(-12, 52), (210, 41), (220, 100)]
        msg = data(points)
        for width in range(1, len(msg)+1):
            t = Transfer()
            self.assertFalse(t.push(b"\xc2\x00\x00\xef\x00\x28\x2c"))
            for i in range(0, len(msg), width):
                self.assertEqual(t.push(msg[i:i+width]), i+width >= len(msg))
            packet = Snapshot(KEY, AT, bytes(t.data))
            self.assertEqual(packet.count, 3)
            self.assertEqual(list(packet.records()), points)

    def test_bad_frame(self):
        msg = data([(20, 33)])
        for bad in [msg[:-1], msg+b"f", b"", msg[:4], msg[:-1]+b"g"]:
            with self.assertRaises(BadFrame):
                Snapshot(KEY, AT, bad)
        for i in range(len(msg)):
            damaged = bytearray(msg)
            damaged[i] ^= 1
            with self.subTest(i=i), self.assertRaises(BadFrame):
                Snapshot(KEY, AT, bytes(damaged))

    def test_three_byte_length_and_limit(self):
        msg = data([(123, 45)]*28800)
        self.assertTrue(Transfer().push(msg))
        self.assertEqual(Snapshot(KEY, AT, msg).count, 28800)
        with self.assertRaises(BadFrame):
            Transfer().push(data([(123, 45)]*28801)[:7])


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.close)
        self.store.append(replace(LIVE,at=AT-7200))
        self.minute = AT-AT%60

    def add(self, points, at=AT, address=KEY):
        return self.store.import_snapshot(Snapshot(address, at, data(points)))

    def test_gaps_duplicates_and_priority(self):
        self.store.append(LIVE)
        points = [(214, 43), (-1, 255), (-10, 52)]
        # Due osservazioni nuove anche se la prima completa un minuto già presente.
        self.assertEqual(self.add(points), Report(2, 0, 1, 0))
        self.assertEqual(self.store.summary(KEY)[0],3)
        self.assertEqual(self.add(points), Report(0, 2, 1, 0))
        self.assertEqual(self.store.history(KEY, AT-300, AT),
                         [(self.minute-120, -1, 52), (AT, 21.3, 42)])
        self.assertEqual(self.store.last, {KEY: LIVE})
        self.assertEqual(self.store.first(KEY), AT-7200)

    def test_verified_sequence_across_minute_boundary(self):
        previous = [(190+i, 60) for i in range(22)]
        self.add(previous)
        fresh = [(201, 60), (200, 60), (198, 60)] + previous
        self.assertEqual(self.add(fresh, AT+150), Report(3, 22, 0, 0))
        self.assertEqual(self.add(fresh, AT+150), Report(0, 25, 0, 0))
        rows = self.store.history(KEY, AT-1800, AT+150)
        self.assertEqual([(round(c*10),h) for t,c,h in reversed(rows)], fresh)
        self.assertEqual(rows[-1][0], self.minute+120)
        self.assertEqual(self.store.last[KEY], replace(LIVE,at=AT-7200))
        self.assertEqual(self.store.db.execute("SELECT count FROM sync_state").fetchone()[0],25)

    def test_same_measurements_do_not_prove_a_time_shift(self):
        self.add([(200, 50)]*30)
        self.assertEqual(self.add([(200, 50)]*30, AT+60), Report(1,29,0,0))

    def test_conflict_records_discrepancy_and_preserves_original(self):
        self.add([(191, 55)])
        self.assertEqual(self.add([(202, 44)]), Report(0,0,0,1))
        self.assertEqual(self.store.history(KEY, AT-60, AT), [(self.minute,19.1,55)])
        self.assertEqual({row[1] for row in self.store.plot_rows(KEY,AT-60,AT)},{19.1,20.2})
        self.assertEqual(self.store.db.execute("SELECT conflicts FROM sync_state").fetchone()[0], 1)

    def test_invalid_is_atomic_and_different_sensors_are_separate(self):
        with self.assertRaises(BadFrame):
            self.add([(180, 90), (200, 101)])
        self.assertEqual(self.store.summary(KEY), (1,AT-7200,AT-7200))
        other = "00:00:00:01:AB:CD"
        with self.assertRaises(BadFrame):
            self.add([(100,40)], address=other)
        self.store.append(replace(LIVE, address=other))
        self.add([(100,40)], address=other)
        self.assertEqual(self.store.summary(KEY)[0], 1)
        self.assertEqual(self.store.summary(other)[0], 1)

    def test_rollback_on_write_error(self):
        self.store.db.execute("CREATE TRIGGER reject_batch BEFORE INSERT ON sync_state "
                              "BEGIN SELECT RAISE(ABORT,'errore test'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.add([(210, 42)])
        self.assertEqual(self.store.summary(KEY), (1,AT-7200,AT-7200))

    def test_export_single_timeline(self):
        self.store.append(LIVE)
        self.add([(203, 45), (198, 46)])
        with TemporaryDirectory() as folder:
            out = Path(folder)/"test.csv"
            self.store.export(KEY, out)
            with out.open(encoding="utf-8-sig",newline="") as stream:
                rows = list(csv.DictReader(stream,delimiter=";"))
            self.assertEqual(len(rows),3)
            self.assertNotIn("Origine",rows[0])
            self.assertEqual(rows[1]["Segnale dBm"], "")
            self.assertEqual(rows[1]["Batteria (0-2)"], "")
            self.assertEqual(rows[2]["Temperatura °C"], "21,3")
