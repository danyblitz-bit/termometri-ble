"""Compila Termometri BLE come eseguibile grafico Windows x64."""

import platform
import shutil
import struct
import subprocess
import sys
import tomllib
from importlib.metadata import distribution
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "dist"
WORK = ROOT / "build" / "windows"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
NAME = f"Termometri-BLE-{VERSION}-Windows-x64"


def write_icon(target):
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtWidgets import QApplication

    sys.path.insert(0, str(ROOT))
    from termometri.app import app_icon

    app = QApplication.instance() or QApplication([])
    icon = app_icon()
    sizes = (16, 24, 32, 48, 64, 96, 128)
    images = []
    for size in sizes:
        data = QByteArray()
        dest = QBuffer(data)
        dest.open(QIODevice.WriteOnly)
        if not icon.pixmap(size, size).save(dest, "PNG"):
            raise RuntimeError("Icona non disponibile")
        dest.close()
        images.append(bytes(data))
    offset = 6 + len(images) * 16
    with target.open("wb") as stream:
        stream.write(struct.pack("<HHH", 0, 1, len(images)))
        for size, image in zip(sizes, images):
            stream.write(struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(image), offset))
            offset += len(image)
        stream.write(b"".join(images))
    app.quit()


def write_version(target):
    parts = tuple(map(int, VERSION.split("."))) + (0,)
    info = {
        "CompanyName": "Odd Studios",
        "FileDescription": "Termometri BLE per Windows",
        "FileVersion": VERSION,
        "InternalName": "Termometri BLE",
        "OriginalFilename": NAME + ".exe",
        "ProductName": "Termometri BLE",
        "ProductVersion": VERSION,
    }
    strings = ", ".join(f"StringStruct({k!r},{v!r})" for k, v in info.items())
    target.write_text(
        f"""VSVersionInfo(
        ffi=FixedFileInfo(filevers={parts},prodvers={parts},mask=63,flags=0,
                          OS=0x40004,fileType=1,subtype=0,date=(0,0)),
        kids=[StringFileInfo([StringTable('041004B0',[{strings}])]),
              VarFileInfo([VarStruct('Translation',[1040,1200])])])""",
        encoding="utf-8",
    )


def notices(target):
    target.mkdir(parents=True, exist_ok=False)
    shutil.copytree(HERE / "licenses", target / "Qt")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", target / "Python.txt")
    lines = [
        "Termometri BLE " + VERSION + " · Componenti distribuiti con la versione Windows",
        "Python " + platform.python_version() + " · https://www.python.org/",
        "Qt 6, PySide6 e shiboken6 · The Qt Company e contributori · LGPL-3.0",
        "https://download.qt.io/official_releases/QtForPython/",
        "https://download.qt.io/official_releases/qt/",
        "I testi delle licenze di terze parti si riferiscono ai singoli componenti.",
        "Ulteriori informazioni e codice di compilazione su https://github.com/danyblitz-bit/termometri-ble",
        "",
    ]
    for name in (
        "PySide6-Essentials",
        "shiboken6",
        "bleak",
        "numpy",
        "opencv-python-headless",
        "paho-mqtt",
        "typing-extensions",
        "winrt-runtime",
        "winrt-Windows.Devices.Bluetooth",
        "winrt-Windows.Devices.Bluetooth.Advertisement",
        "winrt-Windows.Devices.Bluetooth.GenericAttributeProfile",
        "winrt-Windows.Devices.Enumeration",
        "winrt-Windows.Devices.Radios",
        "winrt-Windows.Foundation",
        "winrt-Windows.Foundation.Collections",
        "winrt-Windows.Storage.Streams",
        "cryptography",
        "cffi",
        "pycparser",
        "pyinstaller",
    ):
        package = distribution(name)
        lines.append(name + " " + package.version)
        for item in package.files or ():
            if ".dist-info/licenses/" not in str(item) or "LicenseRef-Qt-Commercial" in str(item):
                continue
            local = str(item).split(".dist-info/licenses/", 1)[1]
            dest = target / name / local
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(package.locate_file(item), dest)
    (target / "NOTICE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    if (
        sys.platform != "win32"
        or platform.machine().lower() not in ("amd64", "x86_64")
        or struct.calcsize("P") != 8
    ):
        raise SystemExit("Compilazione prevista su Windows x64 con Python x64.")
    # Ferma la compilazione prima di incorporare guide di una versione diversa.
    if not (ROOT / "tests/test_release_version.py").is_file():
        raise SystemExit("Manca il controllo delle versioni di pubblicazione.")
    checked = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-p",
            "test_release_version.py",
            "-q",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        encoding="utf-8",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if checked.returncode:
        raise SystemExit(checked.stderr or checked.stdout or "Controllo della versione fallito.")
    WORK.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True)
    import tempfile

    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        tmp = Path(tmp)
        icon = tmp / "app.ico"
        ver = tmp / "version.txt"
        write_icon(icon)
        write_version(ver)
        notices(tmp / "LICENSES")
        args = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--windowed",
            "--noupx",
            "--clean",
            "--noconfirm",
            "--name",
            NAME,
            "--icon",
            str(icon),
            "--version-file",
            str(ver),
            "--specpath",
            str(WORK),
            "--workpath",
            str(WORK),
            "--distpath",
            str(OUT),
            "--hidden-import",
            "bleak.backends.winrt.scanner",
            "--hidden-import",
            "bleak.backends.winrt.client",
            "--add-data",
            str(tmp / "LICENSES") + ":LICENSES",
        ]
        for file in (
            "README.md",
            "GUIDA.md",
            "VERIFICA_FUNZIONI.md",
            "docs/termometri-ble.png",
            "docs/ricerca.png",
            "docs/ripristino.png",
            "docs/sostituisci.png",
            "docs/conferma.png",
            "docs/README.md",
            "docs/avvisi.png",
            "docs/contatti.png",
            "termometri/assets/odd-studios.jpg",
            "packaging/windows/README.md",
        ):
            args.extend(["--add-data", str(ROOT / file) + ":" + str(Path(file).parent)])
        args.append(str(ROOT / "Termometri.pyw"))
        subprocess.run(args, cwd=ROOT, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        shutil.make_archive(
            str(OUT / "ThirdPartyNotices"), "zip", root_dir=tmp, base_dir="LICENSES"
        )
    exe = OUT / (NAME + ".exe")
    subprocess.run(
        [sys.executable, str(HERE / "verify_windows.py"), str(exe)],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print(exe)


if __name__ == "__main__":
    main()
