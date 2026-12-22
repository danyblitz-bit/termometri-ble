"""Conversione transazionale del solo formato 1.2.1 e precedenti."""

import json
from .storage import put


def migrate(db):
    from .sensor_store import signature

    orphan = db.execute(
        "SELECT address FROM sensor_minutes EXCEPT SELECT address FROM readings"
    ).fetchone()
    if orphan:
        raise ValueError(
            "Impossibile identificare il modello di uno storico. Conservato l'originale."
        )
    db.execute("INSERT INTO devices SELECT DISTINCT address,model FROM readings")
    for row in db.execute(
        "SELECT address,at,celsius,humidity,battery,rssi FROM readings ORDER BY address,at"
    ):
        put(db, *row)
    for key, at, c, h in db.execute("SELECT address,at,tenths/10.0,humidity FROM sensor_minutes"):
        put(db, key, at, c, h, None, None)
    for key, at, anchor, digest, count, missing, conflicts, raw in db.execute(
        "SELECT address,requested_at,anchor,digest,count,missing,conflicts,raw FROM downloads "
        "ORDER BY requested_at"
    ):
        db.execute(
            "INSERT OR REPLACE INTO sync_state VALUES (?,?,?,?,?,?,?,?)",
            (key, at, anchor, digest, count, missing, conflicts, signature(raw[7:-3])),
        )
    expected = db.execute(
        "SELECT count(*) FROM (SELECT address,at/60*60 FROM readings "
        "UNION SELECT address,at FROM sensor_minutes)"
    ).fetchone()[0]
    actual = db.execute("SELECT count(*) FROM measurements").fetchone()[0]
    retained = sum(
        1 + len(json.loads(changes or "[]"))
        for (changes,) in db.execute("SELECT changes FROM measurements")
    )
    total = db.execute(
        "SELECT (SELECT count(*) FROM readings)+(SELECT count(*) FROM sensor_minutes)"
    ).fetchone()[0]
    if expected != actual or retained != total:
        raise ValueError("Verifica della migrazione fallita. Conservato il registro originale.")
    db.execute("DROP TABLE readings")
    db.execute("DROP TABLE sensor_minutes")
    db.execute("DROP TABLE downloads")
