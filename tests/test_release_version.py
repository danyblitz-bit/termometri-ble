"""Verifica offline delle versioni dichiarate dai sorgenti e dalla guida pubblica."""

import re
import tomllib
from pathlib import Path
from unittest import TestCase

from termometri.version import REPOSITORY, VERSION

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    "README.md",
    "GUIDA.md",
    "VERIFICA_FUNZIONI.md",
    "packaging/windows/README.md",
    "docs/README.md",
)
RELEASES = f"https://github.com/{REPOSITORY}/releases"


class ReleaseVersionTest(TestCase):
    def test_source_and_package_have_the_same_version(self):
        with (ROOT / "pyproject.toml").open("rb") as stream:
            project = tomllib.load(stream)["project"]
        self.assertEqual(project["version"], VERSION)
        with (ROOT / "uv.lock").open("rb") as stream:
            packages = tomllib.load(stream)["package"]
        self.assertEqual(
            [p["version"] for p in packages if p["name"] == project["name"]], [VERSION]
        )

    def test_public_pages_identify_the_current_release(self):
        for name in PAGES:
            with self.subTest(page=name):
                body = (ROOT / name).read_text(encoding="utf-8")
                heading = body.splitlines()[0]
                self.assertIn(f"Termometri BLE {VERSION}", heading)
                self.assertIn(f"({RELEASES}/tag/v{VERSION})", body)

    def test_contact_and_screenshots_ship_with_the_release(self):
        from termometri.branding import CONTACT, LOGO

        self.assertIn(CONTACT, (ROOT / "GUIDA.md").read_text(encoding="utf-8"))
        self.assertTrue(LOGO.is_file())
        docs = ROOT / "docs"
        page = (docs / "README.md").read_text(encoding="utf-8")
        self.assertIn(CONTACT, page)
        for name in ("termometri-ble.png", "avvisi.png", "contatti.png", "ricerca.png",
                     "ripristino.png", "sostituisci.png", "conferma.png"):
            self.assertIn(f"]({name})", page)
            self.assertTrue((docs / name).is_file())

    def test_verification_summary_starts_with_the_current_version(self):
        report = (ROOT / "VERIFICA_FUNZIONI.md").read_text(encoding="utf-8")
        first_section = next(line for line in report.splitlines() if line.startswith("## "))
        self.assertEqual(first_section, f"## Verifiche della versione {VERSION}")
        summary = report.split(first_section, 1)[1].split("\n## ", 1)[0]
        self.assertIn("| Controllo | Esito |", summary)

    def test_download_links_always_point_to_the_correct_executable(self):
        expected = f"{RELEASES}/download/v{VERSION}/Termometri-BLE-{VERSION}-Windows-x64.exe"
        for name in PAGES:
            with self.subTest(page=name):
                body = (ROOT / name).read_text(encoding="utf-8")
                links = re.findall(
                    r"\]\((https://github\.com/[^)]+/releases/download/[^)]+)\)", body
                )
                if name in ("README.md", "GUIDA.md"):
                    self.assertTrue(links)
                for url in links:
                    self.assertEqual(url, expected)
                for filename in re.findall(r"Termometri-BLE-[0-9.]+-Windows-x64\.exe", body):
                    self.assertEqual(filename, expected.rsplit("/", 1)[1])
