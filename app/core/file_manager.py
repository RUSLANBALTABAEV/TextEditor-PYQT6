"""Работа с документами. Сохранение всегда привязано к конкретному виджету."""
from pathlib import Path

from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from app.core.storage import atomic_write, encoded_text, fingerprint, read_text, same_path
from app.utils.constants import ENCODINGS, FILE_FILTERS

Button = QMessageBox.StandardButton


class FileManager:
    def __init__(self, editor):
        self.editor = editor

    def new_file(self):
        tab = self.editor.get_current_tab_data()
        if not tab or tab["modified"] or tab["file_path"]:
            self.editor.new_tab()
        self.editor.get_current_text_edit().setFocus()

    def opened(self, path, exclude=None):
        for tab in self.editor.tab_data.values():
            if tab is not exclude and tab["file_path"] and same_path(tab["file_path"], path):
                return tab
        return None

    def choose_encoding(self):
        label, ok = QInputDialog.getItem(self.editor, "Открыть в кодировке",
                                        "Кодировка файла", list(ENCODINGS.values()), 0, False)
        if ok:
            self.open_file(encoding=next(k for k, v in ENCODINGS.items() if v == label))

    def open_file(self, file_path=None, *, encoding=None, quiet=False):
        if not file_path:
            file_path, _ = QFileDialog.getOpenFileName(self.editor, "Открыть", "", FILE_FILTERS)
        if not file_path:
            return False
        try:
            path = Path(file_path).resolve()
            if not path.is_file():
                raise OSError(f"Обычный файл не найден — {path}")
            existing = self.opened(path)
            if existing:
                self.editor.tab_widget.setCurrentWidget(existing["text_edit"])
                return True
            data = path.read_bytes()
            content, encoding, bom, newline = read_text(data, encoding)
            self.editor.new_tab(str(path), content, encoding=encoding, bom=bom,
                                newline=newline, digest=fingerprint(data))
            return True
        except (OSError, ValueError, RuntimeError) as exc:
            if not quiet:
                QMessageBox.critical(self.editor, "Не удалось открыть файл", str(exc))
            return False

    def save_file(self, tab=None):
        tab = tab if tab is not None else self.editor.get_current_tab_data()
        if tab is None:
            return False
        if not tab["file_path"]:
            return self.save_as_file(tab)
        return self._save(tab, Path(tab["file_path"]))

    def save_as_file(self, tab=None, *, utf8=False):
        tab = tab if tab is not None else self.editor.get_current_tab_data()
        if tab is None:
            return False
        path, _ = QFileDialog.getSaveFileName(
            self.editor, "Сохранить как" + (" (UTF-8)" if utf8 else ""),
            tab["file_path"] or "", FILE_FILTERS)
        if not path:
            return False
        return self._save(tab, Path(path), utf8=utf8)

    def _save(self, tab, path, *, utf8=False):
        try:
            self.write_document(tab, path, utf8=utf8)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.critical(self.editor, "Не удалось сохранить файл", str(exc))
            return False
        self.editor.statusBar().showMessage(f"Сохранено • {tab['name']}", 2500)
        return True

    def write_document(self, tab, path, *, auto=False, utf8=False):
        path = path.resolve()
        if self.opened(path, exclude=tab):
            raise ValueError("Этот путь открыт в другой вкладке. Выберите другое имя.")
        existing = path.exists()
        if existing and not path.is_file():
            raise OSError(f"Путь не является обычным файлом — {path}")
        same = tab["file_path"] and same_path(tab["file_path"], path)
        previous = path.read_bytes() if existing else None
        if same and (previous is None or fingerprint(previous) != tab["digest"]):
            raise OSError("Файл изменён или удалён вне редактора. Сохраните копию под другим именем.")
        encoding, bom = ("utf-8", b"") if utf8 else (tab["encoding"], tab["bom"])
        if same and not tab["modified"] and not utf8:
            return
        try:
            data = encoded_text(tab, encoding, bom)
        except UnicodeEncodeError as exc:
            raise ValueError(f"Новые символы не помещаются в {ENCODINGS[encoding]}. "
                             "Выберите «Файл → Сохранить как UTF-8…».") from exc
        if auto and previous is not None:
            self.editor.autosave_manager.backup(path, previous)
        # Во время кодирования и резервирования файл могли изменить извне.
        if existing != path.exists() or (existing and path.read_bytes() != previous):
            raise OSError("Файл изменился во время записи. Сохраните отдельную копию.")
        atomic_write(path, data)
        tab.update(file_path=str(path), name=path.name, encoding=encoding, bom=bom,
                   digest=fingerprint(data), modified=False)
        tab["text_edit"].document().setModified(False)
        self.editor.refresh_tab(tab)
        self.editor.autosave_manager.remove_draft(tab)

    def print_file(self):
        edit = self.editor.get_current_text_edit()
        if edit is None:
            return
        printer = QPrinter()
        dialog = QPrintDialog(printer, self.editor)
        if dialog.exec() == QPrintDialog.DialogCode.Accepted:
            try:
                edit.print(printer)
            except (OSError, RuntimeError) as exc:
                QMessageBox.critical(self.editor, "Не удалось напечатать документ", str(exc))
