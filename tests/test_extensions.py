from dataclasses import replace
from unittest import TestCase
from termometri import protocol
from termometri.history import MAX_RECORDS
from termometri.protocol import Sample
from termometri.archive import Archive
from test_history import AT, KEY

S = Sample(KEY, "TP351S", AT, 21.3, 47, 2, -63)


class AdditionalTests(TestCase):
    def test_climate(self):
        self.assertTrue(hasattr(protocol, "heat_index"))
        self.assertEqual(protocol.heat_index(22.8, 52), 22.8)
        self.assertAlmostEqual(protocol.heat_index(28.1, 44), 28.1, delta=0.2)
        self.assertGreater(protocol.heat_index(32, 75), 39)
        self.assertEqual([protocol.comfort(n) for n in (29, 50, 80)], ["Secco", "Comfort", "Umido"])

    def test_other_advertisements(self):
        for model in [
            "TP349",
            "TP357",
            "TP357S",
            "TP358",
            "TP358S",
            "TP359",
            "TP359S",
            "TP393",
            "TP397",
            "TP59",
        ]:
            item = protocol.decode(
                model + " (ABCD)", KEY, {0xD5C2: bytes.fromhex("002f222c")}, -63, AT
            )
            self.assertIsNotNone(item, model)
            self.assertEqual(item.celsius, 21.3)
            self.assertEqual(item.humidity, 47)
            self.assertEqual(
                protocol.decode(model, KEY, {0xD5C2: bytes.fromhex("002f262c")}, -63, AT).battery, 2
            )
        self.assertIsNone(
            protocol.decode("TP398", KEY, {0xD5C2: bytes.fromhex("002f222c")}, -63, AT)
        )
        self.assertIsNone(
            protocol.decode("TP351S", KEY, {0xD5C2: bytes.fromhex("002f222c")}, -63, AT)
        )

    def test_connected_pulse_has_real_time_not_invented_signal_strength(self):
        self.assertTrue(hasattr(protocol, "notification"))
        packet = protocol.notification(S, bytes.fromhex("c200000201352c"), AT + 12)
        self.assertEqual((packet.celsius, packet.humidity, packet.at), (25.8, 53, AT + 12))
        self.assertEqual(packet.rssi, "GATT")
        self.assertIsNone(protocol.notification(S, bytes.fromhex("c200000201ff2c"), AT))
        a = Archive(":memory:")
        self.addCleanup(a.close)
        a.append(S)
        a.append(packet)
        self.assertEqual(len(a.plot_rows(KEY, AT, AT + 12)), 2)

    def test_incremental_full_first_and_retries(self):
        self.assertTrue(hasattr(protocol, "history_count"))
        self.assertEqual(protocol.history_count(AT, None, None), MAX_RECORDS)
        self.assertEqual(protocol.history_count(AT, AT - 60, 15), 0)
        self.assertEqual(protocol.history_count(AT + 12, AT - 60, 15), 1)
        self.assertEqual(protocol.history_count(AT, AT - 180, None), 3)
        self.assertEqual(protocol.history_count(AT, AT - 9999999, 5), MAX_RECORDS)

    def test_hardware_alarm_protocol(self):
        from termometri import alarms

        limits = alarms.Limits(5, 34, 20, 90, False, False)
        self.assertEqual(alarms.READ.hex(), "cccc04000000046666")
        raw = bytes.fromhex("cccc04080000f401480d00145a00c46666")
        self.assertEqual(alarms.decode(raw), limits)
        cmd = alarms.encode(limits)
        self.assertEqual(cmd, bytes.fromhex("cccc03080000f401480d00145a00c36666"))
        enabled = replace(limits, low=-3.25, temp_on=True, hum_on=True)
        self.assertEqual(alarms.encode(enabled)[6:14].hex(), "bbfe480d01145a01")
        with self.assertRaises(ValueError):
            alarms.decode(raw[:-3] + b"\x00ff")
        with self.assertRaises(ValueError):
            alarms.encode(replace(limits, low=40))
