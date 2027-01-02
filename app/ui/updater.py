import sys
from pathlib import Path
from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QFileDialog,
    QMessageBox,
    QProgressBar,
)
from app import __version__
from app.i18n import t
from app.ui.jobs import Job
from app.features.updates import PUBLIC, check, stage


def updates(w):
    d = QDialog(w)
    d.setWindowTitle(t("Обновления и восстановление"))
    d.resize(525, 290)
    box = QVBoxLayout(d)
    cache = w.config_dir.parent / "releases"
    status = QLabel("TextEditor " + __version__ + "  ·  " + t("Проверка запускается только вручную."))
    from PyQt6.QtCore import Qt

    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setWordWrap(True)
    box.addWidget(status)
    address = QLineEdit()
    address.setPlaceholderText("https://…/release.json")
    box.addWidget(address)
    job = Job(d)
    buttons = []
    progress = QProgressBar()
    progress.setRange(0, 0)
    progress.hide()

    def busy(value):
        for b in buttons + [address]:
            b.setEnabled(not value)
        progress.setVisible(value)

    def error(message):
        busy(False)
        status.setText(str(message))

    def ask(message):
        btn = QMessageBox.StandardButton
        return QMessageBox.question(d, d.windowTitle(), message, btn.Yes | btn.No, btn.No) == btn.Yes

    def ready(path):
        busy(False)
        status.setText(t("Проверено.") + " " + str(path))
        if sys.platform == "win32" and ask(t("Закрыть редактор и запустить установщик?") + "\n" + str(path)):
            d.target = path
            d.accept()

    def start(web=False, maintenance=False):
        if web:
            source = address.text().strip()
            if not source.lower().startswith("https://"):
                error("HTTPS")
                return
        else:
            name, _ = QFileDialog.getOpenFileName(
                d, d.windowTitle(), str(cache if cache.exists() else Path.home()), "JSON (*.json)"
            )
            if not name:
                return
            source = Path(name)
        try:
            key = PUBLIC.read_bytes()
        except OSError:
            error(t("Нет ключа издателя. Используйте сборку build_signed.bat."))
            return

        def checked(result):
            data, info = result
            busy(False)
            prompt = (
                t("Получить и проверить пакет?")
                + "\n"
                + info["file"]
                + f"   ·   {info['size'] / 1048576:.1f} MiB"
            )
            if ask(prompt):
                busy(True)
                job.start(lambda stop: stage(source, data, key, maintenance, cache, stop), ready, error)

        busy(True)
        job.start(lambda stop: check(source, key, maintenance), checked, error)

    for name, slot in (
        ("Проверить по HTTPS", lambda: start(True)),
        ("Проверить локальный выпуск", lambda: start()),
        ("Восстановление и откат из файла", lambda: start(False, True)),
    ):
        b = QPushButton(t(name))
        b.clicked.connect(slot)
        box.addWidget(b)
        buttons.append(b)
    box.addWidget(progress)
    cancel = QPushButton(t("Закрыть"))
    cancel.clicked.connect(d.reject)
    box.addWidget(cancel)
    d.finished.connect(job.cancel)
    if not PUBLIC.is_file():
        error(t("Нет ключа издателя. Используйте сборку build_signed.bat."))
        busy(True)
        progress.hide()
    rc = d.exec()
    target = getattr(d, "target", None)
    d.deleteLater()
    if rc and target and w.close():
        if not QProcess.startDetached(str(target), [])[0]:
            QMessageBox.warning(None, "TextEditor", t("Ошибка") + "\n" + str(target))
