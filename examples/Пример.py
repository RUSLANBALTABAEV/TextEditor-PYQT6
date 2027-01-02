"""Печать заголовков из заметок в этой папке."""
from pathlib import Path


def headings(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            yield line.strip("# ")


if __name__ == "__main__":
    for title in headings(Path(__file__).with_name("Заметки.md")):
        print(title)
