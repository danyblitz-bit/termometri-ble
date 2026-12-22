"""Un solo punto per dispositivo e minuto UTC, con le variazioni osservate."""

from datetime import datetime
import json
from pathlib import Path
from .backups import backup_database

SCHEMA = (
    """CREATE TABLE devices(address TEXT PRIMARY KEY, model TEXT NOT NULL) WITHOUT ROWID""",
    """CREATE TABLE measurements(
        address TEXT NOT NULL REFERENCES devices(address), minute INTEGER NOT NULL,
        at INTEGER NOT NULL, celsius REAL NOT NULL, humidity INTEGER NOT NULL,
        battery INTEGER, rssi INTEGER, changes TEXT,
        t_min REAL NOT NULL, t_max REAL NOT NULL, h_min INTEGER NOT NULL, h_max INTEGER NOT NULL,
        PRIMARY KEY(address,minute), CHECK(minute%60=0 AND at>=minute AND at<minute+60)
    ) WITHOUT ROWID""",
    """CREATE TABLE sync_state(
        address TEXT PRIMARY KEY REFERENCES devices(address), requested_at INTEGER NOT NULL,
        anchor INTEGER NOT NULL, digest TEXT NOT NULL, count INTEGER NOT NULL,
        missing INTEGER NOT NULL, conflicts INTEGER NOT NULL, signature BLOB NOT NULL
    ) WITHOUT ROWID""",
    """CREATE TABLE IF NOT EXISTS preferences(
        address TEXT PRIMARY KEY, alias TEXT NOT NULL, low REAL, high REAL, dry INTEGER, wet INTEGER
    )""",
    """CREATE TABLE IF NOT EXISTS timing_check(
        address TEXT PRIMARY KEY, requested_at INTEGER NOT NULL, offset INTEGER NOT NULL,
        accepted INTEGER NOT NULL, validation INTEGER NOT NULL,
        matches INTEGER NOT NULL, baseline INTEGER NOT NULL, applied INTEGER NOT NULL
    ) WITHOUT ROWID""",
)


def events(row):
    """Un'unica lista delle osservazioni del minuto, incluse le variazioni."""
    at, c, h, battery, rssi, extra = row[:6]
    return [tuple(x) for x in json.loads(extra or "[]")] + [(at, c, h, battery, rssi)]


def combine(key, minute, points):
    # Un istante osservato è un riferimento più preciso di uno ricostruito.
    # Il punto di riferimento non sostituisce le altre osservazioni del minuto.
    main = max(range(len(points)), key=lambda i: (points[i][4] is not None, points[i][0], -i))
    rest = sorted(points[:main] + points[main + 1 :], key=lambda p: p[0])
    extra = json.dumps(rest, separators=(",", ":")) if rest else None
    c = [p[1] for p in points]
    h = [p[2] for p in points]
    return key, minute, *points[main], extra, min(c), max(c), min(h), max(h)


def put(db, key, at, c, h, battery, rssi):
    minute = at // 60 * 60
    prev = db.execute(
        "SELECT at,celsius,humidity,battery,rssi,changes,t_min,t_max,h_min,h_max "
        "FROM measurements WHERE address=? AND minute=?",
        (key, minute),
    ).fetchone()
    points = events(prev) if prev else []
    item = (at, c, h, battery, rssi)
    if item in points:
        return False
    points.append(item)
    db.execute(
        "INSERT OR REPLACE INTO measurements VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        combine(key, minute, points),
    )
    return True


def initialize(db, path):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "measurements" in tables:
        if "readings" in tables or "sensor_minutes" in tables:
            raise ValueError("Sono presenti due schemi incompatibili. Nessuna modifica eseguita.")
        db.execute(SCHEMA[-1])
        return
    legacy = {"readings", "sensor_minutes", "downloads"}
    if tables and not legacy.issubset(tables):
        raise ValueError("Schema del registro non riconosciuto.")
    if tables:
        safe = Path(path).parent / "Backup" / "prima-unificazione.sqlite3"
        if safe.exists():
            safe = safe.with_name(f"prima-unificazione-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3")
        backup_database(path, safe)
    with db:
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        if tables:
            from .upgrade import migrate

            migrate(db)
        db.execute("PRAGMA user_version=2")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Riferimenti non validi nel registro.")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Registro non integro. Modifica annullata.")
