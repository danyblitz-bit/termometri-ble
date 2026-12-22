"""Stime degli orari per dispositivo, mezza giornata locale e tratto osservato."""

from bisect import bisect_right
from datetime import datetime, timedelta

from .backups import backup_database
from .storage import events, combine
from .timing import fit_clock


SCHEMA = """CREATE TABLE timing_windows(
    address TEXT NOT NULL REFERENCES devices(address),
    block INTEGER NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL,
    second INTEGER CHECK(second IS NULL OR second BETWEEN 0 AND 59),
    matched INTEGER NOT NULL, checked INTEGER NOT NULL, changed INTEGER NOT NULL,
    PRIMARY KEY(address,block,first)
) WITHOUT ROWID"""


def bounds(at):
    """Confini civili locali. Un cambio dell'ora può modificare la durata reale."""
    local = datetime.fromtimestamp(at)
    start = local.replace(
        hour=0 if local.hour < 12 else 12, minute=0, second=0, microsecond=0, fold=0
    )
    try:
        lower = int(start.timestamp())
        upper = int((start + timedelta(hours=12)).timestamp())
    except OSError:
        # Windows può rifiutare i confini locali vicini all'epoca Unix.
        if not 0 <= at < 2 * 86400:
            raise
        lower = at - int((local - start).total_seconds())
        upper = lower + 12 * 3600
    return max(0, lower), upper


def blocks(start, end):
    while start <= end:
        first, stop = bounds(start)
        yield first, stop
        start = stop


def runs(rows):
    """Non propagare il secondo oltre una lacuna nelle osservazioni comuni."""
    first = previous = None
    for m, obs in rows.items():
        direct = any(p[4] is not None for p in obs)
        memory = sum(p[4] is None for p in obs)
        if not direct or memory != 1:
            continue
        if previous is not None and m - previous > 180:
            yield first, previous
            first = None
        if first is None:
            first = m
        previous = m
    if first is not None:
        yield first, previous


def local_fit(rows, first, last):
    points = []
    live = []
    for m in range(last, first - 1, -60):
        saved = []
        for t, c, h, _, signal in rows.get(m, ()):
            if signal is None:
                saved.append((round(c * 10), h))
            else:
                live.append((t, round(c * 10), h))
        points.append(saved[0] if len(saved) == 1 else (0, 255))
    # Il minuto è già identificato dalla sequenza. Il secondo 59 è solo
    # l'origine numerica per provare le posizioni all'interno di quel minuto.
    return fit_clock(last + 59, points, sorted(live), within_minute=True)


def rebuild_block(db, key, block, stop, requested):
    """Scrive solo orari stimati. L'importazione possiede la transazione."""
    rows = {}
    for m, *row in db.execute(
        "SELECT minute,at,celsius,humidity,battery,rssi,changes FROM measurements "
        "WHERE address=? AND minute>=? AND minute<? ORDER BY minute",
        (key, block, stop),
    ):
        rows[m] = events(row)
    db.execute("DELETE FROM timing_windows WHERE address=? AND block=?", (key, block))
    if not rows:
        return
    phases = {}
    for first, last in runs(rows):
        fit = local_fit(rows, first, last)
        phase = 59 + fit.offset if fit.accepted and -59 <= fit.offset <= 0 else None
        if phase is not None and last + phase > requested:
            last = min(last, ((requested - phase) // 60) * 60)
            if first > last:
                continue
        db.execute(
            "INSERT INTO timing_windows VALUES (?,?,?,?,?,?,?,?)",
            (key, block, first, last, phase, fit.matches, fit.validation, fit.changed),
        )
        if phase is not None:
            phases.update((m, phase) for m in range(first, last + 1, 60))
    updates = []
    for minute, obs in rows.items():
        # Senza riscontri il dato storico conserva la risoluzione di un minuto.
        at = minute + phases.get(minute, 0)
        if not any(p[4] is None and p[0] != at for p in obs):
            continue
        revised = [(at, *p[1:]) if p[4] is None else p for p in obs]
        record = combine(key, minute, revised)
        updates.append((record[2], record[7], key, minute))
    db.executemany("UPDATE measurements SET at=?,changes=? WHERE address=? AND minute=?", updates)


def initialize_windows(db, path):
    """Ricalcolo unico per i vecchi archivi, anche oltre la memoria del termometro."""
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='timing_windows'"
    ).fetchone():
        return
    has_rows = db.execute("SELECT 1 FROM measurements LIMIT 1").fetchone()
    if has_rows and path:
        backup = path.parent / "Backup" / "prima-intervalli.sqlite3"
        if backup.exists():
            backup = backup.with_name(f"prima-intervalli-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3")
        backup_database(path, backup)
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(SCHEMA)
        for key, start, end in db.execute(
            "SELECT address,min(minute),max(minute) FROM measurements GROUP BY address"
        ).fetchall():
            sync = db.execute(
                "SELECT requested_at FROM sync_state WHERE address=?", (key,)
            ).fetchone()
            requested = sync[0] if sync else end + 59
            for lo, hi in blocks(start, end):
                rebuild_block(db, key, lo, hi, requested)
        db.execute("PRAGMA user_version=3")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Verifica del registro fallita. Ricalcolo annullato.")


def calibrated_minutes(db, periods, start, end):
    """Indice degli intervalli, senza materializzare ogni minuto di più anni."""
    starts, ends = [], []
    for p in periods:
        lo = max(p.start, start // 60 * 60)
        hi = min(p.end - 1, end)
        if lo > hi:
            continue
        for first, last in db.execute(
            "SELECT first,last FROM timing_windows WHERE address=? "
            "AND second IS NOT NULL AND first<=? AND last>=? ORDER BY first",
            (p.address, hi, lo),
        ):
            starts.append(max(first, lo))
            ends.append(min(last + 59, hi))

    def contains(at):
        i = bisect_right(starts, at) - 1
        return i >= 0 and at <= ends[i]

    return contains


def describe_windows(db, periods):
    result = []
    for p in periods:
        rows = db.execute(
            "SELECT first,last,second,matched,checked,changed FROM timing_windows "
            "WHERE address=? AND first<? AND last>=? ORDER BY first",
            (p.address, p.end, p.start),
        )
        for first, last, phase, good, n, changed in rows:
            result.append(
                (p.address, max(first, p.start), min(last, p.end - 60), phase, good, n, changed)
            )
    return list(reversed(result))
