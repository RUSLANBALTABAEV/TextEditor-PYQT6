"""Small protocol with a fixed set of operators. No user module imports."""

import csv
import difflib
import io
import json
import os
import sys

LIMIT = 8 * 1024 * 1024


def compute(op, args):
    if op == "csv":
        text = args[0]
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = []
        for row in csv.reader(io.StringIO(text), dialect):
            if len(rows) >= 5000 or len(row) > 200:
                raise ValueError("CSV limit: 5000 × 200")
            rows.append(row)
        return rows
    if op == "diff":
        a, b = (s.splitlines() for s in args)
        if args[0].endswith("\n"):
            a.append("")
        if args[1].endswith("\n"):
            b.append("")
        return "\n".join(difflib.unified_diff(a, b, "A", "B", lineterm=""))
    if op == "unique":
        return "\n".join(dict.fromkeys(args[0].splitlines()))
    if op == "uppercase":
        return args[0].upper()
    raise ValueError("Unknown operation")


def stream(kind):
    channel = sys.stdin if kind == 0 else sys.stdout
    if channel is not None:
        return channel.buffer
    # PyInstaller --windowed has no Python streams on Windows.
    import ctypes, msvcrt

    handle = ctypes.windll.kernel32.GetStdHandle
    handle.restype = ctypes.c_void_p
    flags = os.O_RDONLY if kind == 0 else os.O_WRONLY
    fd = msvcrt.open_osfhandle(handle(-10 - kind), flags | os.O_BINARY)
    return os.fdopen(fd, "rb" if kind == 0 else "wb")


def run():
    try:
        data = stream(0).read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("Input > 8 MiB")
        request = json.loads(data)
        result = json.dumps(
            {"value": compute(request["operation"], request["texts"])}, ensure_ascii=False
        ).encode()
        if len(result) > 2 * LIMIT:
            raise ValueError("Output > 16 MiB")
    except Exception as exc:
        result = json.dumps({"error": str(exc)}).encode()
    out = stream(1)
    out.write(result)
    out.flush()
    return 0
