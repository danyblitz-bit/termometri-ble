"""Verifica solo lo stato locale del servizio Ora di Windows."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess
import time


class WaitForWindows(ValueError):
    """L’invio resta in coda finché il servizio non torna affidabile."""


@dataclass(frozen=True)
class Outcome:
    wall: datetime
    reply: bool
    limits: str


def command(value, clock24=True):
    return bytes(
        [
            0xA5,
            value.year - 2000,
            value.month,
            value.day,
            value.hour,
            value.minute,
            value.second,
            value.isoweekday(),
            int(clock24),
            0x5A,
        ]
    )


def parse(text):
    def field(labels):
        m = re.search(r"^(?:" + labels + r"):\s*([+-]?\d+(?:[.,]\d+)?)", text, re.M | re.I)
        if not m:
            raise ValueError("Stato dell’orologio Windows non disponibile.")
        return float(m[1].replace(",", "."))

    leap = field("Indicatore di secondo intercalare|Leap Indicator")
    stratum = field("Strato|Stratum")
    phase = field("Differenza fase|Phase Offset")
    error = field("Ultimo errore di sincronizzazione|Last Sync Error")
    age = field(
        "Tempo trascorso dall.ultima sincronizzazione riuscita|Time since Last Good Sync Time"
    )
    if leap not in (0, 1, 2) or not 1 <= stratum <= 15 or error != 0 or not 0 <= age <= 2400:
        raise ValueError("In attesa di una sincronizzazione Windows recente.")
    if abs(phase) > 0.25:
        raise ValueError(f"Ora di Windows in correzione ({phase:+.3f} s).")
    return phase


def require_accurate():
    exe = Path(os.environ["SystemRoot"]) / "System32" / "w32tm.exe"
    res = subprocess.run(
        [str(exe), "/query", "/status", "/verbose"],
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=8,
    )
    if res.returncode:
        raise ValueError("Il servizio Ora di Windows non risulta sincronizzato.")
    return parse(res.stdout.decode("oem", errors="replace"))


async def check():
    try:
        await asyncio.to_thread(require_accurate)
    except ValueError as exc:
        raise WaitForWindows(str(exc)) from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WaitForWindows("Servizio Ora di Windows non disponibile.") from exc


async def transmit(send, queue, before_send=None):
    await check()
    offset = time.time() - time.monotonic()
    # Usa il secondo appena iniziato per ridurre la quantizzazione del protocollo.
    await asyncio.sleep(1.015 - time.time() % 1)
    if abs(time.time() - time.monotonic() - offset) > 0.1 or time.time() % 1 > 0.25:
        raise WaitForWindows("Orologio cambiato, nuovo controllo in attesa.")
    if before_send:
        before_send()
    wall = datetime.now()
    await send(command(wall))
    try:
        async with asyncio.timeout(5):
            while True:
                received, message = await queue.get()
                if (
                    received >= wall.timestamp()
                    and message[:1] == b"\xa5"
                    and len(message) >= 4
                    and message[-1] == 0x5A
                ):
                    return Outcome(wall, True, "")
    except TimeoutError:
        return Outcome(wall, False, "")
