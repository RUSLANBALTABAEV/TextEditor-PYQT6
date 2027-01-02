"""Read-only paged text and streaming literal search. No whole-file mapping."""

import codecs
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QLineEdit,
    QLabel,
    QSpinBox,
    QComboBox,
)
from app.core.storage import BOMS
from app.ui.jobs import Job
from app.i18n import t
from app.utils.constants import ENCODINGS

LIMIT = 16 * 1024 * 1024
PAGE = 128 * 1024


class Pages:
    def __init__(self, path, encoding=None):
        self.path = Path(path)
        self.size = self.path.stat().st_size
        with self.path.open("rb") as f:
            head = f.read(65536)
        self.bom = b""
        for enc, mark in BOMS.items():
            if head.startswith(mark):
                self.bom, encoding = mark, enc
                break
        if not encoding:
            try:
                codecs.getincrementaldecoder("utf-8")().decode(head)
                encoding = "utf-8"
            except UnicodeDecodeError:
                encoding = "cp1251"
        self.encoding = encoding
        self.count = max(1, (self.size + PAGE - 1) // PAGE)

    def boundary(self, f, pos):
        if pos == 0:
            return len(self.bom)
        if pos >= self.size:
            return self.size
        if self.encoding.startswith(("utf-16", "utf-32")):
            unit = 4 if self.encoding.startswith("utf-32") else 2
            pos -= pos % unit
        if self.encoding == "utf-8":
            f.seek(pos)
            for _ in range(3):
                ch = f.read(1)
                if not ch or ch[0] & 192 != 128:
                    break
                pos += 1
        elif self.encoding.startswith("utf-16"):
            f.seek(pos)
            if (
                0xDC00
                <= int.from_bytes(f.read(2), "little" if self.encoding.endswith("le") else "big")
                < 0xE000
            ):
                pos += 2
        return pos

    def read(self, index, center=None):
        pos = index * PAGE if center is None else max(0, center - PAGE // 3)
        with self.path.open("rb") as f:
            start = self.boundary(f, pos)
            end = self.boundary(f, pos + PAGE)
            f.seek(start)
            data = f.read(max(0, end - start))
        return data.decode(self.encoding, "replace"), start, end

    def find(self, text, pos, stop):
        needle = text.encode(self.encoding)
        unit = 4 if self.encoding.startswith("utf-32") else 2 if self.encoding.startswith("utf-16") else 1
        if not needle or stop.is_set():
            return -1
        with self.path.open("rb") as f:
            f.seek(max(len(self.bom), pos))
            carry = b""
            while not stop.is_set():
                buf = f.read(1 << 20)
                if not buf:
                    break
                block = carry + buf
                offset = f.tell() - len(block)
                i = block.find(needle)
                while i >= 0:
                    if (offset + i) % unit == 0:
                        return offset + i
                    i = block.find(needle, i + 1)
                carry = block[-(len(needle) - 1) :] if len(needle) > 1 else b""
        return -1


class Reader(QDialog):
    def __init__(self, w, path, encoding=None):
        super().__init__(w)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.pages = Pages(path, encoding)
        self.setWindowTitle(t("Только чтение") + " · " + str(path))
        self.resize(960, 630)
        self.job = Job(self)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.page = QSpinBox()
        self.page.setRange(1, self.pages.count)
        self.page.setSuffix(f" / {self.pages.count}")
        self.codec = QComboBox()
        for key, title in ENCODINGS.items():
            self.codec.addItem(title, key)
        self.codec.setCurrentIndex(self.codec.findData(self.pages.encoding))
        self.codec.setDisabled(bool(self.pages.bom))
        self.query = QLineEdit()
        self.query.setMaxLength(4096)
        self.query.setPlaceholderText(t("Текст для поиска"))
        self.query.returnPressed.connect(self.find)
        self.query.textChanged.connect(self.reset_search)
        for name, action in (("‹", lambda: self.page.stepDown()), ("›", lambda: self.page.stepUp())):
            b = QPushButton(name)
            b.clicked.connect(action)
            row.addWidget(b)
        row.addWidget(self.page)
        row.addWidget(self.codec)
        row.addWidget(self.query, 1)
        for name, action in (("Найти", self.find), ("Отмена", self.cancel)):
            b = QPushButton(t(name))
            b.clicked.connect(action)
            row.addWidget(b)
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        self.body.setFont(w.editor_commands.font)
        self.body.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.body)
        self.info = QLabel()
        layout.addWidget(self.info)
        self.page.valueChanged.connect(self.load)
        self.codec.currentIndexChanged.connect(self.load)
        self.finished.connect(self.job.cancel)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.load()

    def reset_search(self):
        self.job.cancel()
        self.offset = 0

    def cancel(self):
        self.job.cancel()
        self.info.setText(t("Отмена"))

    def load(self):
        self.reset_search()
        self.pages.encoding = self.codec.currentData()
        self.display()

    def display(self, center=None):
        try:
            text, start, end = self.pages.read(self.page.value() - 1, center)
            self.body.setPlainText(text)
            self.info.setText(f"{t('Только чтение')}   ·   {start:,} – {end:,} / {self.pages.size:,} B")
            if center is not None:
                with self.pages.path.open("rb") as f:
                    f.seek(start)
                    before = f.read(center - start).decode(self.pages.encoding, "replace")
                cursor = self.body.textCursor()
                cursor.setPosition(len(before.replace("\r\n", "\n").encode("utf-16-le")) // 2)
                cursor.setPosition(
                    min(
                        cursor.position() + len(self.query.text().encode("utf-16-le")) // 2,
                        self.body.document().characterCount() - 1,
                    ),
                    QTextCursor.MoveMode.KeepAnchor,
                )
                self.body.setTextCursor(cursor)
                self.body.centerCursor()
        except OSError as e:
            self.info.setText(str(e))

    def find(self):
        text = self.query.text()
        if not text:
            return
        pages, offset = self.pages, self.offset
        self.info.setText(t("Поиск…"))

        def found(index):
            if index < 0:
                self.offset = 0
                self.info.setText(t("Текст не найден"))
                return
            self.page.blockSignals(True)
            self.page.setValue(index // PAGE + 1)
            self.page.blockSignals(False)
            self.display(index)
            self.offset = index + len(text.encode(pages.encoding))

        self.job.start(lambda stop: pages.find(text, offset, stop), found, self.info.setText)
