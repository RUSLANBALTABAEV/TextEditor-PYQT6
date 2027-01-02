"""Small reusable dialogs, using the existing theme and translations."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from app.i18n import t


def guard(w, fn):
    def call(*_):
        try:
            return fn()
        except Exception as e:
            QMessageBox.warning(w, t("Ошибка"), str(e))

    return call


def dialog(w, title, width=720, height=470):
    d = QDialog(w)
    d.setWindowTitle(t(title))
    d.resize(width, height)
    return d, QVBoxLayout(d)


def row(layout, *items):
    r = QHBoxLayout()
    for x in items:
        r.addWidget(x)
    layout.addLayout(r)
    return r


def button(w, name, fn):
    b = QPushButton(t(name))
    b.setAutoDefault(False)
    b.clicked.connect(guard(w, fn))
    return b


def ask(w, msg):
    b = QMessageBox.StandardButton
    return QMessageBox.question(w, "TextEditor", msg, b.Yes | b.No, b.No) == b.Yes


def show_text(w, title, content):
    d, v = dialog(w, title)
    view = QPlainTextEdit()
    view.setPlainText(content)
    view.setReadOnly(True)
    v.addWidget(view)
    row(
        v,
        button(d, "Скопировать", lambda: QApplication.clipboard().setText(content)),
        button(d, "Закрыть", d.accept),
    )
    d.exec()
    d.deleteLater()


class Picker(QDialog):
    def __init__(self, w, title, items=()):
        super().__init__(w)
        self.setWindowTitle(t(title))
        self.resize(740, 460)
        self.box = QVBoxLayout(self)
        self.query = QLineEdit()
        self.query.setPlaceholderText(t("Поиск…"))
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        self.box.addWidget(self.query)
        self.box.addWidget(self.list)
        self.info = QLabel()
        self.box.addWidget(self.info)
        self.query.textChanged.connect(self.filter)
        self.query.returnPressed.connect(self.accept)
        self.list.itemActivated.connect(self.accept)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.box.addWidget(self.buttons)
        self.set_items(items)

    def set_items(self, items):
        self.items = list(items)
        self.index = [label.casefold() for label, value in self.items]
        self.filter()

    def filter(self):
        q = self.query.text().casefold().split()
        self.visible = [i for i, s in enumerate(self.index) if all(word in s for word in q)]
        self.list.clear()
        self.list.addItems([self.items[i][0] for i in self.visible[:500]])
        self.list.setCurrentRow(0)
        self.info.setText(f"{min(500, len(self.visible))} / {len(self.visible)}")

    def selected(self):
        i = self.list.currentRow()
        if i >= 0:
            return self.items[self.visible[i]][1]

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.query.hasFocus():
            self.list.setCurrentRow(
                max(
                    0,
                    min(
                        self.list.count() - 1,
                        self.list.currentRow() + (1 if e.key() == Qt.Key.Key_Down else -1),
                    ),
                )
            )
        else:
            super().keyPressEvent(e)

    def pick(self):
        try:
            if self.exec():
                return self.selected()
        finally:
            self.deleteLater()
