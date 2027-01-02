"""Verify locally issued purchase certificates. No network, hardware ID or expiry."""

import base64
import json
import os
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app import __version__
from app.build_info import PUBLIC, TARGET
from app.core.storage import atomic_write
from app.features.updates import canonical

NAMES = {"open": "Open Source", "standard": "Standard", "full": "Full"}
MAJOR = int(__version__.split(".")[0])


def verify(data, public, target):
    if target not in ("standard", "full") or len(data) > 8192:
        raise ValueError("Edition / size")
    obj = json.loads(data)
    if not isinstance(obj, dict) or set(obj) != {"order", "signature"}:
        raise ValueError("Format")
    order = obj["order"]
    if (
        not isinstance(order, dict)
        or set(order) != {"product", "major", "edition", "id"}
        or order["product"] != "TextEditor"
        or order["major"] != MAJOR
        or order["edition"] != target
        or not isinstance(order["id"], str)
        or not 1 <= len(order["id"]) <= 96
        or not order["id"].isprintable()
    ):
        raise ValueError("Product / version / edition")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(
            base64.b64decode(obj["signature"], validate=True), canonical(order)
        )
    except (InvalidSignature, TypeError, ValueError) as e:
        raise ValueError("Invalid signature") from e
    return order


def cert_path(profile):
    return Path(profile) / ("purchase-" + TARGET + ".lic")


def activate(profile, path):
    with open(path, "rb") as f:
        data = f.read(8193)
    info = verify(data, PUBLIC, TARGET)
    profile.mkdir(parents=True, exist_ok=True)
    atomic_write(cert_path(profile), data)
    return info


def preview():
    if (
        not getattr(sys, "frozen", False)
        and (Path(__file__).resolve().parents[2] / "publisher.py").exists()
    ):
        name = os.getenv("TEXTEDITOR_PREVIEW", "open")
        if name in NAMES:
            return name
    return "open"


def edition(profile):
    if TARGET == "open":
        return preview()
    try:
        with cert_path(profile).open("rb") as f:
            verify(f.read(8193), PUBLIC, TARGET)
        return TARGET
    except (ValueError, OSError, RecursionError):
        return "open"
