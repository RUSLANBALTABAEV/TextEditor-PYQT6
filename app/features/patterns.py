"""Bounded search, preview and guarded replacement of plain text."""

from dataclasses import dataclass
import fnmatch
import os
from pathlib import Path
import regex
from app.i18n import t
from app.core.storage import fingerprint, read_text, atomic_write
from app.features.large import LIMIT


def pattern(query, regexp, case, words):
    expr = query if regexp else regex.escape(query)
    if words:
        expr = r"(?<!\w)(?:" + expr + r")(?!\w)"
    return regex.compile(expr, regex.MULTILINE | (0 if case else regex.IGNORECASE))


def hits(text, matcher, replacement=None, regexp=False, stop=None, limit=10000):
    """Python offsets and exact replacement text. A cancelled or truncated plan is never applied."""
    result = []
    size = 0
    for match in matcher.finditer(text, timeout=1.0):
        if stop and stop.is_set():
            return []
        if len(result) >= limit:
            raise ValueError(t("Слишком много совпадений. Уточните запрос."))
        value = None
        if replacement is not None:
            value = match.expand(replacement) if regexp else replacement
            size += len(value)
            if size > LIMIT * 2:
                raise ValueError(t("Слишком много совпадений. Уточните запрос."))
        result.append((match.start(), match.end(), value))
    return result


def apply_text(text, items):
    start = 0
    pieces = []
    size = 0
    for a, b, value in items:
        size += len(value)
        if size > LIMIT * 2:
            raise ValueError(t("Слишком много совпадений. Уточните запрос."))
        pieces.extend((text[start:a], value))
        start = b
    pieces.append(text[start:])
    return "".join(pieces)


def locations(text, items):
    line = 1
    prev = 0
    for start, end, value in items:
        line += text.count("\n", prev, start)
        prev = start
        left = max(start - 48, text.rfind("\n", max(0, start - 48), start) + 1)
        right = min(len(text), end + 60)
        next_line = text.find("\n", end, right)
        if next_line >= 0:
            right = next_line

        def brief(s):
            return (s if len(s) < 200 else s[:197] + "…").replace("\n", " ↵ ")

        after = None if value is None else brief(text[left:start] + value + text[end:right])
        yield line, start, brief(text[left:right]), after


@dataclass
class FilePlan:
    path: Path
    digest: bytes
    encoding: str
    bom: bytes
    newline: str
    rows: list
    output: bytes | None
    changes: list | None = None


def folder_search(root, masks, options, replacement, stop, excludes="", ignore=False, log=None):
    def note(p, why):
        if log is not None and len(log) < 500:
            log.append(str(p) + " · " + why)

    matcher = pattern(*options)
    if options[1]:
        note(root, "Regex · " + str(matcher.groups) + " " + str(list(matcher.groupindex)))
    patterns = [m.strip().lower() for m in masks.split(";") if m.strip()] or ["*"]
    root = Path(root).resolve()
    blocked = [m.strip() for m in excludes.split(";") if m.strip()]
    if ignore:
        path = root / ".gitignore"
        if path.is_file() and not path.is_symlink() and path.stat().st_size < 131072:
            blocked += [
                s.strip()
                for s in path.read_text("utf8", errors="replace").splitlines()
                if s.strip() and not s.startswith(("#", "!"))
            ]

    def excluded(p):
        rel = p.relative_to(root).as_posix()
        return any(
            fnmatch.fnmatch(v.casefold(), m.strip("/").casefold()) for v in (p.name, rel) for m in blocked
        )

    plans = []
    count = skipped = total = 0
    for current, dirs, names in os.walk(root):
        if stop.is_set():
            return [], skipped
        before = set(dirs)
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and d not in ("node_modules", "__pycache__", "venv", "wheels", "build", "dist")
            and not excluded(Path(current) / d)
            and not (Path(current) / d).is_symlink()
            and not getattr(Path(current) / d, "is_junction", lambda: False)()
        )
        for d in before - set(dirs):
            note(Path(current) / d, t("Исключения"))
        for name in sorted(names):
            if stop.is_set():
                return [], skipped
            if not any(
                fnmatch.fnmatchcase(name.lower(), m)
                or fnmatch.fnmatchcase((Path(current) / name).relative_to(root).as_posix().lower(), m)
                for m in patterns
            ):
                continue
            file = Path(current) / name
            try:
                if excluded(file) or file.is_symlink() or not file.is_file() or file.stat().st_size > LIMIT:
                    note(file, t("Исключения") + " / link / >16 MiB")
                    skipped += 1
                    continue
                data = file.read_bytes()
                text, enc, bom, eol = read_text(data)
            except (OSError, ValueError) as error:
                note(file, str(error))
                skipped += 1
                continue
            items = hits(text, matcher, replacement, options[1], stop, 10000 - count)
            if not items:
                continue
            rows = list(locations(text, items))
            output = None
            if replacement is not None:
                # Use original line terminators for all unaffected lines.
                original = data[len(bom) :].decode(enc)
                if original != text:
                    # Advance once through physical line endings. No list per line on large logs.
                    breaks = regex.finditer("\r\n", original)
                    pair = next(breaks, None)
                    extra = 0

                    def offset(n):
                        nonlocal pair, extra
                        while pair is not None and pair.start() - extra < n:
                            extra += 1
                            pair = next(breaks, None)
                        return n + extra

                    items = [(offset(a), offset(b), v.replace("\n", eol)) for a, b, v in items]
                output = bom + apply_text(original, items).encode(enc)
                total += len(output)
                if total > 64 * 1024 * 1024:
                    raise ValueError(t("Слишком много совпадений. Уточните запрос."))
            plans.append(
                FilePlan(
                    file,
                    fingerprint(data),
                    enc,
                    bom,
                    eol,
                    rows,
                    output,
                    items if replacement is not None else None,
                )
            )
            count += len(items)
    return plans, skipped


def original_bytes(plan):
    if plan.path.is_symlink() or not plan.path.is_file() or plan.path.stat().st_size > LIMIT:
        raise OSError(str(plan.path))
    data = plan.path.read_bytes()
    if fingerprint(data) != plan.digest:
        raise OSError(
            t("Файл изменился во время записи. Сохраните отдельную копию.") + " " + str(plan.path)
        )
    return data


def apply_files(plans, backup, opened):
    for plan in plans:
        if plan.output is None or opened(plan.path):
            raise ValueError(t("Закройте открытые файлы перед заменой в папке.") + " " + str(plan.path))
        original_bytes(plan)
    for plan in plans:
        backup(plan.path, original_bytes(plan))
    for plan in plans:
        original_bytes(plan)
        atomic_write(plan.path, plan.output)
    return len(plans)
