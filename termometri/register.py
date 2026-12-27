"""Continuità del registro. I cambi interessano la vista, mai le misure originali."""

from dataclasses import dataclass
from time import time


@dataclass(frozen=True)
class Period:
    address: str
    start: int
    end: int  # esclusivo


class Register:
    def __init__(self, db):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS replacements (
            previous TEXT PRIMARY KEY, successor TEXT NOT NULL UNIQUE,
            since INTEGER NOT NULL, CHECK (previous <> successor)
        ) WITHOUT ROWID""")

        db.execute(
            "CREATE TABLE IF NOT EXISTS archived_sensors(address TEXT PRIMARY KEY REFERENCES devices(address))"
        )

    def archived(self):
        return {key for (key,) in self.db.execute("SELECT address FROM archived_sensors")}

    def can_restore(self, address, model):
        """Un predecessore della stanza resta escluso dalla ricerca."""
        return self.db.execute(
            "SELECT 1 FROM archived_sensors a JOIN devices d USING(address) "
            "WHERE a.address=? AND d.model=? "
            "AND NOT EXISTS (SELECT 1 FROM replacements WHERE previous=a.address)",
            (address, model),
        ).fetchone() is not None

    def archive_sensor(self, key, hide):
        with self.db:
            if hide:
                self.db.execute("INSERT OR IGNORE INTO archived_sensors VALUES (?)", (key,))
            else:
                self.db.execute("DELETE FROM archived_sensors WHERE address=?", (key,))

    def retired(self):
        return self.archived() | {
            key for (key,) in self.db.execute("SELECT previous FROM replacements")
        }

    def periods(self, address):
        end = 2**63 - 1
        chain = []
        seen = set()
        while True:
            if address in seen:
                raise ValueError("Il registro contiene un ciclo di sostituzioni.")
            seen.add(address)
            row = self.db.execute(
                "SELECT previous,since FROM replacements WHERE successor=?", (address,)
            ).fetchone()
            chain.append(Period(address, row[1] if row else 0, end))
            if not row:
                return list(reversed(chain))
            address, end = row

    def candidates(self, address):
        return [
            key
            for (key,) in self.db.execute(
                "SELECT address FROM devices WHERE address!=? AND address NOT IN "
                "(SELECT previous FROM replacements UNION SELECT successor FROM replacements UNION SELECT address FROM archived_sensors) "
                "ORDER BY address",
                (address,),
            )
        ]

    def replace(self, previous, successor, since):
        if not isinstance(since, int) or since <= 0 or since > time() or since % 60:
            raise ValueError("Scegli un minuto di passaggio già trascorso.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if previous in self.retired() or successor not in self.candidates(previous):
                raise ValueError("Scegli un termometro diverso, libero da altre sostituzioni.")
            last = self.periods(previous)[-1]
            if since <= last.start:
                raise ValueError("La data deve seguire la sostituzione precedente.")
            if not self.db.execute(
                "SELECT 1 FROM measurements WHERE address=? AND minute>=? AND minute<? LIMIT 1",
                (previous, last.start, since),
            ).fetchone():
                raise ValueError(
                    "Il registro precedente non contiene misure prima della data scelta."
                )
            self.db.execute("INSERT INTO replacements VALUES (?,?,?)", (previous, successor, since))

    def undo(self, successor):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            periods = self.periods(successor)
            if successor in self.retired() or len(periods) < 2:
                raise ValueError("Nessuna ultima sostituzione da annullare.")
            self.db.execute("DELETE FROM replacements WHERE successor=?", (successor,))
            return periods[-2].address
