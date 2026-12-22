from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import sqlite3
import unittest
from termometri.archive import Archive
from termometri.history import Snapshot
from termometri.protocol import Sample


class UnifiedTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "db.sqlite3"

    def legacy(self, orphan=False):
        db = sqlite3.connect(self.path)
        db.executescript("""
        CREATE TABLE readings(address,model,at,celsius,humidity,battery,rssi);
        CREATE TABLE sensor_minutes(address,at,tenths,humidity);
        CREATE TABLE downloads(address, requested_at, digest, anchor, count, missing, conflicts, raw);
        INSERT INTO readings VALUES ('A','TP350S',602,21.2,46,2,-65), ('A','TP350S',609,21.4,44,2,-64);
        INSERT INTO sensor_minutes VALUES ('A',540,210,47),('A',600,211,45);
        """)
        if orphan:
            db.execute("INSERT INTO sensor_minutes VALUES ('Z',480,200,40)")
        db.commit()
        db.close()

    def test_single_timeline_migration_and_reopen(self):
        self.legacy()
        for _ in range(2):
            a = Archive(self.path)
            try:
                tables = {
                    r[0] for r in a.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
                self.assertIn("measurements", tables)
                self.assertTrue(tables.isdisjoint({"readings", "sensor_minutes", "downloads"}))
                self.assertEqual(a.history("A", 0, 700), [(540, 21.0, 47), (609, 21.4, 44)])
                self.assertEqual(a.summary("A"), (2, 540, 609))
                row = a.db.execute("SELECT changes FROM measurements WHERE minute=600").fetchone()
                self.assertEqual(
                    json.loads(row[0]), [[600, 21.1, 45, None, None], [602, 21.2, 46, 2, -65]]
                )
                path = self.path.with_suffix(".csv")
                a.export("A", path)
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream, delimiter=";"))
                self.assertEqual(len(rows), 2)
                self.assertNotIn("Origine", rows[0])
                self.assertEqual(rows[1]["Min °C"], "21,1")
                self.assertEqual(rows[1]["Osservazioni"], "3")
                self.assertEqual(rows[1]["Max °C"], "21,4")
            finally:
                a.close()
        self.assertTrue((self.path.parent / "Backup" / "prima-unificazione.sqlite3").is_file())

    def test_validation_failure_keeps_original(self):
        self.legacy(orphan=True)
        with self.assertRaises(ValueError):
            Archive(self.path)
        db = sqlite3.connect(self.path)
        try:
            self.assertEqual(db.execute("SELECT count(*) FROM sensor_minutes").fetchone(), (3,))
            self.assertFalse(
                db.execute("SELECT 1 FROM sqlite_master WHERE name='measurements'").fetchone()
            )
        finally:
            db.close()

    def test_both_arrival_orders_choose_real_timestamp(self):
        a = Archive(self.path)
        try:
            for k in ("A", "B"):
                a.append(Sample(k, "TP350S", 481, 20, 47, 2, -65))
                pkt = Snapshot(k, 609, bytes.fromhex("cccc0104000000c80032ff6666"))
                live = Sample(k, "TP350S", 605, 20.2, 48, 2, -67)
                if k == "A":
                    a.append(live)
                    a.import_snapshot(pkt)
                else:
                    a.import_snapshot(pkt)
                    a.append(live)
                self.assertEqual(a.history(k, 0, 700), [(481, 20.0, 47), (605, 20.2, 48)])
        finally:
            a.close()
