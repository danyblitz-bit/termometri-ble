from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import csv
import unittest

from termometri.archive import Archive, Settings
from termometri.charts import compact
from termometri.preferences import parse_limits
from termometri.protocol import Sample, decode, warnings
from termometri.radio import receive

BASE = Sample("00:00:00:00:AB:CD", "TP351S", 500, 20.0, 40, 2, -60)


def parse(hex_data, name="TP351S (ABCD)"):
    raw = bytes.fromhex(hex_data)
    return decode(name, BASE.address, {int.from_bytes(raw[:2], "little"): raw[2:]}, -60, 500)


class ProtocolTests(unittest.TestCase):
    def test_company_field_is_part_of_temperature(self):
        self.assertEqual(parse("c2c80028223301"), BASE)
        self.assertEqual(parse("c2cc0028223301").celsius, 20.4)
        self.assertEqual(parse("c20a0128223301").celsius, 26.6)

    def test_extended_and_signed(self):
        self.assertEqual(parse("c2f4ff64012b01aabbccddeeff", "TP350S"),
                         replace(BASE, model="TP350S", celsius=-1.2, humidity=100, battery=1))

    def test_battery_unknown_not_reported_as_low(self):
        self.assertIsNone(parse("c2c80028243301").battery)
        self.assertEqual(parse("c2c80028203301").battery, 0)

    def test_reject_invalid(self):
        for raw in ("c2", "c201", "c2c8002822", "c2ffffff223301", "c2c80065223301",
                    "c2014028223301", "c3c80028223301", "c2c80028223301ff"):
            with self.subTest(raw=raw):
                self.assertIsNone(parse(raw))
        self.assertIsNone(parse("c2c80028223301", "TP351S-extra"))
        self.assertIsNone(parse("c2c80028223301", "OTHER"))
        self.assertIsNone(decode("TP350S", BASE.address, {}, 0, 5))

    def test_conflict(self):
        data = bytes.fromhex("0028223301")
        self.assertIsNone(decode("TP351S", BASE.address,
                                 {0xC8C2:data, 0xC9C2:data}, -60, 500))

    def test_adapter(self):
        device = SimpleNamespace(name="TP351S", address=BASE.address)
        adv = SimpleNamespace(local_name=None, manufacturer_data={
            0xC8C2: bytes.fromhex("0028223301")}, rssi=-60)
        sample = receive(device, adv)
        self.assertEqual(replace(sample, at=500), BASE)
        self.assertEqual(sample.code, "ABCD")


class LimitsTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_limits(["", "20,5", "30", ""]), (None, 20.5, 30, None))
        for bad in (["1","0","",""], ["","","50","50"], ["NaN","","",""],
                    ["21x","","",""], ["","","","101"], ["","","45.3",""]):
            with self.assertRaises(ValueError):
                parse_limits(bad)

    def test_boundaries(self):
        self.assertEqual(warnings(BASE, (20, 21, 40, 42)), [])
        self.assertEqual(warnings(BASE, (21, None, None, 39)),
                         ["Temperatura bassa", "Umidità alta"])
        self.assertEqual(warnings(BASE, (None, 18, 60, None)),
                         ["Temperatura alta", "Umidità bassa"])


class HistoryTests(unittest.TestCase):
    def test_storage_and_export(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite"
            export = Path(folder) / "test.csv"
            db = Archive(path)
            self.assertTrue(db.append(BASE))
            self.assertFalse(db.append(BASE))
            self.assertTrue(db.append(replace(BASE, at=520, rssi=-30)))
            self.assertFalse(db.append(replace(BASE, at=520, rssi=-30)))
            self.assertTrue(db.append(replace(BASE, at=560)))
            last = replace(BASE, at=562, celsius=22.2)
            self.assertTrue(db.append(last))
            self.assertFalse(db.append(replace(BASE, at=559)))
            self.assertTrue(db.append(replace(BASE, address="00:00:00:01:AB:CD")))
            settings = Settings("Casa", (20.5, None, None, 75))
            db.save(BASE.address, settings)
            db.close()
            db = Archive(path)
            try:
                self.assertEqual(db.last[BASE.address], last)
                self.assertEqual(len(db.last), 2)
                self.assertEqual(db.settings(BASE.address), settings)
                self.assertEqual(db.history(BASE.address, 510, 562),
                                 [(520, 20.0, 40), (562, 22.2, 40)])
                db.export(BASE.address, export)
                with export.open(encoding="utf-8-sig", newline="") as f:
                    rows = list(csv.reader(f, delimiter=";"))
                self.assertEqual(len(rows), 3)
                self.assertEqual(rows[-1][7:9], ["20,0", "22,2"])
                self.assertEqual([r[11] for r in rows[1:]],["2","2"])
                self.assertEqual(rows[-1][2:5], ["ABCD", "22,2", "40"])
            finally:
                db.close()

    def test_chart_extremes_gaps(self):
        points = [(n, 22) for n in range(500)] + [(n, 21) for n in range(800, 1400)]
        points[22] = (22, 10)
        points[26] = (26, 35)
        reduced = compact(points, 0, 1500, 4)
        self.assertEqual(reduced, sorted(set(reduced)))
        for p in (points[0], points[-1], points[22], points[26], (499, 22), (800, 21)):
            self.assertIn(p, reduced)
