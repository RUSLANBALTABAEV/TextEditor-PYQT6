"""Data-only add-ons. No arbitrary Python or shell code is loaded."""

import json
from pathlib import Path
import re
import sys
from PyQt6.QtCore import QProcess, QTimer, Qt, QAbstractTableModel
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QPushButton,
    QMessageBox,
    QLabel,
    QPlainTextEdit,
    QTableView,
    QFileDialog,
    QInputDialog,
    QProgressBar,
)
from app.i18n import t
from app.core.storage import atomic_write, raw_text, read_text
from app.worker import LIMIT


def validate(spec):
    if type(spec) == dict and spec.get("api") == 2 and type(spec["api"]) == int:
        if (
            type(spec.get("chunk")) != int
            or not 1024 <= spec["chunk"] <= 262144
            or spec.get("operation") != "uppercase"
        ):
            raise ValueError("API 2: uppercase / chunk 1024…262144")
        base = spec.copy()
        base.pop("chunk")
        base["api"] = 1
        if base.get("access") == "selection":
            base["access"] = "current-text"
        validate(base)
        return spec
    if type(spec) is not dict or set(spec) != {"api", "id", "name", "operation", "access"}:
        raise ValueError("Manifest v1")
    if (
        type(spec["api"]) is not int
        or spec["api"] != 1
        or spec["operation"] not in ("csv", "diff", "uppercase", "unique")
    ):
        raise ValueError("API / operation")
    if not isinstance(spec["name"], str) or not 1 <= len(spec["name"]) <= 64:
        raise ValueError("name")
    if not isinstance(spec["id"], str) or not re.fullmatch("[a-z][a-z0-9_]{0,39}", spec["id"]):
        raise ValueError("id")
    if spec["access"] != ("two-texts" if spec["operation"] == "diff" else "current-text"):
        raise ValueError("access")
    return spec


DEFAULTS = {
    "csv": {"api": 1, "id": "csv", "name": "CSV / TSV", "access": "current-text", "operation": "csv"},
    "diff": {"api": 1, "id": "diff", "name": "Diff", "access": "two-texts", "operation": "diff"},
}


class Table(QAbstractTableModel):
    def __init__(self, rows, parent):
        super().__init__(parent)
        self.rows = rows
        self.width = max(map(len, rows), default=0)

    def rowCount(self, parent=None):
        return len(self.rows)

    def columnCount(self, parent=None):
        return self.width

    def data(self, index, role):
        if role == Qt.ItemDataRole.DisplayRole and index.isValid():
            row = self.rows[index.row()]
            return row[index.column()] if index.column() < len(row) else ""


def worker_request(parent, operation, texts, timeout=20000):
    payload = json.dumps({"operation": operation, "texts": texts}, ensure_ascii=False).encode()
    if len(payload) > LIMIT:
        raise ValueError("8 MiB")
    d = QDialog(parent)
    d.setWindowTitle("TextEditor · " + operation)
    box = QVBoxLayout(d)
    progress = QProgressBar()
    progress.setRange(0, 0)
    box.addWidget(progress)
    cancel = QPushButton(t("Отмена"))
    cancel.clicked.connect(d.reject)
    box.addWidget(cancel)
    proc = QProcess(d)
    proc.setProgram(sys.executable)
    args = (
        []
        if getattr(sys, "frozen", False)
        else ["-B", str(Path(__file__).resolve().parents[2] / "main.py")]
    )
    proc.setArguments(args + ["--text-tool"])
    if getattr(sys, "frozen", False):
        from PyQt6.QtCore import QProcessEnvironment

        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYINSTALLER_RESET_ENVIRONMENT", "1")
        proc.setProcessEnvironment(env)
    proc.finished.connect(lambda code, status: d.accept())
    proc.errorOccurred.connect(lambda _: d.done(2))

    def send():
        proc.write(payload)
        proc.closeWriteChannel()

    proc.started.connect(send)
    timer = QTimer(d)
    timer.setSingleShot(True)
    timer.timeout.connect(lambda: d.done(3))
    timer.start(timeout)
    QTimer.singleShot(0, proc.start)
    rc = d.exec()
    timer.stop()
    if proc.state() != QProcess.ProcessState.NotRunning:
        proc.kill()
        proc.waitForFinished(1500)
    output = bytes(proc.readAllStandardOutput())
    d.deleteLater()
    if not rc:
        return None
    if rc != 1 or not output:
        raise RuntimeError(t("Модуль остановлен"))
    result = json.loads(output)
    if "error" in result:
        raise ValueError(result["error"])
    return result["value"]


class Extensions:
    def __init__(self, w, safe):
        self.w, self.safe = w, safe
        self.folder = w.config_dir / "modules"
        self.specs = {}
        self.failures = {}
        self.disabled = set()
        self.removed = set()
        if safe:
            return
        self.specs.update(DEFAULTS)
        try:
            for key in ("disabled", "removed"):
                ids = w.settings.value("plugins/" + key, [], type=list)
                setattr(self, key, {x for x in ids if isinstance(x, str)})
            for key in self.removed:
                self.specs.pop(key, None)
            for p in self.folder.glob("*.json"):
                try:
                    if p.is_symlink() or p.stat().st_size > 4096:
                        continue
                    spec = validate(json.loads(p.read_text(encoding="utf-8")))
                    if p.stem == spec["id"] and p.stem not in DEFAULTS:
                        self.specs[p.stem] = spec
                except (OSError, ValueError, RecursionError, TypeError):
                    continue
        except (OSError, TypeError):
            pass

    def persist(self):
        if self.safe:
            return
        self.w.settings.setValue("plugins/disabled", sorted(self.disabled))
        self.w.settings.setValue("plugins/removed", sorted(self.removed))
        self.w.settings.sync()

    def install(self, spec):
        validate(spec)
        if spec["api"] == 2 and getattr(self.w, "tier", "open") != "full":
            raise ValueError("API 2 · Full")
        key = spec["id"]
        if self.safe or key in self.specs or key in DEFAULTS:
            raise ValueError(key)
        self.folder.mkdir(parents=True, exist_ok=True)
        p = self.folder / (key + ".json")
        if p.exists() or p.is_symlink():
            raise ValueError(key)
        atomic_write(p, json.dumps(spec, ensure_ascii=False).encode())
        self.specs[key] = spec

    def remove(self, key):
        if key in DEFAULTS:
            self.removed.add(key)
        else:
            (self.folder / (key + ".json")).unlink(missing_ok=True)
        self.specs.pop(key, None)
        self.disabled.discard(key)
        self.persist()

    def manage(self):
        if self.safe:
            QMessageBox.information(self.w, "TextEditor", t("Безопасный режим"))
            return
        d = QDialog(self.w)
        d.setWindowTitle(t("Расширения"))
        d.resize(680, 360)
        box = QVBoxLayout(d)
        listing = QListWidget()
        box.addWidget(listing)
        hint = QLabel(t("Модули получают только выбранные тексты. API 1.") + "  API 2 · Full")
        hint.setWordWrap(True)
        box.addWidget(hint)
        row = QHBoxLayout()
        box.addLayout(row)

        def populate():
            listing.clear()
            for key, spec in self.specs.items():
                label = t("Отключено") if key in self.disabled else "✓"
                listing.addItem(
                    f"{label}   {spec['name']}    ·    {spec['operation']}    ·    {spec['access']}"
                )
            listing.setCurrentRow(0)

        def act(mode):
            try:
                index = listing.currentRow()
                if mode == "add":
                    name, _ = QFileDialog.getOpenFileName(d, t("Открыть"), "", "JSON (*.json)")
                    if not name:
                        return
                    if Path(name).stat().st_size > 4096:
                        raise ValueError("4 KiB")
                    self.install(json.loads(Path(name).read_text(encoding="utf-8-sig")))
                elif mode == "reset":
                    self.specs.update(DEFAULTS)
                    self.removed.clear()
                    self.disabled.difference_update(DEFAULTS)
                elif index < 0:
                    return
                else:
                    key = list(self.specs)[index]
                    if mode == "run":
                        d.accept()
                        self.run(key)
                        return
                    if mode == "toggle":
                        self.disabled.symmetric_difference_update({key})
                    if mode == "remove":
                        self.remove(key)
                self.persist()
                populate()
            except (OSError, ValueError, RecursionError, TypeError) as e:
                QMessageBox.warning(d, t("Ошибка"), str(e))

        for key, name in (
            ("run", "Запуск"),
            ("toggle", "Вкл. / выкл."),
            ("add", "Добавить"),
            ("remove", "Удалить"),
            ("reset", "По умолчанию"),
        ):
            b = QPushButton(t(name))
            b.clicked.connect(lambda _, mode=key: act(mode))
            row.addWidget(b)
        populate()
        d.exec()
        d.deleteLater()

    def diff(self, a, b):
        self.run("diff", [a, b])

    def run(self, key, texts=None):
        if self.safe or key in self.disabled or key not in self.specs:
            QMessageBox.information(self.w, t("Расширения"), t("Отключено"))
            return
        spec = self.specs[key]
        op = spec["operation"]
        parent = self.w
        try:
            if texts is None:
                texts = [raw_text(self.w.get_current_text_edit())]
                if op == "diff":
                    others = [
                        tab for tab in self.w.tab_data.values() if tab is not self.w.get_current_tab_data()
                    ]
                    options = [f"{i + 1} · {tab['name']}" for i, tab in enumerate(others)] + [t("Открыть…")]
                    picked, ok = QInputDialog.getItem(parent, t("Сравнить"), "B", options, 0, False)
                    if not ok:
                        return
                    if picked == options[-1]:
                        name, _ = QFileDialog.getOpenFileName(parent, t("Открыть"))
                        if not name:
                            return
                        if Path(name).stat().st_size > LIMIT:
                            raise ValueError("8 MiB")
                        texts.append(read_text(Path(name).read_bytes())[0])
                    else:
                        texts.append(raw_text(others[options.index(picked)]["text_edit"]))
            if spec["api"] == 2:
                if self.w.tier != "full":
                    raise ValueError("API 2 · Full")
                from app.v5.full import run_v2

                if spec["access"] == "selection":
                    texts = [self.w.space.focused().textCursor().selectedText().replace("\u2029", "\n")]
                    if not texts[0]:
                        raise ValueError(t("Выделите диапазон"))
                value = run_v2(self.w, spec, texts[0], worker_request)
            else:
                value = worker_request(parent, op, texts)
            self.failures.pop(key, None)
            if value is None:
                return
        except (ValueError, OSError, RuntimeError) as e:
            self.failures[key] = self.failures.get(key, 0) + 1
            if self.failures[key] >= 2:
                from app.v5.common import ask

                if ask(parent, t("Отключить расширение?")):
                    self.disabled.add(key)
                    self.persist()
            QMessageBox.warning(parent, t("Ошибка"), str(e))
            return
        if op not in ("csv", "diff"):
            self.w.new_tab(content=value)
            self.w.get_current_text_edit().document().setModified(True)
            return
        d = QDialog(parent)
        d.setWindowTitle(spec["name"])
        d.resize(960, 570)
        layout = QVBoxLayout(d)
        if op == "csv":
            view = QTableView()
            view.setModel(Table(value, view))
            view.setAlternatingRowColors(True)
            view.setWordWrap(False)
        else:
            from PyQt6.QtWidgets import QTextEdit
            from PyQt6.QtGui import QColor, QTextCursor, QTextFormat

            view = QPlainTextEdit()
            view.setReadOnly(True)
            view.setFont(self.w.editor_commands.font)
            view.setPlainText(value or t("Различий нет"))
            marks = []
            block = view.document().begin()
            while block.isValid() and len(marks) < 20000:
                if block.text().startswith(("+", "-")):
                    mark = QTextEdit.ExtraSelection()
                    mark.cursor = QTextCursor(block)
                    mark.format.setBackground(
                        QColor("#4023b68b" if block.text()[0] == "+" else "#40ec685c")
                    )
                    mark.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                    marks.append(mark)
                block = block.next()
            view.setExtraSelections(marks)
        layout.addWidget(view)
        d.exec()
        d.deleteLater()
