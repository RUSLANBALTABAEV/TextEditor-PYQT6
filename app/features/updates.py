"""User-initiated update checks. Publisher keys are independent of the download location."""

from contextlib import contextmanager
from concurrent.futures import CancelledError
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit, urljoin
from urllib.request import build_opener, HTTPRedirectHandler, Request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from app import __version__
from app.core.storage import atomic_write
from app.i18n import t

PUBLIC = Path(__file__).resolve().parents[2] / "update.pub"
MAX_SIZE = 250 * 1024**2


def version(v):
    if type(v) is not str or not re.fullmatch(r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){1,2}", v):
        raise ValueError("Version")
    parts = tuple(map(int, v.split(".")))
    return (parts + (0,))[:3]


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def verify(data, key, maintenance=False, portable=False):
    if len(data) > 32768:
        raise ValueError("32 KiB")
    obj = json.loads(data)
    if type(obj) is not dict or set(obj) != {"release", "signature"} or type(obj["signature"]) is not str:
        raise ValueError("Manifest")
    info = obj["release"]
    try:
        public = Ed25519PublicKey.from_public_bytes(key)
        public.verify(base64.b64decode(obj["signature"], validate=True), canonical(info))
    except (ValueError, InvalidSignature) as exc:
        raise ValueError(t("Подпись недействительна.")) from exc
    if type(info) is not dict or set(info) != {"file", "version", "size", "sha256", "product"}:
        raise ValueError("Release")
    v = version(info["version"])
    filename = "TextEditor.exe" if portable else f"TextEditor-{info['version']}-x64-Setup.exe"
    if (
        info["product"] != "TextEditor"
        or info["file"] != filename
        or type(info["size"]) is not int
        or not 1 <= info["size"] <= MAX_SIZE
        or not isinstance(info["sha256"], str)
        or not re.fullmatch("[0-9a-f]{64}", info["sha256"])
    ):
        raise ValueError("Package")
    if not maintenance and v <= version(__version__):
        raise ValueError(t("Новой версии нет."))
    return info


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@contextmanager
def stream(source):
    if isinstance(source, Path):
        with source.open("rb") as fh:
            yield fh
    else:
        url = urlsplit(source)
        if url.scheme != "https" or not url.hostname or url.username is not None or url.fragment:
            raise ValueError("HTTPS")
        with build_opener(NoRedirect).open(
            Request(source, headers={"User-Agent": "TextEditor/" + __version__}), timeout=15
        ) as fh:
            yield fh


def check(source, key, maintenance):
    with stream(source) as fh:
        data = fh.read(32769)
    return data, verify(data, key, maintenance)


def stage(source, data, key, maintenance, cache, stop):
    info = verify(data, key, maintenance)
    name = info["file"]
    src = source.with_name(name) if isinstance(source, Path) else urljoin(source, name)
    folder = cache / (info["version"] + "-" + info["sha256"][:16])
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    digest = hashlib.sha256()
    total = 0
    target = folder / name
    with tempfile.TemporaryDirectory(dir=folder) as work:
        part = Path(work) / "payload"
        with stream(src) as inp, part.open("xb") as out:
            while True:
                if stop.is_set():
                    raise CancelledError()
                block = inp.read(262144)
                if not block:
                    break
                total += len(block)
                if total > info["size"] or out.write(block) != len(block):
                    raise ValueError(t("Пакет повреждён."))
                digest.update(block)
            out.flush()
            os.fsync(out.fileno())
        if total != info["size"] or digest.hexdigest() != info["sha256"]:
            raise ValueError(t("Пакет повреждён."))
        if stop.is_set():
            raise CancelledError()
        os.replace(part, target)
        atomic_write(folder / "release.json", data)
    return target
