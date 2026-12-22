"""Contratto del canale stabile e della sostituzione Windows."""

import base64
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch, Mock

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from termometri import updates as up
from termometri import update_install as install


class UpdateTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "Il mio termometro.exe"
        self.target.write_bytes(b"versione precedente")
        self.content = b"MZ" + b"a" * 4096
        self.version = "10.1.12"
        self.name = f"Termometri-BLE-{self.version}-Windows-x64.exe"
        self.sha = hashlib.sha256(self.content).hexdigest()
        self.doc = {
            "version": self.version,
            "name": self.name,
            "sha256": self.sha,
            "size": len(self.content),
        }
        self.signed = self.key.sign(
            up.payload(**self.doc),
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
            hashes.SHA256(),
        )
        self.doc["signature"] = base64.b64encode(self.signed).decode()
        self.meta = {
            "tag_name": "v" + self.version,
            "draft": False,
            "prerelease": False,
            "assets": [],
        }
        for name, value in (
            (self.name, self.content),
            (up.MANIFEST, json.dumps(self.doc).encode()),
        ):
            self.meta["assets"].append(
                dict(
                    name=name,
                    state="uploaded",
                    browser_download_url=up.asset_url(self.version, name),
                    digest="sha256:" + hashlib.sha256(value).hexdigest(),
                    size=len(value),
                )
            )
        self.enterContext(patch.object(up, "public_key", return_value=self.key.public_key()))
        self.calls = []

    def request(self, url, timeout):
        self.calls.append(url)
        if url == up.LATEST:
            return io.BytesIO(json.dumps(self.meta).encode())
        if url == up.asset_url(self.version, up.MANIFEST):
            return io.BytesIO(json.dumps(self.doc).encode())
        if url == up.asset_url(self.version, self.name):
            return io.BytesIO(self.content)
        raise AssertionError(url)

    def check(self):
        return up.latest("2.10.0", opener=self.request)

    def test_numeric_version_and_no_executable_before_consent(self):
        item = self.check()
        self.assertEqual(item.version, self.version)
        self.assertEqual(len(self.calls), 2)
        self.assertNotIn(up.asset_url(self.version, self.name), self.calls)
        for tag in ("v2.10.0", "v2.9.9", "v2.10.1-alpha", "v3.0", "v2.11.0/else"):
            self.meta["tag_name"] = tag
            self.assertIsNone(self.check())
        self.meta["tag_name"] = "v" + self.version
        for flag in ("prerelease", "draft"):
            self.meta[flag] = True
            self.assertIsNone(self.check())
            self.meta[flag] = False

    def test_asset_host_and_signature_cannot_be_substituted(self):
        for redirect in (
            "http://github.com/download",
            "https://github.com.other.test/1",
            "https://github.com@other.test/1",
        ):
            with self.assertRaises(ValueError):
                up.require_url(redirect)
        self.meta["assets"][0]["browser_download_url"] = "https://example.com/other.exe"
        with self.assertRaises(ValueError):
            self.check()
        self.meta["assets"][0]["browser_download_url"] = up.asset_url(self.version, self.name)
        self.doc["signature"] = base64.b64encode(bytes(len(self.signed))).decode()
        self.meta["assets"][1]["digest"] = (
            "sha256:" + hashlib.sha256(json.dumps(self.doc).encode()).hexdigest()
        )
        with self.assertRaises(ValueError):
            self.check()

    def test_tampering_with_every_field_is_rejected(self):
        for key, value in [
            ("size", 30),
            ("sha256", "1" * 64),
            ("version", "4.1.0"),
            ("name", "corrotto.exe"),
            ("size", -1),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                up.verify_manifest({**self.doc, key: value})

    def test_bad_content_or_cancel_never_changes_installation(self):
        release = self.check()
        for value in (b"partial", b"b" * len(self.content), self.content + b"extra"):
            with self.assertRaises(ValueError):
                install.prepare(
                    self.target,
                    release,
                    Event(),
                    lambda _: None,
                    opener=lambda url, timeout: io.BytesIO(value),
                )
            self.assertEqual(list(self.root.iterdir()), [self.target])
        cancel = Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            install.prepare(self.target, release, cancel, lambda _: None, opener=self.request)
        self.assertEqual(self.target.read_bytes(), b"versione precedente")

    def ready(self):
        with patch.object(install, "self_test") as verify:
            task = install.prepare(
                self.target, self.check(), Event(), lambda _: None, opener=self.request
            )
            verify.assert_called_once()
        return task

    def test_swap_in_place_and_rollback_on_early_exit(self):
        for success in (True, False):
            old = self.target.read_bytes()
            task = self.ready()

            def launch(path, stage):
                self.assertEqual(path, self.target)
                self.assertEqual(path.read_bytes(), self.content)
                return success

            result = install.swap(task.helper, launch=launch)
            self.assertEqual(result, success)
            self.assertEqual(self.target.read_bytes(), self.content if success else old)
            task.cleanup()
            self.target.write_bytes(b"versione precedente")

    def test_no_overwrite_of_unrelated_target_or_changed_download(self):
        task = self.ready()
        task.candidate.write_bytes(b"other")
        with self.assertRaises(ValueError):
            install.swap(task.helper, launch=Mock())
        task.candidate.write_bytes(self.content)
        self.target.write_bytes(b"unrelated file")
        with self.assertRaises(ValueError):
            install.swap(task.helper, launch=Mock())
        self.assertEqual(self.target.read_bytes(), b"unrelated file")
        task.cleanup()

    def test_new_build_must_start_before_old_exits(self):
        with patch.object(install, "self_test", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                install.prepare(
                    self.target, self.check(), Event(), lambda _: None, opener=self.request
                )
        self.assertEqual(list(self.root.iterdir()), [self.target])
