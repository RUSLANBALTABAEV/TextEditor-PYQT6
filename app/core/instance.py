"""Per-profile single instance. A private, short-lived inbox works without sockets."""
import json
import os
from pathlib import Path
import re
import time
import uuid
from PyQt6.QtCore import QLockFile, QTimer, QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication
from app.core.storage import atomic_write

MAX_MESSAGE = 1024 * 1024


class Instance(QObject):
    requested = pyqtSignal(list)

    def __init__(self, folder):
        super().__init__()
        self.folder = folder / "inbox"
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.marker = self.folder / "current"
        self.lock = QLockFile(str(folder / "instance.lock"))
        self.lock.setStaleLockTime(0)
        self.prefix = ""
        self.queue = []
        self.dispatch = QTimer(self)
        self.dispatch.setInterval(300)
        self.dispatch.timeout.connect(self.deliver)

    def start(self, args):
        if self.lock.tryLock(150):
            self.prefix = uuid.uuid4().hex
            try:
                for p in self.folder.glob("*.msg"):
                    if re.fullmatch("[0-9a-f]{32}-[0-9a-f]{32}[.]msg", p.name):
                        p.unlink(missing_ok=True)
                atomic_write(self.marker, self.prefix.encode("ascii"))
            except OSError:
                self.lock.unlock()
                raise
            self.dispatch.start()
            return True
        data = json.dumps([os.path.abspath(s) for s in args]).encode("utf-8")
        if len(data) > MAX_MESSAGE or len(args) > 1024:
            raise OSError("Too many paths")
        end = time.monotonic() + 6
        while time.monotonic() < end:
            try:
                owner = self.marker.read_text(encoding="ascii")
                if re.fullmatch("[0-9a-f]{32}", owner):
                    break
            except (OSError, ValueError):
                pass
            time.sleep(.05)
        else:
            raise OSError("No editor instance")
        message = self.folder / f"{owner}-{uuid.uuid4().hex}.msg"
        atomic_write(message, data)
        while time.monotonic() < end:
            if not message.exists():
                return False
            time.sleep(.05)
        message.unlink(missing_ok=True)
        raise OSError("Editor did not respond")

    def deliver(self):
        for path in self.folder.glob(self.prefix + "-*.msg"):
            if not re.fullmatch("[0-9a-f]{32}-[0-9a-f]{32}[.]msg", path.name):
                continue
            try:
                if path.is_symlink() or path.stat().st_size > MAX_MESSAGE:
                    raise ValueError()
                paths = json.loads(path.read_bytes())
                if (not isinstance(paths, list) or len(paths) > 1024 or
                    not all(isinstance(p, str) and "\0" not in p and Path(p).is_absolute() for p in paths)):
                    raise ValueError()
                path.unlink()
                self.queue.append(paths)
            except (ValueError, RecursionError):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass
            except OSError:
                continue
        if self.queue and not QApplication.activeModalWidget() and not QApplication.activePopupWidget():
            self.requested.emit(self.queue.pop(0))

    def stop(self):
        self.dispatch.stop()
        if self.lock.isLocked():
            try:
                self.marker.unlink(missing_ok=True)
            except OSError:
                pass
            finally:
                self.lock.unlock()
