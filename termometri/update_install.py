"""Aggiornamento locale in due processi. La sostituzione avviene solo dopo le verifiche."""

from dataclasses import dataclass
from contextlib import suppress
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from time import sleep, monotonic
from uuid import uuid4

from . import updates
from .version import VERSION

STAGE = r"\.termometri-update-[0-9a-f]{32}"
FILES = ("nuova.exe", "manifest.json", "target.txt", "avviata", "applica.exe")


@dataclass(frozen=True)
class Task:
    folder: Path

    @property
    def helper(self):
        return self.folder / "applica.exe"

    @property
    def candidate(self):
        return self.folder / "nuova.exe"

    def cleanup(self):
        if not re.fullmatch(STAGE, self.folder.name) or linked(self.folder):
            return
        for filename in FILES:
            with suppress(OSError):
                (self.folder / filename).unlink(missing_ok=True)
        with suppress(OSError):
            self.folder.rmdir()


def linked(path):
    return path.is_symlink() or path.is_junction()


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def verify_file(path, release):
    if (
        linked(path)
        or not path.is_file()
        or path.stat().st_size != release.size
        or digest(path) != release.sha256
    ):
        raise ValueError("File aggiornamento incompleto o modificato.")


def child_env():
    return {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def self_test(exe, expected):
    with tempfile.TemporaryDirectory() as temp:
        env = child_env()
        env["LOCALAPPDATA"] = temp
        result = subprocess.run(
            [str(exe), "--self-test"],
            cwd=temp,
            env=env,
            timeout=140,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        report = Path(temp) / "Termometri BLE" / "verifica-avvio.json"
        if result.returncode or not report.is_file():
            raise ValueError("La nuova versione non ha superato la prova di avvio.")
        info = json.loads(report.read_bytes())
        if info.get("version") != expected or not all(
            info.get(k) is True
            for k in ("ok", "frozen", "gui", "winrt", "sqlite", "csv", "updater")
        ):
            raise ValueError("La verifica della nuova versione è incompleta.")


def prepare(target, release, cancel, progress, *, opener=updates.request):
    target = Path(target).absolute()
    if linked(target) or target.suffix.lower() != ".exe" or not target.is_file():
        raise ValueError("L’applicazione non è in una posizione aggiornabile.")
    verify_release(release)
    if cancel.is_set():
        raise InterruptedError
    task = Task(target.parent / (".termometri-update-" + uuid4().hex))
    task.folder.mkdir(mode=0o700)
    try:
        (task.folder / "target.txt").write_text(target.name, encoding="utf-8")
        (task.folder / "manifest.json").write_bytes(release.metadata())
        count = 0
        with (
            opener(updates.asset_url(release.version, release.name), timeout=30) as src,
            task.candidate.open("xb") as file,
        ):
            while True:
                if cancel.is_set():
                    raise InterruptedError
                block = src.read(512 * 1024)
                if not block:
                    break
                count += len(block)
                if count > release.size:
                    raise ValueError("Dimensione inattesa del download.")
                file.write(block)
                progress(100 * count // release.size)
            file.flush()
            os.fsync(file.fileno())
        verify_file(task.candidate, release)
        if cancel.is_set():
            raise InterruptedError
        progress(-1)
        self_test(task.candidate, release.version)
        if cancel.is_set():
            raise InterruptedError
        shutil.copyfile(target, task.helper)
        if digest(task.helper) != digest(target):
            raise ValueError("Copia di ripristino non valida.")
        return task
    except BaseException:
        task.cleanup()
        raise


def verify_release(release):
    updates.verify_manifest(json.loads(release.metadata()))
    if updates.version(release.version) <= updates.version(VERSION):
        raise ValueError("L’aggiornamento deve essere più recente.")


def handoff(task):
    subprocess.Popen(
        [str(task.helper), "--apply-update"],
        cwd=task.folder,
        env=child_env(),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def replace_when_free(src, dest, timeout=60):
    limit = monotonic() + timeout
    while True:
        try:
            os.replace(src, dest)
            return
        except PermissionError:
            if monotonic() >= limit:
                raise
            sleep(0.25)


def launch_new(target, stage):
    process = subprocess.Popen(
        [str(target), "--updated", stage.name],
        cwd=target.parent,
        env=child_env(),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    until = monotonic() + 120
    while monotonic() < until:
        if (stage / "avviata").is_file():
            return True
        if process.poll() is not None:
            return False
        sleep(0.25)
    # Un processo ancora attivo potrebbe aver impiegato più tempo ad aprire il registro.
    # Non interromperlo né riscrivere il suo eseguibile mentre è aperto.
    if process.poll() is None:
        raise TimeoutError("Avvio non confermato.")
    return False


def target_for(helper):
    folder = helper.parent
    if (
        helper.name != "applica.exe"
        or not re.fullmatch(STAGE, folder.name)
        or linked(folder)
        or linked(helper)
    ):
        raise ValueError("Cartella di aggiornamento non valida.")
    name = (folder / "target.txt").read_text(encoding="utf-8")
    if (
        name != Path(name).name
        or not name.lower().endswith(".exe")
        or any(c in name for c in "/\\:\r\n")
        or os.path.isreserved(name)
    ):
        raise ValueError("Percorso di installazione non valido.")
    return folder.parent / name


def swap(helper, launch=launch_new):
    task = Task(helper.parent)
    target = target_for(helper)
    if linked(target) or digest(target) != digest(helper):
        raise ValueError("La versione installata è cambiata nel frattempo.")
    release = updates.verify_manifest(json.loads((task.folder / "manifest.json").read_bytes()))
    verify_release(release)
    verify_file(task.candidate, release)
    replace_when_free(task.candidate, target)
    try:
        verify_file(target, release)
        if launch(target, task.folder):
            return True
    except TimeoutError:
        raise
    except (OSError, ValueError):
        pass
    # La copia in esecuzione è byte per byte quella validata prima dello scambio.
    shutil.copyfile(helper, task.candidate)
    if digest(task.candidate) != digest(helper):
        raise ValueError("Copia di ripristino non valida.")
    replace_when_free(task.candidate, target)
    return False


def acknowledge(exe, stage_name):
    if not re.fullmatch(STAGE, stage_name):
        return None
    task = Task(exe.parent / stage_name)
    if target_for(task.helper) != exe or not task.helper.is_file():
        return None
    release = updates.verify_manifest(json.loads((task.folder / "manifest.json").read_bytes()))
    if release.version == VERSION:
        verify_file(exe, release)
    elif digest(exe) != digest(task.helper):
        return None
    (task.folder / "avviata").touch(exist_ok=False)
    return task


def helper_main():
    if not getattr(sys, "frozen", False):
        return 2
    from ctypes import windll

    helper = Path(sys.executable)
    try:
        if swap(helper):
            return 0
        target = target_for(helper)
        subprocess.Popen(
            [str(target), "--restored", helper.parent.name],
            cwd=target.parent,
            env=child_env(),
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return 1
    except Exception as exc:
        windll.user32.MessageBoxW(
            None,
            f"Aggiornamento non completato. {exc}\nLa copia precedente è in {helper.parent}.",
            "Termometri BLE",
            0x10,
        )
        return 2
