"""Validità temporale dei secondi osservati, separata per indirizzo fisico."""

from bisect import bisect_right
from datetime import datetime
import json

from .backups import backup_database
from .storage import combine, events

END = 2**63 - 1


def first_minute(second, edges):
    """Minuto del primo avanzamento verificato, anche quando si passa da 59 a 00."""
    low, high = edges[0]
    middle = (low + high) / 2
    return int((middle - second + 30) // 60) * 60


class Timeline:
    """Ogni controllo vale dal proprio primo avanzamento fino a quello successivo."""

    def __init__(self, db, key):
        self.starts = []
        self.seconds = []
        for second, encoded, effective in db.execute(
            'SELECT c.second,c.edges,b.first_new FROM update_checks c LEFT JOIN clock_boundaries b '
            'ON b.address=c.address AND b.verified=c.at WHERE c.address=? ORDER BY c.at',(key,)
        ):
            start = effective or first_minute(second, json.loads(encoded))
            if self.starts and start <= self.starts[-1]:
                raise ValueError("Verifiche fuori ordine. Orari precedenti conservati.")
            self.starts.append(start)
            self.seconds.append(second)

    @property
    def first(self):
        return self.starts[0] if self.starts else END

    def second(self, minute):
        i = bisect_right(self.starts, minute) - 1
        return self.seconds[i] if i >= 0 else None


def verified_ranges(db, periods):
    """Intersezione con i periodi della stanza per grafici e CSV."""
    result = []
    for p in periods:
        clock = Timeline(db, p.address)
        for i, start in enumerate(clock.starts):
            end = clock.starts[i + 1] if i + 1 < len(clock.starts) else END
            lo, hi = max(start, p.start), min(end, p.end)
            if lo < hi:
                # Conferme identiche consecutive formano una sola fascia nella vista.
                if (
                    result
                    and result[-1][0] == p.address
                    and result[-1][2:] == (lo, clock.seconds[i])
                ):
                    lo = result.pop()[1]
                result.append((p.address, lo, hi, clock.seconds[i]))
    return result


def verified_index(db, periods):
    ranges = verified_ranges(db, periods)
    starts = [r[1] for r in ranges]

    def contains(at):
        i = bisect_right(starts, at) - 1
        return i >= 0 and at < ranges[i][2]

    return contains


def apply(db, key, since):
    """Corregge solo i campioni in memoria dal confine in poi, nella transazione corrente."""
    clock = Timeline(db, key)
    if since == END:
        return
    # Ferma le finestre statistiche già archiviate senza ricalcolare i minuti precedenti.
    db.execute("DELETE FROM timing_windows WHERE address=? AND first>=?", (key, clock.first))
    db.execute(
        "UPDATE timing_windows SET last=? WHERE address=? AND last>=?",
        (clock.first - 60, key, clock.first),
    )
    updates = []
    for minute, *row in db.execute(
        "SELECT minute,at,celsius,humidity,battery,rssi,changes FROM measurements "
        "WHERE address=? AND minute>=? AND (rssi IS NULL OR changes IS NOT NULL)",
        (key, since),
    ):
        obs = events(row)
        at = minute + clock.second(minute)
        if not any(p[4] is None and p[0] != at for p in obs):
            continue
        revised = [(at, *p[1:]) if p[4] is None else p for p in obs]
        record = combine(key, minute, revised)
        updates.append((record[2], record[7], key, minute))
    db.executemany("UPDATE measurements SET at=?,changes=? WHERE address=? AND minute=?", updates)


def record_check(db, check):
    """Registra e applica insieme la verifica. La transazione appartiene al chiamante."""
    if not check.edges or not 0 <= check.second <= 59:
        raise ValueError("Verifica incompleta")
    since = first_minute(check.second, check.edges)
    if since + check.second > check.at:
        raise ValueError("Verifica futura")
    saved = db.execute(
        "INSERT OR IGNORE INTO update_checks VALUES (?,?,?,?,?)",
        (check.address, check.at, check.second, json.dumps(check.edges), check.requests),
    )
    if saved.rowcount:
        latest = db.execute(
            "SELECT max(at) FROM update_checks WHERE address=?", (check.address,)
        ).fetchone()[0]
        if check.at != latest:
            raise ValueError("Il controllo è precedente a quello già in uso.")
        apply(db, check.address, Timeline(db,check.address).starts[-1])


def initialize_verified(db, path):
    if db.execute("PRAGMA user_version").fetchone()[0] >= 4:
        return
    devices = list(db.execute("SELECT DISTINCT address FROM update_checks"))
    if devices and path:
        backup = path.parent / "Backup" / "prima-secondi-verificati.sqlite3"
        if backup.exists():
            backup = backup.with_name(
                f"prima-secondi-verificati-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3"
            )
        backup_database(path, backup)
    with db:
        db.execute("BEGIN IMMEDIATE")
        for (key,) in devices:
            apply(db, key, Timeline(db, key).first)
        db.execute("PRAGMA user_version=4")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Errore di integrità. Modifica annullata.")
