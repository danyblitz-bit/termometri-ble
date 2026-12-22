"""Canale GitHub stabile e verifica locale degli aggiornamenti."""

from base64 import b64decode
from dataclasses import dataclass, asdict
import hashlib
import json
import re
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from .version import VERSION, REPOSITORY

LATEST = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
WEB = f"https://github.com/{REPOSITORY}/releases"
MANIFEST = "Termometri-BLE.update.json"
MAX_SIZE = 512 * 1024 * 1024
HOSTS = {
    "api.github.com",
    "github.com",
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
    "github-releases.githubusercontent.com",
}
KEY = b"""-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEArQ8HugO6Tk39u+vrOdOf
8OeHIvipLRlgpieHIRvaB3MIsUGitfClheSCd6rl78NA/oKbPCRciWzK2PV68+xg
BQPYjEzqFnfC4PlpGIYXrxu7ah8Dzkj/RahvnCdsNmSYXijC/uGrSb8V7yxIMISN
w1RZnyJz48oRma+ykJy1A7OBsxwKrXnWGREkdqqazRVGYZR3wotror0fggWXM59U
gZ+cZeBZwuCUGa9f3JSapta47/F0oVSzDkP6vO/QtJ5CMbvlliSxCDvl6+/GTXdY
5KNqC4jzPWxTt4BI/nelLW0OVaQ4ezfuGHhY4FXeby9LpQrHHuqOyjdRV/RGrwE/
qoy9tIo5pIJ1ROMLl5fr+/teQf+UFfQyqZa2CoZp4+UF0t2ORTb+v0QYE/Ptto7K
Pt6yRugZKFtkMUDB6VU2TL3StRlVrpF4IjQuo/EFB3wjX3M1EOXXKXYkqibUC4+z
qxaMob34P8TSLl4Oalb9SWYpy6pRtCbwbJpw0rYV5SW9AgMBAAE=
-----END PUBLIC KEY-----
"""


def public_key():
    return serialization.load_pem_public_key(KEY)


def version(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", value
    ):
        return ()
    return tuple(map(int, value.split(".")))


def asset_url(number, name):
    return f"{WEB}/download/v{number}/{name}"


def require_url(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in HOSTS
        or parsed.port not in (443, None)
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("Origine del download non ammessa.")


class GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url, timeout):
    require_url(url)
    req = Request(
        url,
        headers={
            "User-Agent": f"Termometri-BLE/{VERSION}",
            "Accept": "application/vnd.github+json"
            if url == LATEST
            else "application/octet-stream",
        },
    )
    response = build_opener(GitHubRedirect()).open(req, timeout=timeout)
    if response.status != 200:
        response.close()
        raise ValueError("Risposta di GitHub incompleta.")
    return response


@dataclass(frozen=True)
class Release:
    version: str
    name: str
    size: int
    sha256: str
    signature: str

    def metadata(self):
        return json.dumps(asdict(self), ensure_ascii=True).encode("ascii")


def payload(version, name, size, sha256):
    return f"Termometri BLE Windows x64\n{version}\n{name}\n{size}\n{sha256}\n".encode("ascii")


def verify_manifest(data):
    message = "Aggiornamento non verificabile. Nessun file è stato sostituito."
    try:
        item = Release(**data)
        if (
            not version(item.version)
            or item.name != f"Termometri-BLE-{item.version}-Windows-x64.exe"
            or type(item.size) is not int
            or not 0 < item.size <= MAX_SIZE
            or not re.fullmatch("[0-9a-f]{64}", item.sha256)
        ):
            raise ValueError(message)
        public_key().verify(
            b64decode(item.signature, validate=True),
            payload(item.version, item.name, item.size, item.sha256),
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
            hashes.SHA256(),
        )
        return item
    except (InvalidSignature, TypeError, ValueError, UnicodeError) as exc:
        raise ValueError(message) from exc


def latest(current=VERSION, *, opener=request):
    with opener(LATEST, timeout=10) as response:
        body = response.read(2_000_001)
    if len(body) > 2_000_000:
        raise ValueError("Risposta GitHub troppo grande.")
    info = json.loads(body)
    if not isinstance(info, dict):
        raise ValueError("Risposta GitHub non valida.")
    tag = info.get("tag_name")
    if (
        info.get("draft") is not False
        or info.get("prerelease") is not False
        or not isinstance(tag, str)
        or not tag.startswith("v")
    ):
        return None
    number = tag[1:]
    if not version(current) or version(number) <= version(current):
        return None

    def asset(name):
        options = [
            entry
            for entry in info.get("assets", [])
            if isinstance(entry, dict) and entry.get("name") == name
        ]
        if (
            len(options) != 1
            or options[0].get("browser_download_url") != asset_url(number, name)
            or options[0].get("state") != "uploaded"
        ):
            raise ValueError("Gli allegati della versione GitHub non sono completi.")
        return options[0]

    binary = asset(f"Termometri-BLE-{number}-Windows-x64.exe")
    metadata = asset(MANIFEST)
    with opener(metadata["browser_download_url"], timeout=10) as response:
        raw = response.read(16385)
    if (
        len(raw) > 16384
        or metadata.get("size") != len(raw)
        or metadata.get("digest") != "sha256:" + hashlib.sha256(raw).hexdigest()
    ):
        raise ValueError("Impronta dei dati di aggiornamento non valida.")
    release = verify_manifest(json.loads(raw))
    if (
        release.version != number
        or release.size != binary.get("size")
        or binary.get("digest") != "sha256:" + release.sha256
    ):
        raise ValueError("La firma non corrisponde alla versione pubblicata.")
    return release
