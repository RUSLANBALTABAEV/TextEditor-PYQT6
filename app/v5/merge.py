from pathlib import Path

from PyQt6.QtWidgets import QLabel, QPlainTextEdit, QSplitter, QVBoxLayout, QWidget

from app.core.storage import raw_text, read_text
from app.features.large import LIMIT
from app.i18n import t
from app.v5.common import button, dialog, row


def merge(w, tab):
    p = Path(tab["file_path"] or tab["recovered_path"])
    if not p.is_file() or p.stat().st_size > LIMIT:
        raise ValueError(str(p))
    local = raw_text(tab["text_edit"])
    disk = read_text(p.read_bytes(), tab["encoding"])[0]
    d, v = dialog(w, "Центр восстановления", 1050, 640)
    v.addWidget(QLabel(str(p)))
    split = QSplitter()
    v.addWidget(split, 1)
    out = QPlainTextEdit()
    out.setPlainText(local)
    for name, text in [("Основа", tab.get("base")), ("Локально", local), ("На диске", disk)]:
        if text is None:
            continue
        page = QWidget()
        layout = QVBoxLayout(page)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(text)
        layout.addWidget(QLabel(t(name)))
        layout.addWidget(view)

        def take(src=view):
            c = src.textCursor()
            if c.hasSelection():
                out.insertPlainText(c.selectedText().replace("\u2029", "\n"))

        layout.addWidget(button(d, "Вставить выделение", take))
        split.addWidget(page)
    v.addWidget(QLabel(t("Результат в новой вкладке")))
    v.addWidget(out, 1)
    row(v, button(d, "Новая вкладка", d.accept), button(d, "Отмена", d.reject))
    if d.exec():
        w.new_tab(content=raw_text(out), newline=tab["newline"])
        w.get_current_text_edit().document().setModified(True)
    d.deleteLater()
