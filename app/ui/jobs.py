"""Only the GUI thread interacts with widgets. Worker results are polled on Qt's event loop."""

from concurrent.futures import ThreadPoolExecutor, CancelledError
from threading import Event
from PyQt6.QtCore import QTimer, QObject
from PyQt6.QtWidgets import QMessageBox
from app.i18n import t

POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="TextEditor")


class Job(QObject):
    def __init__(self, owner):
        super().__init__(owner)
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.poll)
        self.future = None
        self.stop = Event()
        owner.destroyed.connect(self.cancel)

    def start(self, task, finished, failed=None):
        self.cancel()
        self.stop = Event()
        self.finished, self.failed = finished, failed
        self.future = POOL.submit(task, self.stop)
        self.timer.start()

    def cancel(self):
        self.stop.set()
        if self.future:
            self.future.cancel()
        self.future = None
        self.timer.stop()

    def poll(self):
        if self.future is None or not self.future.done():
            return
        self.timer.stop()
        future, self.future = self.future, None
        try:
            result = future.result()
        except CancelledError:
            return
        except Exception as error:
            if self.failed:
                self.failed(str(error))
            else:
                QMessageBox.warning(self.parent(), t("Ошибка"), str(error))
        else:
            self.finished(result)
