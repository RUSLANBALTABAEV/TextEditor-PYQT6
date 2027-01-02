"""Local publisher tools. The private key never enters the project or the application."""

from pathlib import Path
import base64
import hashlib
import os
import json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from app import __version__
from app.features.updates import canonical, verify, PUBLIC
from app.core.storage import atomic_write


def publisher(public=PUBLIC, folder=None):
    folder = folder or Path.home() / ".texteditor-publisher"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    secret = folder / "ed25519.key"
    if not secret.exists():
        if public.exists():
            raise RuntimeError("Restore the matching publisher key in " + str(folder))
        private = Ed25519PrivateKey.generate()
        with os.fdopen(os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(private.private_bytes_raw())
    key = Ed25519PrivateKey.from_private_bytes(secret.read_bytes())
    raw = key.public_key().public_bytes_raw()
    if not public.exists():
        with public.open("xb") as f:
            f.write(raw)
    if raw != public.read_bytes():
        raise RuntimeError("Publisher key does not match update.pub")
    return key


def sign(path, key, release_version=__version__):
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    info = dict(
        file=path.name, size=path.stat().st_size, product="TextEditor", sha256=digest, version=release_version
    )
    obj = dict(release=info, signature=base64.b64encode(key.sign(canonical(info))).decode("ascii"))
    portable = path.name == "TextEditor.exe"
    data = json.dumps(obj, indent=2).encode()
    verify(data, key.public_key().public_bytes_raw(), maintenance=True, portable=portable)
    output = path.with_name("portable.json" if portable else "release.json")
    atomic_write(output, data)
    return output
