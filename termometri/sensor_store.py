"""Integra le osservazioni mancanti nel registro senza scadenza."""

from dataclasses import dataclass
from hashlib import sha256
from .history import BadFrame, Snapshot
from .storage import events, combine
from .intervals import bounds, rebuild_block
from .timing import fit_clock
from .verified import Timeline, record_check
from . import clock_boundary


@dataclass(frozen=True)
class Report:
    new: int
    repeated: int
    missing: int
    conflicts: int


def signature(data):
    # Impronta di un'ora per allineare trasferimenti consecutivi, anche a memoria piena.
    return sha256(data[:180]).digest()


def aligned_anchor(db, snapshot, previous, estimate_at, *, allow_shift=True):
    now = snapshot.requested_at
    minute = estimate_at // 60 * 60
    if not previous:
        return minute
    old_at, anchor, count, sig = previous
    size = 3 * min(60, count)
    current = snapshot.frame[7:-3]
    elapsed = (now - old_at) // 60
    if size < 36 or elapsed < 0:
        return minute
    matches = []
    for ahead in range(max(0, elapsed - 2), elapsed + 4):
        part = current[ahead * 3 : ahead * 3 + size]
        if len(part) == size and part != part[:3] * (size // 3) and signature(part) == sig:
            matches.append(ahead)
    if len(matches) != 1:
        return minute
    ahead = matches[0]
    estimate = anchor + 60 * ahead
    if allow_shift and estimate > now and snapshot.count == count + ahead:
        # Correggi un arrotondamento solo se la sequenza precedente è tutta
        # stimata, identica, e il minuto di destinazione non è occupato.
        start = anchor - (count - 1) * 60
        prior = db.execute(
            "SELECT celsius,humidity,rssi,changes FROM measurements "
            "WHERE address=? AND minute BETWEEN ? AND ? ORDER BY minute DESC",
            (snapshot.address, start - 60, anchor),
        ).fetchall()
        if (
            len(prior) == count
            and all(rssi is None and extra is None for _, _, rssi, extra in prior)
            and [(round(c * 10), h) for c, h, _, _ in prior] == list(snapshot.records())[ahead:]
            and not db.execute(
                "SELECT 1 FROM measurements WHERE address=? AND minute=?",
                (snapshot.address, start - 60),
            ).fetchone()
        ):
            # Spazio temporaneo interno alla transazione, senza sovrascrivere altre righe.
            db.execute(
                "UPDATE measurements SET minute=-minute,at=-minute "
                "WHERE address=? AND minute BETWEEN ? AND ?",
                (snapshot.address, start, anchor),
            )
            db.execute(
                "UPDATE measurements SET minute=-minute-60,at=-minute-60 "
                "WHERE address=? AND minute BETWEEN ? AND ?",
                (snapshot.address, -anchor, -start),
            )
            return minute
    return estimate


def historical_fallback(db, key, requested, points):
    """Solo per richieste anteriori al primo controllo diretto del dispositivo."""
    block_start, _ = bounds(requested)
    recent = db.execute(
        "SELECT at,celsius,humidity,battery,rssi,changes FROM measurements "
        "WHERE address=? AND minute BETWEEN ? AND ? AND rssi IS NOT NULL ORDER BY minute",
        (key, block_start, requested),
    )
    observed = sorted(
        (t, round(c * 10), h)
        for row in recent
        for t, c, h, _, signal in events(row)
        if signal is not None and t <= requested
    )
    tail_count = 1 + (requested - block_start) // 60
    fit = fit_clock(requested, points[:tail_count], observed)
    return requested + fit.offset if fit.accepted and fit.offset > -60 else requested


def store(db, snapshot: Snapshot, *, check=None, clock_set_at=None) -> Report:
    key = snapshot.address
    digest = sha256(snapshot.frame).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM devices WHERE address=?", (key,)).fetchone():
            raise BadFrame("Il sensore non ha ancora una lettura locale")
        if (
            clock_set_at
            and check is None
            and not db.execute(
                "SELECT 1 FROM update_checks WHERE address=? AND at>=?", (key, clock_set_at)
            ).fetchone()
            and db.execute("SELECT 1 FROM sync_state WHERE address=?", (key,)).fetchone()
        ):
            raise BadFrame(
                "Ora appena inviata. Attendo la verifica del nuovo secondo di registrazione."
            )
        if check is not None:
            if check.address != key or check.at != snapshot.requested_at:
                raise BadFrame("La verifica non appartiene a questo trasferimento")
            clock_boundary.confirm(db, snapshot, check, clock_set_at)
            record_check(db, check)
        last = db.execute(
            "SELECT requested_at,anchor,count,signature,digest,missing,conflicts "
            "FROM sync_state WHERE address=?",
            (key,),
        ).fetchone()
        if last and last[0] == snapshot.requested_at and last[4] == digest:
            return Report(0, last[2] - last[5] - last[6], last[5], last[6])
        requested = snapshot.requested_at
        points = list(snapshot.records())
        clock = Timeline(db, key)
        second = clock.second(requested)
        if second is None:
            fallback = historical_fallback(db, key, requested, points)
        else:
            # Se il minuto non è ancora scattato nel sensore, l'ultima
            # registrazione disponibile è quella del minuto precedente.
            fallback = requested if requested % 60 >= second else requested - 60
        # Un riscontro diretto fissa la testa. Una vecchia firma non può
        # spostare la richiesta in avanti o indietro oltre il cambio dell'ora.
        anchor = (
            fallback // 60 * 60
            if second is not None
            else aligned_anchor(
                db, snapshot, last[:4] if last else None, fallback, allow_shift=not clock.starts
            )
        )
        skip = clock_boundary.gaps(db, key)
        first = anchor - 60 * (snapshot.count + len(skip))
        existing = {
            row[0]: row[1:]
            for row in db.execute(
                "SELECT minute,at,celsius,humidity,battery,rssi,changes FROM measurements "
                "WHERE address=? AND minute BETWEEN ? AND ?",
                (key, first, anchor),
            )
        }
        # Dopo il primo riscontro gli orari dei periodi già coperti sono
        # definitivi. I recuperi tardivi usano la stessa stima se disponibile.
        frozen = {}
        if clock.starts:
            for block, first, last_min, phase in db.execute(
                "SELECT block,first,last,second FROM timing_windows "
                "WHERE address=? AND last>=? AND first<?",
                (key, bounds(max(0, first))[0], clock.first),
            ):
                frozen.setdefault(block, []).append((first, last_min, phase))
        new = []
        added = 0
        missing = conflicts = repeated = 0
        for at, (tenths, h) in zip(clock_boundary.minutes(anchor, len(points), skip), points):
            if h == 255:
                missing += 1
            elif not -500 <= tenths <= 700 or h > 100:
                raise BadFrame("Misura non valida. Importazione annullata.")
            else:
                rows = events(existing[at]) if at in existing else []
                same = any(p[4] is None and p[1:3] == (tenths / 10, h) for p in rows)
                if same:
                    repeated += 1
                    continue
                second_at = clock.second(at)
                if second_at is None and frozen:
                    windows = frozen.get(bounds(at)[0], ())
                    second_at = next((s for lo, hi, s in windows if lo <= at <= hi), None)
                timestamp = at + (second_at or 0)
                if timestamp > requested:
                    raise BadFrame("Orario incoerente con il registro. Riprova tra un minuto.")
                reading = (timestamp, tenths / 10, h, None, None)
                if any(p[4] is None for p in rows):
                    conflicts += 1
                else:
                    # Anche una variazione in un minuto esistente è una nuova misura.
                    added += 1
                rows.append(reading)
                new.append(combine(key, at, rows))
        db.executemany("INSERT OR REPLACE INTO measurements VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", new)
        # Un nuovo scaricamento non ricalibra gli intervalli invariati.
        for start, stop in sorted({bounds(row[1]) for row in new if row[1] < clock.first}):
            if start not in frozen:
                rebuild_block(db, key, start, min(stop, clock.first), requested)
        if not last or last[0] <= snapshot.requested_at:
            db.execute(
                "INSERT OR REPLACE INTO sync_state VALUES (?,?,?,?,?,?,?,?)",
                (
                    key,
                    snapshot.requested_at,
                    anchor,
                    digest,
                    snapshot.count,
                    missing,
                    conflicts,
                    signature(snapshot.frame[7:-3]),
                ),
            )
    return Report(added, repeated, missing, conflicts)
