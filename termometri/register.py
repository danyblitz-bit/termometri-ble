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

        # Per i nuovi cambi, il registro originale possiede le preferenze della stanza.
        # I collegamenti storici già presenti non vengono modificati all'aggiornamento.
        db.execute("""CREATE TABLE IF NOT EXISTS room_settings_owner(
            successor TEXT PRIMARY KEY REFERENCES replacements(successor) ON DELETE CASCADE,
            owner TEXT NOT NULL REFERENCES devices(address)
        ) WITHOUT ROWID""")
        db.execute(
            "CREATE TABLE IF NOT EXISTS archived_sensors(address TEXT PRIMARY KEY REFERENCES devices(address))"
        )

    def archived(self):
        return {key for (key,) in self.db.execute(
            "SELECT address FROM archived_sensors EXCEPT SELECT previous FROM replacements"
        )}

    def settings_key(self, address):
        row = self.db.execute(
            "SELECT owner FROM room_settings_owner WHERE successor=?", (address,)
        ).fetchone()
        return row[0] if row else address

    def rooms(self):
        """Stanze correnti, incluse quelle col sensore guasto già rimosso."""
        return [key for (key,) in self.db.execute(
            "SELECT address FROM devices WHERE address NOT IN "
            "(SELECT previous FROM replacements) ORDER BY address"
        )]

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
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.link(previous, successor, since)

    def link(self, previous, successor, since, *, allow_archived=False):
        """Collega due identità nella transazione che registra il nuovo dispositivo."""
        if not self.db.in_transaction:
            raise RuntimeError("Il cambio richiede una transazione.")
        if not isinstance(since, int) or since <= 0 or since > time() or since % 60:
            raise ValueError("Scegli un minuto di passaggio già trascorso.")
        if (previous not in self.rooms() or successor not in self.candidates(previous)
                or (not allow_archived and previous in self.archived())):
            raise ValueError("Scegli un termometro diverso, libero da altre sostituzioni.")
        last = self.periods(previous)[-1]
        if since <= last.start:
            raise ValueError("La data deve seguire la sostituzione precedente.")
        if not self.db.execute(
            "SELECT 1 FROM measurements WHERE address=? AND minute>=? AND minute<? LIMIT 1",
            (previous, last.start, since),
        ).fetchone():
            raise ValueError("Il registro precedente non contiene misure prima della data scelta.")
        owner = self.settings_key(previous)
        self.db.execute("INSERT INTO replacements VALUES (?,?,?)", (previous, successor, since))
        self.db.execute("INSERT INTO room_settings_owner VALUES (?,?)", (successor, owner))

    def undo(self, successor):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            periods = self.periods(successor)
            if successor in self.retired() or len(periods) < 2:
                raise ValueError("Nessuna ultima sostituzione da annullare.")
            self.db.execute("DELETE FROM replacements WHERE successor=?", (successor,))
            return periods[-2].address
