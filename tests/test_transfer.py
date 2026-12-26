from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from termometri import sync
from termometri.alarms import READ, Limits
from test_extensions import S
from test_history import AT, data
from types import SimpleNamespace


class Gatt(IsolatedAsyncioTestCase):
    async def test_reconnect_skips_discovery_only_for_the_expected_device(self):
        device = SimpleNamespace(address=S.address)
        other = SimpleNamespace(address="00:00:00:00:11:22")
        with (patch.object(sync.BleakScanner, "find_device_by_filter", return_value=None) as scan,
              patch.object(sync, "BleakClient", side_effect=OSError("interrotto")) as client):
            with self.assertRaises(OSError):
                await sync.fetch(S, lambda _: None, device=device)
            scan.assert_not_awaited()
            self.assertIs(client.call_args.args[0], device)
            with self.assertRaises(sync.SensorUnavailable):
                await sync.fetch(S, lambda _: None, device=other)
            scan.assert_awaited_once()

    async def test_updates_pulses_alarms_and_minute_count(self):
        class MockDevice:
            def __init__(self, *args, **kwargs):
                self.services = self

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            def get_service(self, svc):
                return self

            def get_characteristic(self, id):
                return SimpleNamespace(properties=["notify", "write-without-response"])

            async def start_notify(self, rx, cb):
                self.cb = cb

            async def write_gatt_char(self, tx, msg, response):
                commands.append(msg)
                self.cb(None, bytes.fromhex("c200000201352c"))
                if msg == READ:
                    self.cb(None, bytes.fromhex("cccc04080000f401480d00145a00c46666"))
                else:
                    self.cb(None, data([(211, 55)] * 3))

        commands = []
        live = []

        async def find(*a, **kw):
            return object()

        with (
            patch.object(sync, "BleakClient", MockDevice),
            patch.object(sync.BleakScanner, "find_device_by_filter", find),
            patch.object(sync, "time", return_value=AT),
        ):
            self.assertTrue(hasattr(sync, "Plan"))
            snap = await sync.fetch(
                S, lambda _: None, plan=sync.Plan(AT // 60 * 60 - 180, None), on_live=live.append
            )
            self.assertEqual(len(commands), 1)
            self.assertEqual(commands[0][13:15], b"\x03\x00")
            self.assertEqual(snap.count, 3)
            self.assertEqual(live[0].celsius, 25.8)
            self.assertEqual(live[0].humidity, 53)
            self.assertIsNone(await sync.fetch(S, print, plan=sync.Plan(AT // 60 * 60, None)))
            self.assertEqual(len(commands), 1)
            from dataclasses import replace

            with self.assertRaises(ValueError):
                await sync.device_limits(S, print)
            self.assertNotIn(READ, commands)
            buzzer = replace(S, model="TP359S")
            limits = await sync.device_limits(buzzer, print)
            self.assertEqual(limits, Limits(5, 34, 20, 90, False, False))
            self.assertEqual(commands[-1], READ)
            await sync.device_limits(buzzer, print, desired=limits, expected=limits)
            self.assertEqual(commands[-2][2], 3)
            self.assertEqual(commands[-1], READ)

    async def test_write_only_after_matching_read_and_verify_after(self):
        from termometri import alarms

        self.assertTrue(hasattr(alarms, "apply"))
        from dataclasses import replace

        limits = Limits(5, 34, 20, 90, False, False)
        changed = replace(limits, wet=70)
        written = []

        async def write(msg):
            written.append(msg)

        async def read():
            return limits

        with self.assertRaises(ValueError):
            await alarms.apply(read, write, expected=changed, desired=limits)
        self.assertEqual(written, [])
        with self.assertRaises(ValueError):
            await alarms.apply(read, write, expected=limits, desired=changed)
        self.assertEqual(len(written), 1)
