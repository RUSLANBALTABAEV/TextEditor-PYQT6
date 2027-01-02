"""Write-ahead file journal. Each operation owns immutable before images."""

import json
import shutil
import uuid
from dataclasses import replace
from pathlib import Path

from app.core.storage import atomic_write, fingerprint
from app.features.large import LIMIT
from app.features.patterns import apply_text, original_bytes


def choose(plan, indices):
    if plan.output is None or not indices:
        return None
    old = original_bytes(plan)[len(plan.bom) :].decode(plan.encoding)
    items = [plan.changes[i] for i in sorted(set(indices))]
    data = plan.bom + apply_text(old, items).encode(plan.encoding)
    if len(data) > LIMIT:
        raise ValueError("16 MiB")
    return replace(plan, output=data, changes=items)


def save(file, record):
    atomic_write(file, json.dumps(record, ensure_ascii=False).encode())


def commit(root, plans, backup, opened, write=atomic_write, stop=None):
    if not plans:
        return 0
    if len({p.path.resolve() for p in plans}) != len(plans):
        raise ValueError("Duplicate path")
    for p in plans:
        if p.output is None or opened(p.path) or len(p.output) > LIMIT:
            raise ValueError(str(p.path))
        original_bytes(p)
    dest = root / uuid.uuid4().hex
    dest.mkdir(mode=0o700, parents=True)
    if shutil.disk_usage(dest).free < sum(p.path.stat().st_size for p in plans) * 2 + 1024**2:
        raise OSError("Insufficient storage")
    budgets = {}
    for p in plans:
        parent = p.path.parent
        budgets[parent] = max(budgets.get(parent, 0), len(p.output))
    for parent, needed in budgets.items():
        if shutil.disk_usage(parent).free < needed:
            raise OSError(str(parent))
    record = {"state": "pending", "entries": []}
    for i, p in enumerate(plans):
        if stop and stop.is_set():
            raise OSError("Cancelled")
        data = original_bytes(p)
        backup(p.path, data)
        atomic_write(dest / f"{i}.bak", data)
        record["entries"].append([str(p.path.resolve()), p.digest.hex(), fingerprint(p.output).hex()])
    manifest = dest / "operation.json"
    save(manifest, record)
    for i, p in enumerate(plans):
        if stop and stop.is_set():
            raise OSError("Cancelled · recovery")
        if opened(p.path) or str(p.path.resolve()) != record["entries"][i][0]:
            raise ValueError(str(p.path))
        original_bytes(p)
        write(p.path, p.output)
        if fingerprint(p.path.read_bytes()).hex() != record["entries"][i][2]:
            raise OSError(str(p.path))
        atomic_write(dest / f"{i}.done", b"1")
    record["state"] = "complete"
    save(manifest, record)
    return len(plans)


def rollback(manifest, opened=lambda p: False):
    record = json.loads(manifest.read_text("utf8"))
    errors = []
    if record["state"] == "restored":
        return []
    for i, (name, before, after) in enumerate(record["entries"]):
        target = Path(name)
        try:
            if (
                not target.is_absolute()
                or target.resolve() != target
                or target.is_symlink()
                or not target.is_file()
                or target.stat().st_size > LIMIT
            ):
                raise OSError()
            current = target.read_bytes()
            digest = fingerprint(current).hex()
            if digest == before:
                continue
            if opened(target) or digest != after:
                raise OSError()
            old = (manifest.parent / f"{i}.bak").read_bytes()
            if fingerprint(old).hex() != before or target.read_bytes() != current:
                raise OSError()
            atomic_write(target, old)
        except OSError:
            errors.append(name)
    record["state"] = "conflicts" if errors else "restored"
    save(manifest, record)
    return errors
