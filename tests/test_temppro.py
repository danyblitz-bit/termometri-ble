from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
import sqlite3

from termometri import protocol
from termometri.archive import Archive

MAC = "AB:CD:00:11:22:33"


class TempProModels(TestCase):
    def test_csv_bom_each_row_and_dash_not_a_measurement(self):
        from termometri.temppro import read_csv

        csv = "\ufeffEvery minute\n\ufeffDate,Time,Temperature_Fahrenheit,Relative_Humidity(%)\n\ufeff21-12-2026,1:05 PM,68,42\n\ufeff21-12-2026,13:06,-,-\n"
        rows = list(read_csv(csv, MAC, "TP371S"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].sample.celsius, 20)
        self.assertEqual(rows[0].sample.humidity, 42)

    def test_devices_advertise_c2_and_ignore_unknown(self):
        for model in (
            "TP361",
            "TP371",
            "TP371S",
            "TP3711",
            "TP57",
            "TP391",
            "TP360",
            "TP350",
            "TP351",
        ):
            sample = protocol.decode(
                model + " (2233)", MAC, {0xD5C2: bytes.fromhex("002f220a01")}, -60, 123
            )
            self.assertIsNotNone(sample, model)
            self.assertEqual((sample.celsius, sample.humidity, sample.battery), (21.3, 47, 2))
            self.assertNotIn(model, protocol.CLOCK_MODELS)
        self.assertIsNone(
            protocol.decode("TP398", MAC, {0xD5C2: bytes.fromhex("002f220a01")}, -60, 123)
        )

    def test_base_three_channels_distinct_invalid_humidity_not_saved(self):
        data = bytes.fromhex("c2d5002f220930 c2f4ff37210931 c2eeeeff220932 c2040132200933")
        rows = protocol.packets("TP391", MAC, {0xD5C2: data[2:]}, -60, 123)
        self.assertEqual([r.humidity for r in rows], [47, 55, 50])
        self.assertEqual([r.celsius for r in rows], [21.3, -1.2, 26.0])
        self.assertEqual(len(set(r.address for r in rows)), 3)
        self.assertEqual(rows[1].address, MAC + "/1")
        self.assertEqual(rows[-1].address, MAC + "/3")
        self.assertEqual(protocol.packets("TP391", MAC, {0xD5C2: data[2:-1]}, -60, 123), ())

    def test_original_zip_fields_73_75(self):
        from zipfile import ZipFile
        from termometri.temppro import read_wifi_zip

        with TemporaryDirectory() as root:
            path = Path(root) / "test.zip"
            with ZipFile(path, "w") as z:
                z.writestr(
                    "a_1800000000.csv",
                    "x|73|[2]|x|x|9P8=|1800000000000\\nx|73|[2]|x|x|yAA=|1800000060000\\n".replace(
                        "\\n", "\n"
                    ),
                )
                z.writestr(
                    "b_1800000000.csv",
                    "x|75|[2]|x|x|PQ==|1800000000000\nx|75|[1]|x|x|MQ==|1800000060000\n",
                )
            rows = list(read_wifi_zip(path, MAC, "TP361", "Prova"))
            self.assertEqual(len(rows), 1)
            self.assertEqual(
                (rows[0].sample.celsius, rows[0].sample.humidity, rows[0].sample.at),
                (-1.2, 61, 1800000000),
            )

    def test_cloud_channels_and_power_from_original(self):
        from termometri.temppro import decode_channels, cloud_battery

        self.assertEqual(
            [cloud_battery(p) for p in (0, 1, 15, 16, 69, 70, 100)], [None, 0, 0, 1, 1, 2, 2]
        )
        t = [
            ([2, 0, 0, 0, 250], b"\xf4\xff"),
            ([2, 0, 0, 0, 200], b"\xc8\x00"),
            ([3, 0, 0, 0, 300], b"\x00\x00"),
        ]
        h = [([2, 0, 0, 0, 200], bytes([47])), ([2, 0, 0, 0, 250], bytes([61]))]
        self.assertEqual(list(decode_channels(t, h)), [(200, 20, 47), (250, -1.2, 61)])
        self.assertEqual(list(decode_channels(t, h[:1])), [(200, 20, 47)])

    def test_original_sqlite_import_rejects_placeholders_and_deduplicates(self):
        from termometri.temppro import read_android, store_readings

        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.db"
            db = sqlite3.connect(source)
            db.execute("CREATE TABLE DeviceBean(mac,name,alias,productType,deviceType,boxSonIndex)")
            db.execute(
                "INSERT INTO DeviceBean VALUES (?,?,?,?,?,?)", (MAC, "TP371S", "Bagno", 2, 3, 0)
            )
            db.execute(
                "CREATE TABLE HumitureBean(mac,timeType,temperature,humidity,timeInMillis,isValid,boxSonIndex)"
            )
            for i, valid in enumerate([1, 0, 1]):
                db.execute(
                    "INSERT INTO HumitureBean VALUES (?,?,?,?,?,?,?)",
                    (MAC, 0, 18.3 + i, 55, 1800000000000 + 60000 * i, valid, 0),
                )
            db.commit()
            db.close()
            original = source.read_bytes()
            a = Archive(":memory:")
            self.addCleanup(a.close)
            records = list(read_android(source))
            self.assertEqual(len(records), 2)
            self.assertEqual(store_readings(a, records), 2)
            self.assertEqual(store_readings(a, records), 0)
            self.assertEqual(a.last[MAC].model, "TP371S")
            self.assertEqual(a.settings(MAC).alias, "Bagno")
            self.assertEqual(a.summary(MAC)[0], 2)
            self.assertEqual(a.synced_sensors(), ())
            self.assertEqual(a.notices.unread(), 0)
            self.assertEqual(source.read_bytes(), original)
