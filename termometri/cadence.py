"""Misura l'istante di disponibilità dello storico per ogni termometro."""

from dataclasses import dataclass
import json
from statistics import median

from .history import Snapshot, advance
from .verified import record_check

PERIOD = 12 * 3600
RETRY = 3600
WINDOW = 40
DURATION = 246
MIN_EDGES = 3


@dataclass(frozen=True)
class Check:
    address: str
    at: int
    second: int
    edges: tuple[tuple[float, float], ...]
    requests: int


def difference(previous, current):
    """Spostamento fra secondi di prima visibilità, anche al cambio di minuto."""
    return (current.second - previous.second + 30) % 60 - 30


def comparable(old, new):
    # Niente accodamento di richieste né salti del clock fra due interrogazioni.
    return 0.75 <= new[0] - old[0] <= 1.25 and old[1] <= new[0] and new[1] - old[0] <= 1.8


def edge_count(samples):
    return sum(comparable(a, b) and advance(a[2], b[2]) for a, b in zip(samples, samples[1:]))


def analyze(before: Snapshot, samples, after: Snapshot):
    """Conferma ogni finestra breve contro le due letture complete.

    Se una memoria circolare è piena può rimanere lunga uguale. Per riconoscere
    lo scorrimento serve una posizione univoca, anche a valori invariati.
    """
    if (
        not samples
        or before.address != after.address
        or before.count < WINDOW
        or after.count < before.count
    ):
        return None
    elapsed = after.requested_at - before.requested_at
    if not 0 < elapsed <= 15 * 60:
        return None
    start = before.frame[7:-3]
    end = after.frame[7:-3]
    candidates = []
    for n in range(after.count - before.count, elapsed // 60 + 3):
        part = end[n * 3 :]
        if len(part) >= WINDOW * 3 and part == start[: len(part)]:
            candidates.append(n)
    if len(candidates) != 1:
        return None
    delta = candidates[0]
    if delta < MIN_EDGES:
        return None
    lookup = {}
    for i in range(delta + 1):
        block = end[3 * i : 3 * (i + WINDOW)]
        lookup[block] = i if block not in lookup else None
    edges = []
    previous = None
    last_index = None
    detected = []
    for sample in samples:
        sent, received, frame = sample
        if (
            frame.address != before.address
            or frame.count != WINDOW
            or not before.requested_at <= sent <= received < after.requested_at + 1
            or int(sent) != frame.requested_at
        ):
            return None
        index = lookup.get(frame.frame[7:-3])
        if index is None:
            return None
        if previous is not None:
            if sent <= previous[1]:
                return None
            if index != last_index:
                if index != last_index - 1 or not advance(previous[2], frame):
                    return None
                if comparable(previous, sample):
                    edges.append((previous[0], received))
                    detected.append(int(sent))
        previous = sample
        last_index = index
    if len(edges) < MIN_EDGES:
        return None
    if any(not 58 <= b - a <= 62 for a, b in zip(detected, detected[1:])):
        return None
    # Riporta le osservazioni sullo stesso minuto per trattare insieme 59 e 00.
    relative = [(t - detected[0] + 30) % 60 - 30 for t in detected]
    if max(relative) - min(relative) > 1:
        return None
    second = (detected[0] + round(median(relative))) % 60
    return Check(before.address, after.requested_at, second, tuple(edges), len(samples))


class CheckLog:
    """Pianificazione persistente per indirizzo. I fallimenti non sovrascrivono le prove."""

    def __init__(self, db):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS update_checks (
            address TEXT NOT NULL REFERENCES devices(address), at INTEGER NOT NULL,
            second INTEGER NOT NULL CHECK(second BETWEEN 0 AND 59),
            edges TEXT NOT NULL, requests INTEGER NOT NULL,
            PRIMARY KEY(address,at)) WITHOUT ROWID""")
        db.execute("""CREATE TABLE IF NOT EXISTS check_attempts (
            address TEXT PRIMARY KEY REFERENCES devices(address), at INTEGER NOT NULL
            ) WITHOUT ROWID""")

    def due(self, key, now, *, after_clock=0):
        last, attempt = self.db.execute(
            "SELECT (SELECT max(at) FROM update_checks WHERE address=?1),"
            "(SELECT at FROM check_attempts WHERE address=?1)",
            (key,),
        ).fetchone()
        return (last is None or last < after_clock or now >= last + PERIOD) and (
            attempt is None or attempt < after_clock or now >= attempt + RETRY
        )

    def attempt(self, key, now):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO check_attempts VALUES (?,?)", (key, int(now)))

    def record(self, check):
        with self.db:
            record_check(self.db,check)

    def recent(self, key, limit=2):
        return [
            Check(key, at, second, tuple(tuple(pair) for pair in json.loads(edges)), requests)
            for at, second, edges, requests in self.db.execute(
                "SELECT at,second,edges,requests FROM update_checks "
                "WHERE address=? ORDER BY at DESC LIMIT ?",
                (key, limit),
            )
        ]


def bounds(check):
    """Fascia prudente rispetto al secondo della prima interrogazione aggiornata."""
    values = [(t - check.second + 30) % 60 - 30 for edge in check.edges for t in edge]
    return min(values), max(values)


def comparison(recent):
    if not recent:
        return "Primo controllo diretto in attesa"
    current = recent[0]
    message = f"Storico visibile al secondo {current.second:02d}"
    if len(recent) == 1:
        return message + " · prima verifica"
    previous = recent[1]
    shift = difference(previous, current)
    old_lo, old_hi = bounds(previous)
    new_lo, new_hi = bounds(current)
    if new_lo + shift <= old_hi and new_hi + shift >= old_lo:
        return message + " · compatibile con il controllo precedente"
    return message + f" · variazione {shift:+d} s rispetto al controllo precedente"
