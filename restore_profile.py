"""Restore a migration copy only when the 5.x editor is closed."""

from pathlib import Path
import sys
from app.v5.profile import rollback
from app.v5.editions import MAJOR


def main():
    root = Path.home() / ".texteditor"
    dest = root / str(MAJOR)
    if sys.argv[1:] != ["--restore"] or (dest / "instance.lock").exists():
        sys.exit("Close the editor first. Usage: python -B restore_profile.py --restore")
    print("Newer profile preserved at", rollback(root))


if __name__ == "__main__":
    main()
