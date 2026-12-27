"""Registro unico, persistenza SQLite e esportazione del periodo di ciascun dispositivo."""

import csv
from dataclasses import dataclass
from datetime import datetime, UTC
from pathlib import Path
import sqlite3

from .protocol import Sample, number, HISTORY_MODELS
from . import sensor_store, storage, clock_boundary
from .notices import Notices
from .daily import DailyView, LONG_VIEW
from .register import Register, Period
from .cadence import CheckLog
from .verified import initialize_verified, verified_index, verified_ranges
from .timing import order_curve
from .intervals import initialize_windows, calibrated_minutes, describe_windows


@dataclass(frozen=True)
class Settings:
    alias: str = ""
    limits: tuple = (None, None, None, None)
    app_enabled: bool = True
    low_battery: bool = True
    disconnected: bool = False
    sound: bool = True


class Archive:
    def __init__(self, path):
        self.path = Path(path).resolve() if str(path) != ":memory:" else None
        self.db = sqlite3.connect(path)
        try:
            storage.initialize(self.db, self.path)
            initialize_windows(self.db, self.path)
            self.backup_location = self.path.parent / "Backup" if self.path else None
            self.register = Register(self.db)
            self.db.execute("""CREATE TABLE IF NOT EXISTS history_enrollment (
                address TEXT PRIMARY KEY REFERENCES devices(address)
            ) WITHOUT ROWID""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS view_start(address TEXT PRIMARY KEY
                             REFERENCES devices(address),since INTEGER NOT NULL)""")
            self.checks = CheckLog(self.db)
            clock_boundary.initialize(self.db)
            initialize_verified(self.db, self.path)
            self.notices = Notices(self.db)
            self.daily = DailyView()
            self._summary = {}
            self.last = {}
            for key, model in self.db.execute("SELECT address,model FROM devices ORDER BY address"):
                row = self.db.execute(
                    "SELECT at,celsius,humidity,battery,rssi FROM measurements "
                    "WHERE address=? AND rssi IS NOT NULL ORDER BY minute DESC LIMIT 1",
                    (key,),
                ).fetchone()
                if row:
                    self.last[key] = Sample(key, model, *row)
        except Exception:
            self.db.close()
            raise

    def append(self, sample, *, backfill=False):
        old = self.last.get(sample.address)
        if old is not None:
            if sample.at < old.at and not backfill:
                return False
            if sample.at == old.at and (sample.celsius, sample.humidity, sample.battery) == (
                old.celsius,
                old.humidity,
                old.battery,
            ):
                return False
        with self.db:
            if old is None:
                self.db.execute(
                    "INSERT OR IGNORE INTO devices VALUES (?,?)", (sample.address, sample.model)
                )
            if not storage.put(
                self.db,
                sample.address,
                sample.at,
                sample.celsius,
                sample.humidity,
                sample.battery,
                sample.rssi,
            ):
                return False
        if old is None or sample.at >= old.at:
            self.last[sample.address] = sample
        self.daily.invalidate(sample.address, sample.at, sample.at)
        if backfill:
            self._summary.clear()
            return True
        for periods, (n, start, end) in list(self._summary.items()):
            if periods[-1].address != sample.address:
                continue
            if end is None or sample.at < end:
                del self._summary[periods]
            else:
                first = sample.at if n == 1 and end // 60 == sample.at // 60 else start
                self._summary[periods] = (n + int(sample.at // 60 != end // 60), first, sample.at)
        return True

    def settings(self, address):
        address = self.register.settings_key(address)
        for p in reversed(self.register.periods(address)):
            row = self.db.execute(
                "SELECT alias,low,high,dry,wet FROM preferences WHERE address=?", (p.address,)
            ).fetchone()
            if row:
                return Settings(row[0], row[1:],*self.notices.preferences(address)) if p.address == address else Settings(row[0])
        return Settings()

    def save(self, address, settings):
        address = self.register.settings_key(address)
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO preferences VALUES (?,?,?,?,?,?)",
                (address, settings.alias, *settings.limits),
            )
            self.notices.save(address,settings)

    def import_snapshot(self, snapshot, *, check=None,clock_set_at=None):
        report = sensor_store.store(self.db, snapshot, check=check,clock_set_at=clock_set_at)
        self._summary.clear()
        self.daily.invalidate(snapshot.address, 0, 2**63 - 1)
        return report

    def _insert_device(self, sample):
        self.db.execute("INSERT INTO devices VALUES (?,?)", (sample.address, sample.model))
        storage.put(self.db, sample.address, sample.at, sample.celsius, sample.humidity,
                    sample.battery, sample.rssi)
        if sample.model in HISTORY_MODELS:
            self.db.execute("INSERT INTO history_enrollment VALUES (?)", (sample.address,))

    def replace_nearby(self, previous, sample, since):
        """Una conferma, una transazione. La cache cambia solo dopo il commit."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM devices WHERE address=?", (sample.address,)).fetchone():
                raise ValueError("Il termometro è già registrato.")
            self._insert_device(sample)
            self.register.link(previous, sample.address, since, allow_archived=True)
        self.last[sample.address] = sample
        self.refresh_views()

    def enroll(self, samples):
        """Conferma la selezione e l'eventuale prima sincronizzazione insieme."""
        samples = tuple(samples)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for s in samples:
                self._insert_device(s)
        self.last.update((s.address, s) for s in samples)
        self.refresh_views()

    def restore(self, sample):
        """Riattiva l’identità originale e conserva il cursore dello storico."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if not self.register.can_restore(sample.address, sample.model):
                return False
            self.db.execute("DELETE FROM archived_sensors WHERE address=?", (sample.address,))
            if sample.model in HISTORY_MODELS:
                self.db.execute("INSERT OR IGNORE INTO history_enrollment VALUES (?)",
                                (sample.address,))
        self.refresh_views()
        return True

    def synced_sensors(self):
        rows = self.db.execute(
            "SELECT address FROM sync_state UNION SELECT successor FROM replacements "
            "UNION SELECT address FROM history_enrollment ORDER BY 1"
        )
        retired = self.register.retired()
        return tuple(self.last[k] for (k,) in rows if k in self.last and k not in retired
                     and self.last[k].model in HISTORY_MODELS)

    def history_position(self, key, now):
        from .verified import Timeline
        last = self.db.execute("SELECT anchor FROM sync_state WHERE address=?", (key,)).fetchone()
        return (last[0] if last else None, Timeline(self.db,key).second(now))

    def refresh_views(self):
        self._summary.clear()
        self.daily = DailyView()

    def visible_from(self, address):
        address = self.register.settings_key(address)
        record=self.db.execute("SELECT since FROM view_start WHERE address=?",(address,)).fetchone()
        return record[0] if record else 0

    def set_visible_from(self,address,since):
        if address not in self.last or not isinstance(since,int) or since<0 or since%60:
            raise ValueError("Scegli una data valida.")
        address = self.register.settings_key(address)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO view_start VALUES (?,?)",(address,since))
        self.refresh_views()

    def visible_periods(self,address):
        since=self.visible_from(address)
        return [Period(p.address,max(p.start,since),p.end) for p in self.register.periods(address)
                if p.end>since]

    def first(self, address):
        for p in self.visible_periods(address):
            row = self.db.execute(
                "SELECT at FROM measurements WHERE address=? AND minute>=? "
                "AND minute<? ORDER BY minute LIMIT 1",
                (p.address, p.start, p.end),
            ).fetchone()
            if row:
                return row[0]
        return None

    def summary(self, address):
        periods = tuple(self.visible_periods(address))
        if periods in self._summary:
            return self._summary[periods]
        count, start, end = 0, None, None
        for p in periods:
            n, lo, hi = self.db.execute(
                "SELECT count(*),min(at),max(at) FROM measurements "
                "WHERE address=? AND minute>=? AND minute<?",
                (p.address, p.start, p.end),
            ).fetchone()
            if n:
                count += n
                start = lo if start is None else start
                end = hi
        self._summary[periods] = count, start, end
        return count, start, end

    def _rows(self, periods, start, end, fields, *, whole_minutes=False):
        for p in periods:
            lo, hi = max(start // 60 * 60, p.start), min(end, p.end - 1)
            if lo <= hi:
                yield from self.db.execute(
                    f"SELECT {fields} FROM measurements WHERE address=? AND minute BETWEEN ? AND ? "
                    "AND at BETWEEN ? AND ? ORDER BY minute",
                    (
                        p.address,
                        lo,
                        hi,
                        lo if whole_minutes else start,
                        min(2**63 - 1, hi + 59) if whole_minutes else end,
                    ),
                )

    def history(self, address, start, end):
        return list(self._rows(self.visible_periods(address), start, end, "at,celsius,humidity"))

    def timing_windows(self, address):
        return describe_windows(self.db, self.visible_periods(address))

    def verified_windows(self, address):
        return verified_ranges(self.db, self.visible_periods(address))

    def plot_rows(self, address, start, end):
        periods = self.visible_periods(address)

        def read(lo, hi):
            return list(self._rows(periods, lo, hi, "at,celsius,humidity,t_min,t_max,h_min,h_max"))

        if end - start > LONG_VIEW:
            return self.daily.series(periods, start, end, read)
        raw = []
        fields = "at,celsius,humidity,battery,rssi,changes"
        for row in self._rows(periods, start, end, fields, whole_minutes=True):
            raw.extend(
                sorted(
                    (pt[0], pt[1], pt[2], pt[4] is None)
                    for pt in storage.events(row)
                    if start <= pt[0] <= end
                )
            )
        exact = {pt[:3] for pt in raw if not pt[3]}
        points = order_curve([pt[:3] for pt in raw])
        known = calibrated_minutes(self.db, periods, start, end)
        verified = verified_index(self.db, periods)
        return [
            (
                at,
                c,
                h,
                c,
                c,
                h,
                h,
                (at, c, h) not in exact and not verified(at),
                (at, c, h) not in exact and not verified(at) and not known(at),
                (at, c, h) not in exact and verified(at),
            )
            for at, c, h in points
        ]

    def export(self, address, path):
        with open(path,"w",encoding="utf-8-sig",newline="") as out:
            csv.writer(out,delimiter=";").writerows(self.export_rows(address,0,2**63-1))

    def export_rows(self, address, start, end):
        fields = "address,at,celsius,humidity,battery,rssi,changes,t_min,t_max,h_min,h_max"
        periods = self.visible_periods(address)
        known = calibrated_minutes(self.db, periods, start, end)
        verified = verified_index(self.db, periods)

        def instant(t, signal):
            if signal is not None:
                return f"{t % 60:02d}s"
            if verified(t):
                return f"{t % 60:02d}s (verificato)"
            return f"~{t % 60:02d}s" if known(t) else "~min"

        yield (
            (
                "Ora locale",
                "Modello",
                "Codice",
                "Temperatura °C",
                "Umidità %",
                "Batteria (0-2)",
                "Segnale dBm",
                "Min °C",
                "Max °C",
                "Min %",
                "Max %",
                "Osservazioni",
                "Dettaglio nel minuto (s, °C, %, ~ stimato)",
            )
        )
        for k, at, c, h, b, r, extra, lo, hi, dry, wet in self._rows(
            periods, start, end, fields
        ):
            sensor = self.last[k]
            events = sorted(storage.events((at, c, h, b, r, extra)), key=lambda pt: pt[0])
            detail = " | ".join(
                f"{instant(t, signal)} {number(v)} °C {u}%" for t, v, u, _, signal in events
            )
            yield (
                (
                    datetime.fromtimestamp(at, UTC)
                    .astimezone()
                    .isoformat(
                        timespec="minutes"
                        if r is None and not verified(at) and not known(at)
                        else "seconds"
                    ),
                    sensor.model,
                    sensor.code,
                    number(c),
                    h,
                    b,
                    r if isinstance(r,int) else None,
                    number(lo),
                    number(hi),
                    dry,
                    wet,
                    len(events),
                    detail,
                )
            )

    def close(self):
        self.db.close()
