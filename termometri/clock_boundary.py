"""Separazione tra posizione nella memoria e minuto civile al cambio dell'ora."""

from hashlib import sha256
from .history import BadFrame
from .storage import events


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS clock_boundaries(
        address TEXT NOT NULL REFERENCES devices(address), sent INTEGER NOT NULL,
        verified INTEGER NOT NULL, first_new INTEGER NOT NULL, skipped INTEGER NOT NULL,
        PRIMARY KEY(address,sent), UNIQUE(address,first_new),CHECK(skipped IN(0,1)))""")


def gaps(db, key):
    return {
        start
        for (start,) in db.execute(
            "SELECT first_new FROM clock_boundaries WHERE address=? AND skipped=1", (key,)
        )
    }


def minutes(anchor, count, skip):
    minute = anchor
    for _ in range(count):
        yield minute
        minute -= 120 if minute in skip else 60


def prior_block(db, key, snapshot):
    """Solo l'ultimo pacchetto è ricostruibile byte per byte tramite il digest salvato."""
    row = db.execute(
        "SELECT anchor,count,digest FROM sync_state WHERE address=?", (key,)
    ).fetchone()
    if not row or not 12 <= row[1] < snapshot.count:
        return None
    anchor, count, digest = row
    body = snapshot.frame[7:-3]
    size = 3 * count
    header = bytes([1]) + (size + 1).to_bytes(3, "little") + b"\0"
    # Cerca il blocco solo in prossimità dell'avanzamento atteso.
    pos = (snapshot.requested_at - anchor) // 60
    hits = []
    for index in range(max(0, pos - 2), min(snapshot.count - count, pos + 2) + 1):
        segment = header + body[index * 3 : index * 3 + size]
        packet = b"\xcc\xcc" + segment + bytes([sum(segment) & 255]) + b"ff"
        if sha256(packet).hexdigest() == digest:
            hits.append(index)
    return (anchor, count, hits[0]) if len(hits) == 1 else None


def confirm(db, snapshot, check, clock_set_at):
    """I secondi non bastano a provare una lacuna. Confronta l'intera sequenza nota."""
    key = check.address
    if not clock_set_at or check.second != 0 or clock_set_at >= check.at:
        return
    if db.execute(
        "SELECT 1 FROM update_checks WHERE address=? AND at>=?", (key, clock_set_at)
    ).fetchone():
        return
    first_new = clock_set_at // 60 * 60 + 60
    if first_new > check.edges[0][1]:
        return
    values = list(snapshot.records())
    anchor = snapshot.requested_at // 60 * 60
    skip = gaps(db, key)
    if first_new in skip:
        return
    known = {}
    for minute, *row in db.execute(
        "SELECT minute,at,celsius,humidity,battery,rssi,changes FROM measurements "
        "WHERE address=? AND minute>=? AND minute<? AND (rssi IS NULL OR changes IS NOT NULL)",
        (key, anchor - 60 * (len(values) + len(skip) + 1), first_new - 60),
    ):
        obs = {(round(v * 10), h) for _, v, h, _, signal in events(row) if signal is None}
        if obs:
            known[minute] = obs
    if not known:
        return
    last = prior_block(db, key, snapshot)
    matches = []
    for gap in (False, True):
        shifts = skip | {first_new} if gap else skip
        total = bad = 0
        times = list(minutes(anchor, len(values), shifts))
        for minute, point in zip(times, values):
            if minute not in known or point[1] == 255:
                continue
            total += 1
            if point not in known[minute]:
                # Se l'ultima lettura incrementale è dimostrabilmente sfalsata,
                # usa solo l'archivio anteriore per stabilire il salto di fase.
                # L'importazione conserva eventuali valori discordanti.
                if (
                    last
                    and abs(times[last[2]] - last[0]) == 60
                    and last[0] - 60 * last[1] < minute <= last[0]
                ):
                    total -= 1
                else:
                    bad += 1
        if total and bad == 0:
            matches.append((int(gap), total))
    if len(matches) != 1 or matches[0][1] < 12:
        raise BadFrame(
            "Il cambio d’ora non è ancora allineabile alla memoria. Registro conservato."
        )
    db.execute(
        "INSERT INTO clock_boundaries VALUES (?,?,?,?,?)",
        (key, clock_set_at, check.at, first_new, matches[0][0]),
    )
