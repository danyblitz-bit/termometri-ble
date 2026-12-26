"""Lettura GATT automatica e manuale, indipendente dallo scanner degli annunci."""

import asyncio
import logging
from threading import Event, Thread
from time import time, monotonic
from dataclasses import dataclass
from contextlib import asynccontextmanager

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

from .history import BadFrame, Snapshot, Transfer, request, MAX_RECORDS
from .cadence import Check, WINDOW, DURATION, MIN_EDGES, analyze, edge_count
from .radio import receive
from . import alarms, clock_sync
from .protocol import notification, history_count, HISTORY_MODELS, CLOCK_MODELS, BUZZER_MODELS

SERVICE = "00010203-0405-0607-0809-0a0b0c0d1910"
NOTIFY = SERVICE[:-4] + "2b10"
WRITE = SERVICE[:-4] + "2b11"
SEARCH_SECONDS = 50
CONNECT_SECONDS = 25
TRANSFER_SECONDS = 90


class SensorUnavailable(Exception):
    """Connessione assente o interrotta. Un nuovo annuncio consente il recupero."""


@dataclass(frozen=True)
class Measurement:
    snapshot: Snapshot
    check: Check | None


async def measure(read, progress, *, pace=True):
    """Un'unica connessione e una sola richiesta in corso alla volta."""
    progress("Lettura di riferimento…")
    _, _, before = await read(MAX_RECORDS)
    if (
        before.count < WINDOW
        or len(set(before.frame[i : i + 3] for i in range(7, 7 + WINDOW * 3, 3))) == 1
    ):
        return Measurement(before, None)
    samples = []
    base = monotonic() + ((0.22 - time()) % 1)
    clock = time() - monotonic()
    count = 0
    for i in range(DURATION):
        if pace:
            wait = base + i - monotonic()
            if wait < -0.45:
                continue
            await asyncio.sleep(max(0, wait))
            if abs(time() - monotonic() - clock) > 0.2:
                raise BadFrame("Orologio del PC cambiato durante il controllo.")
        sample = await read(WINDOW)
        if sample[2].count != WINDOW:
            raise BadFrame("Finestra storica incompleta.")
        samples.append(sample)
        if len(samples) > 1:
            count += edge_count(samples[-2:])
        progress(f"Controllo orario · {count}/{MIN_EDGES} aggiornamenti · {i + 1} s")
        if count >= MIN_EDGES:
            break
    progress("Verifica dello storico…")
    _, _, after = await read(MAX_RECORDS)
    return Measurement(after, analyze(before, samples, after))


@dataclass(frozen=True)
class Plan:
    anchor: int | None
    second: int | None

    def count(self):
        return history_count(int(time()), self.anchor, self.second)


@asynccontextmanager
async def connection(sample, progress, on_live=None, *, device=None):
    if sample.model not in HISTORY_MODELS:
        raise BadFrame("Questo modello offre solo letture in diretta.")

    def matches(device, adv):
        if device.address.upper() != sample.address:
            return False
        current = receive(device, adv)
        return current is not None and current.model == sample.model

    if device is None or device.address.upper() != sample.address:
        progress("Ricerca del sensore…")
        device = await BleakScanner.find_device_by_filter(matches, timeout=SEARCH_SECONDS)
    if device is None:
        raise SensorUnavailable("Nessun segnale Bluetooth.")
    progress("Connessione…")
    async with BleakClient(device, timeout=CONNECT_SECONDS) as client:
        service = client.services.get_service(SERVICE)
        rx = service.get_characteristic(NOTIFY) if service else None
        tx = service.get_characteristic(WRITE) if service else None
        if (
            not rx
            or not tx
            or "notify" not in rx.properties
            or ("write-without-response" not in tx.properties)
        ):
            raise BadFrame("Servizio storico non compatibile")
        queue = asyncio.Queue()

        def notified(_, payload):
            now = time()
            msg = bytes(payload)
            if len(msg) == 7 and msg.startswith(b"\xc2\x00\x00"):
                pulse = notification(sample, msg, now)
                if pulse and on_live:
                    on_live(pulse)
            else:
                queue.put_nowait((now, msg))

        await client.start_notify(rx, notified)

        async def send(cmd):
            await client.write_gatt_char(tx, cmd, response=False)

        yield send, queue


async def set_clock(sample, progress, on_live=None, before_send=None):
    if sample.model not in CLOCK_MODELS:
        raise BadFrame("Orologio non disponibile per questo modello.")
    await clock_sync.check()
    async with connection(sample, progress, on_live) as (send, queue):
        progress("Verifica dell’ora di Windows…")
        return await clock_sync.transmit(send, queue, before_send)


async def read_limits(send, queue):
    sent = time()
    await send(alarms.READ)
    try:
        async with asyncio.timeout(6):
            while True:
                when, msg = await queue.get()
                if when >= sent and msg.startswith(b"\xcc\xcc\x04"):
                    return alarms.decode(msg)
    except TimeoutError:
        raise BadFrame(
            "Il termometro non ha restituito le soglie. Verifica il modello e il firmware."
        ) from None


async def device_limits(sample, progress, *, desired=None, expected=None, on_live=None):
    if sample.model not in BUZZER_MODELS:
        raise BadFrame("Avvisi sul dispositivo non disponibili per questo modello.")
    async with connection(sample, progress, on_live) as (send, queue):

        async def read():
            progress("Lettura soglie…")
            return await read_limits(send, queue)

        if desired is None:
            return await read()
        return await alarms.apply(read, send, expected=expected, desired=desired)


async def fetch(sample, progress, *, check=False, plan=None, on_live=None, device=None):
    if not check and plan and not plan.count():
        return None
    async with connection(sample, progress, on_live, device=device) as (send, queue):

        async def read(n):
            transfer = Transfer()
            shown = -1
            sent = time()
            await send(request(int(sent), n))
            async with asyncio.timeout(4 if check and n == WINDOW else TRANSFER_SECONDS):
                while True:
                    received, msg = await asyncio.wait_for(queue.get(), 12)
                    if received < sent:
                        continue
                    if transfer.push(msg):
                        frame = Snapshot(sample.address, int(sent), bytes(transfer.data))
                        return sent, received, frame
                    if transfer.expected and not check:
                        percent = 100 * len(transfer.data) // transfer.expected
                        if percent != shown:
                            progress(f"Download {percent} %")
                            shown = percent

        if check:
            return await measure(read, progress)
        amount = plan.count() if plan else MAX_RECORDS
        if not amount:
            return None
        progress(f"Richiesta di {amount} campioni")
        snap = (await read(amount))[2]
        if snap.count > amount:
            raise BadFrame("Il numero di campioni supera la richiesta.")
        return snap


class Download(Thread):
    def __init__(
        self,
        sample,
        progress,
        done,
        *,
        check=False,
        plan=None,
        on_live=None,
        limits=None,
        clock=False,
        before_send=None,
        device=None,
    ):
        super().__init__(name="Storico BLE", daemon=True)
        self.sample, self.progress, self.done = sample, progress, done
        self.check = check
        self.clock = clock
        self.before_send = before_send
        self.device = device
        self.plan, self.on_live, self.limits = plan, on_live, limits
        self.cancelled = Event()

    async def run_until_stopped(self):
        # Copre anche l'attivazione delle notifiche e l'invio della richiesta.
        extra = DURATION + TRANSFER_SECONDS if self.check else 0
        async with asyncio.timeout(
            SEARCH_SECONDS + CONNECT_SECONDS + TRANSFER_SECONDS + extra + 15
        ):
            if self.clock:
                work = set_clock(self.sample, self.progress, self.on_live, self.before_send)
            elif self.limits is not None:
                work = device_limits(
                    self.sample, self.progress, on_live=self.on_live, **self.limits
                )
            else:
                work = fetch(
                    self.sample,
                    self.progress,
                    check=self.check,
                    plan=self.plan,
                    device=self.device,
                    on_live=self.on_live,
                )
            task = asyncio.create_task(work)
            try:
                while not task.done():
                    if self.cancelled.is_set():
                        task.cancel()
                        break
                    await asyncio.wait([task], timeout=0.25)
                return await task
            finally:
                if not task.done():
                    task.cancel()

    def run(self):
        result = None
        error = ""
        try:
            result = asyncio.run(self.run_until_stopped())
        except asyncio.CancelledError:
            return
        except (SensorUnavailable, clock_sync.WaitForWindows) as exc:
            error = exc
        except BadFrame as exc:
            error = str(exc)
        except (BleakError, OSError, TimeoutError):
            error = SensorUnavailable("Trasferimento Bluetooth interrotto.")
        except Exception:
            logging.exception("Lettura storico")
            error = "Download non riuscito. Consulta app.log."
        if not self.cancelled.is_set():
            self.done(result, error)

    def close(self):
        self.cancelled.set()
        self.join(timeout=5)
