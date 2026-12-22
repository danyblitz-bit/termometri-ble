"""Copie SQLite consistenti anche con scritture nel WAL."""

from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
import os
import sqlite3
import tempfile


def backup_database(source, target, *, rotate=False):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target or target in (Path(str(source) + "-wal"), Path(str(source) + "-shm")):
        raise ValueError("Scegli una destinazione diversa dal database attivo.")
    if not source.is_file():
        raise ValueError("Archivio da copiare non trovato.")
    if target.exists() and not rotate:
        raise ValueError("La copia esiste già. Scegli un nome diverso.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(dir=target.parent, prefix=".copia-", suffix=".tmp")
    os.close(fd)
    tmp = Path(filename)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(tmp)) as dest:
                src.backup(dest, pages=512)
                dest.execute("PRAGMA journal_mode=DELETE")
                if dest.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("La copia non supera il controllo SQLite.")
                if not dest.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND "
                    "name IN ('measurements','readings')"
                ).fetchone():
                    raise ValueError("Database senza registro delle misure.")
        if target.exists() and not rotate:
            raise ValueError("Destinazione già occupata.")
        if any(Path(str(target) + tail).exists() for tail in ("-wal", "-shm", "-journal")):
            raise ValueError("Copia in uso.")
        os.replace(tmp, target)
        return target
    finally:
        tmp.unlink(missing_ok=True)


def daily_backup(source, today=None):
    today = today or date.today()
    folder = Path(source).parent / "Backup"
    slots = [folder / f"registro-{n}.sqlite3" for n in (1, 2, 3)]

    def modified(p):
        return p.stat().st_mtime if p.exists() else 0

    newest = max(slots, key=modified)
    if newest.exists() and datetime.fromtimestamp(modified(newest)).date() == today:
        return newest
    return backup_database(source, min(slots, key=modified), rotate=True)


class BackupWorker:
    """Un solo lavoro SQLite alla volta, senza condividere la connessione della finestra."""

    def __init__(self, path):
        self.path = path
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Backup")
        self.future = self.day = None

    def schedule(self):
        today = date.today()
        if self.future is not None:
            if not self.future.done():
                return None
            if self.day == today and self.future.exception() is None:
                return None
        self.day = today
        self.future = self.worker.submit(daily_backup, self.path, today)
        return self.future

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.worker.shutdown(wait=True)
