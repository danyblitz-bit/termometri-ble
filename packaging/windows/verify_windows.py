"""Verifica il singolo EXE in una cartella vuota con un profilo temporaneo."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile


def verify(exe, radio):
    with exe.open("rb") as binary:
        if binary.read(2) != b"MZ":
            raise ValueError("File Windows non riconosciuto")
        binary.seek(60)
        pe = struct.unpack("<I", binary.read(4))[0]
        binary.seek(pe)
        if binary.read(6) != b"PE\x00\x00\x64\x86":
            raise ValueError("Il file deve essere PE x64")
        binary.seek(pe + 24 + 68)
        if struct.unpack("<H", binary.read(2))[0] != 2:
            raise ValueError("L'applicazione deve essere grafica")
        binary.seek(0)
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    with tempfile.TemporaryDirectory(prefix="Termometri verifica ") as folder:
        root = Path(folder)
        appdir = root / "Applicazione senza dipendenze"
        local = root / "Profilo di prova"
        tmp = root / "Temporanei"
        for d in (appdir, local, tmp):
            d.mkdir()
        target = appdir / exe.name
        shutil.copyfile(exe, target)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "SYSTEMROOT",
                "WINDIR",
                "COMSPEC",
                "SYSTEMDRIVE",
                "NUMBER_OF_PROCESSORS",
                "PROCESSOR_ARCHITECTURE",
                "OS",
            }
        }
        win = Path(os.environ["SystemRoot"])
        env.update(
            PATH=os.pathsep.join(map(str, [win / "System32", win])),
            LOCALAPPDATA=str(local),
            APPDATA=str(local),
            USERPROFILE=str(local),
            TEMP=str(tmp),
            TMP=str(tmp),
        )
        proc = subprocess.run(
            [str(target), "--self-test-ble" if radio else "--self-test"],
            cwd=appdir,
            env=env,
            timeout=155,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        result = local / "Termometri BLE" / "verifica-avvio.json"
        if not result.is_file():
            raise RuntimeError(f"Avvio non concluso. Codice di uscita {proc.returncode}")
        evidence = json.loads(result.read_text(encoding="utf-8"))
        if proc.returncode or not evidence.get("ok") or not evidence.get("frozen"):
            raise RuntimeError(evidence)
        if radio and not evidence.get("ble_received"):
            raise RuntimeError("Nessuna misura BLE valida")
        if list(appdir.iterdir()) != [target]:
            raise RuntimeError("Il programma ha creato file accanto all'eseguibile")
        print(
            json.dumps(
                {**evidence, "sha256": digest, "bytes": exe.stat().st_size}, ensure_ascii=False
            )
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("exe", type=Path)
    cli.add_argument(
        "--ble", action="store_true", help="Richiedi anche una lettura reale con ricezione passiva."
    )
    args = cli.parse_args()
    verify(args.exe.resolve(), args.ble)
