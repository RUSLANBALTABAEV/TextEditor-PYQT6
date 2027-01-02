"""Publish a verified profile copy by rename. Do not touch the source."""

import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from app.core.storage import atomic_write
from app.features.workbench import FIELDS
from app.v5.editions import MAJOR


def migrate(root, safe=False):
    root = Path(root)
    dest = root / (str(MAJOR) + ("-safe" if safe else ""))
    if safe or dest.exists():
        return dest
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    for v in ("4.9", "4.3", "3.6"):
        old = root / v
        if not old.is_dir() or old.is_symlink():
            continue
        temp = Path(tempfile.mkdtemp(dir=root, prefix="staging-"))
        try:
            if v != "3.6":
                for name in (
                    "recovery",
                    "backups",
                    "drafts",
                    "projects",
                    "journals",
                    "modules",
                    "window.ini",
                    "snippets.json",
                    "words.txt",
                ):
                    p = old / name
                    if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                        continue
                    if p.is_file():
                        shutil.copy2(p, temp / name)
                    elif p.is_dir():
                        shutil.copytree(
                            p,
                            temp / name,
                            ignore=lambda d, names: [
                                n
                                for n in names
                                if (Path(d) / n).is_symlink()
                                or getattr(Path(d) / n, "is_junction", lambda: False)()
                            ],
                        )
            session = old / "session.json"
            result = "ok"
            if session.is_file() and not session.is_symlink():
                try:
                    obj = json.loads(session.read_text("utf-8-sig"))
                    if type(obj) != dict or not isinstance(obj.get("tabs", []), list):
                        raise ValueError("session")
                    if v == "3.6":
                        obj = {k: obj[k] for k in (*FIELDS, "font") if k in obj}
                    atomic_write(temp / "session.json", json.dumps(obj).encode())
                except (ValueError, RecursionError):
                    result = "invalid session, defaults used"
            (temp / "migration.json").write_text(
                json.dumps({"source": v, "result": result, "schema": MAJOR}), encoding="utf8"
            )
            snap = root / ("before-" + str(MAJOR) + "-" + v + "-" + uuid.uuid4().hex[:8])
            shutil.copytree(temp, snap)
            (temp / "snapshot.txt").write_text(snap.name, encoding="ascii")
            try:
                temp.rename(dest)
            except OSError:
                if not dest.is_dir():
                    raise
            break
        finally:
            if temp.exists():
                shutil.rmtree(temp)
    return dest


def rollback(root):
    dest = Path(root) / str(MAJOR)
    name = (dest / "snapshot.txt").read_text("ascii")
    if not name.startswith("before-") or Path(name).name != name:
        raise ValueError("snapshot")
    src = dest.parent / name
    if src.is_symlink() or not (src / "migration.json").is_file():
        raise ValueError("snapshot")
    tmp = dest.with_name("restore-" + uuid.uuid4().hex)
    shutil.copytree(src, tmp)
    previous = dest.with_name("saved-" + uuid.uuid4().hex)
    os.rename(dest, previous)
    try:
        os.rename(tmp, dest)
    except OSError:
        os.rename(previous, dest)
        raise
    return previous
