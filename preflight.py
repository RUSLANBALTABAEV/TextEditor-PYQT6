"""Validate the wheelhouse before changing the local environment."""

import hashlib
import re
import sys
from pathlib import Path

from app import __version__


def verify(root, lock):
    wheels = list(root.glob("*.whl"))
    for line in lock.read_text("ascii").splitlines():
        if line.startswith("-r "):
            verify(root, root / line.split()[1])
            continue
        pkg, digest = line.split(" --hash=sha256:")
        name, version = pkg.split("==")
        prefix = re.sub("[-_.]+", "_", name.lower()) + "-" + version + "-"
        matches = [w for w in wheels if w.name.lower().startswith(prefix)]
        if len(matches) != 1:
            raise ValueError(f"Missing or duplicate {prefix}*.whl in {root}")
        with matches[0].open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Damaged {matches[0].name}")


if __name__ == "__main__":
    print(f"TextEditor {__version__} | Windows x64 | offline")
    try:
        if Path("LICENSE.txt").read_text(encoding="utf8").splitlines()[0] != "TextEditor " + __version__:
            raise ValueError("LICENSE.txt version mismatch")
        verify(Path("wheels"), Path(sys.argv[1]))
    except (OSError, ValueError) as e:
        log = Path("preflight.log").resolve()
        log.write_text(str(e), encoding="utf8")
        sys.exit(f"{e}\nRestore wheels from a clean archive. See {log}")
