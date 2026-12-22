"""Stato degli avvisi per dispositivo, distinto dall'archivio delle misure."""

from dataclasses import dataclass
from .protocol import number


@dataclass(frozen=True)
class Notice:
    id: int
    address: str
    at: int
    category: str
    title: str
    text: str
    seen: bool


def climate(sample, settings, fahrenheit):
    if not settings.app_enabled:
        return {}
    low, high, dry, wet = settings.limits
    issues = {}
    for key, title, x, minimum, maximum in (
        ("temperature", "Temperatura", sample.celsius, low, high),
        ("humidity", "Umidità", sample.humidity, dry, wet),
    ):
        if minimum is not None and x < minimum:
            level, bound, description = "bassa", minimum, "minimo"
        elif maximum is not None and x > maximum:
            level, bound, description = "alta", maximum, "massimo"
        else:
            continue

        def display(val):
            if key == "humidity":
                return f"{val:g} %"
            return number(val, fahrenheit) + (" °F" if fahrenheit else " °C")

        issues[key] = f"{title} {level} · {display(x)} · {description} {display(bound)}"
    return issues


class Notices:
    def __init__(self, db):
        self.db = db
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS notification_settings(
                 address TEXT PRIMARY KEY,app INTEGER NOT NULL,battery INTEGER NOT NULL,
                 disconnected INTEGER NOT NULL,sound INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS active_notices(
                address TEXT NOT NULL, category TEXT NOT NULL,PRIMARY KEY(address,category))""")
            db.execute("""CREATE TABLE IF NOT EXISTS notification_history(
                id INTEGER PRIMARY KEY,address TEXT NOT NULL,at INTEGER NOT NULL,
                category TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,seen INTEGER DEFAULT 0)""")
            db.execute("CREATE INDEX IF NOT EXISTS notices_unread ON notification_history(seen)")
        self.active = {}
        for address, category in db.execute("SELECT address,category FROM active_notices"):
            self.active.setdefault(address, set()).add(category)

    def preferences(self, key):
        row = self.db.execute(
            "SELECT app,battery,disconnected,sound FROM notification_settings WHERE address=?",
            (key,),
        ).fetchone()
        return tuple(map(bool, row)) if row else ()

    def save(self, key, settings):
        self.db.execute(
            "INSERT OR REPLACE INTO notification_settings VALUES (?,?,?,?,?)",
            (
                key,
                settings.app_enabled,
                settings.low_battery,
                settings.disconnected,
                settings.sound,
            ),
        )

    def update(self, sample, settings, fahrenheit, *, offline=False, now=None):
        key = sample.address
        prev = self.active.get(key, set())
        issues = climate(sample, settings, fahrenheit)
        if settings.low_battery:
            valid = sample.rssi != "GATT" and sample.battery in (0, 1, 2)
            if (valid and sample.battery == 0) or (not valid and "battery" in prev):
                issues["battery"] = "Batteria scarica"
        if offline and settings.disconnected:
            issues["signal"] = "Segnale assente"
        current = set(issues)
        if current == prev:
            return issues, []
        fresh = {k: v for k, v in issues.items() if k not in prev}
        title = settings.alias or f"{sample.model} · {sample.code}"
        with self.db:
            self.db.executemany(
                "DELETE FROM active_notices WHERE address=? AND category=?",
                [(key, k) for k in prev - current],
            )
            for category, body in fresh.items():
                self.db.execute(
                    "INSERT OR IGNORE INTO active_notices VALUES (?,?)", (key, category)
                )
                self.db.execute(
                    """INSERT INTO notification_history(address,at,category,title,body)
                                  VALUES (?,?,?,?,?)""",
                    (key, now or sample.at, category, title, body),
                )
        self.active[key] = current
        return issues, list(fresh.values())

    def recent(self, key=None, limit=200, before=None):
        where = "WHERE id<?"
        args = [before if before is not None else 2**63 - 1]
        if key:
            where += " AND address=?"
            args.append(key)
        rows = self.db.execute(
            f"SELECT * FROM notification_history {where} ORDER BY id DESC LIMIT ?", [*args, limit]
        )
        return [Notice(*r) for r in rows]

    def unread(self):
        return self.db.execute("SELECT count(*) FROM notification_history WHERE seen=0").fetchone()[
            0
        ]

    def mark_read(self):
        with self.db:
            self.db.execute("UPDATE notification_history SET seen=1 WHERE seen=0")
