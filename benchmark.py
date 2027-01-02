"""Opt-in workload for a temporary profile and full-size synthetic logs."""

from time import perf_counter

start = perf_counter()
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import platform
import shutil
from app.qt_checks import prepare_qt_checks

prepare_qt_checks()
from PyQt6.QtCore import QEvent, qVersion
from PyQt6.QtWidgets import QApplication
from app.texteditor import TextEditorApp
from app.core.storage import raw_text
from app.features.large import Reader

MiB = 1024**2


def peak():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t),
                ("rest", ctypes.c_size_t * 7),
            ]

        c = Counters()
        c.cb = ctypes.sizeof(c)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(-1), ctypes.byref(c), c.cb):
            raise OSError("GetProcessMemoryInfo")
        return c.peak / MiB
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (MiB if sys.platform == "darwin" else 1024)


def require(ok):
    if not ok:
        raise RuntimeError("Data check failed")


def bench(root):
    app = QApplication([])
    w = TextEditorApp(profile=root / "profile")
    w.show()
    app.processEvents()
    print(
        platform.system(),
        platform.machine(),
        platform.python_version(),
        "Qt",
        qVersion(),
        app.platformName(),
        flush=True,
    )
    print(
        f"First window including imports {perf_counter() - start:.3f} s, peak RSS {peak():.1f} MiB",
        flush=True,
    )
    for mb in (100, 1024):
        log = root / "events.log"
        if shutil.disk_usage(root).free < (mb + 120) * MiB:
            raise OSError("Need 1.2 GiB of free temporary disk space")
        filler = (b"INFO event 0001" + b"." * 112 + b"\n") * 8192
        require(len(filler) == MiB)
        needle = b"END_OF_LOG_43"
        with log.open("wb") as f:
            for i in range(mb):
                f.write(filler)
            f.seek(-len(needle), 2)
            f.write(needle)
        require(log.stat().st_size == mb * MiB)
        t = perf_counter()
        require(w.file_manager.open_file(str(log)))
        app.processEvents()
        dlg = w.findChild(Reader)
        require(dlg.body.isReadOnly())
        first = perf_counter() - t
        dlg.query.setText(needle.decode())
        t = perf_counter()
        dlg.find()
        while dlg.job.future is not None:
            app.processEvents()
            if perf_counter() - t > 120:
                raise TimeoutError("streaming search")
        require(dlg.body.textCursor().selectedText() == needle.decode())
        search = perf_counter() - t
        dlg.query.setText("absent")
        dlg.find()
        future = dlg.job.future
        from time import sleep

        wait = perf_counter()
        while not future.running() and not future.done() and perf_counter() - wait < 1:
            sleep(0.0005)
        require(future.running())
        sleep(0.005)
        t = perf_counter()
        dlg.cancel()
        if not future.cancelled():
            require(future.result(timeout=5) == -1)
        require(dlg.job.stop.is_set() and dlg.job.future is None)
        print(
            f"Log {mb} MiB, first page {first:.3f} s, search through EOF {search:.3f} s, "
            f"cancel {perf_counter() - t:.4f} s, peak RSS {peak():.1f} MiB",
            flush=True,
        )
        dlg.close()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
        log.unlink()
    t = perf_counter()
    originals = {}
    first = w.get_current_text_edit()
    for i in range(100):
        p = root / f"{i}.txt"
        info = f"Тест {i} 🙂\n".encode()
        p.write_bytes(info)
        require(w.file_manager.open_file(str(p)))
        e = w.get_current_text_edit()
        e.insertPlainText("✓")
        originals[p] = "✓".encode() + info
    require(w.close_tab(w.tab_widget.indexOf(first)))
    require(w.tab_widget.count() == 100)
    w.space.pin()
    w.space.bookmark()
    w.file_manager.save_all()
    app.processEvents()
    require(all(p.read_bytes() == data for p, data in originals.items()))
    require(w.close())
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    w = TextEditorApp(profile=root / "profile")
    w.show()
    app.processEvents()
    require(w.tab_widget.count() == 100)
    require(w.get_tab_data(0).get("pinned"))
    require(list(w.get_tab_data(0)["text_edit"].bookmarks) == [0])
    require({Path(t["file_path"]): raw_text(e).encode() for e, t in w.tab_data.items()} == originals)
    print(
        f"100 tabs, edit, save, restore and compare {perf_counter() - t:.3f} s, peak RSS {peak():.1f} MiB",
        flush=True,
    )
    require(w.close())
    print("PASS", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="TextEditor-4.3-bench-") as d:
        bench(Path(d))
