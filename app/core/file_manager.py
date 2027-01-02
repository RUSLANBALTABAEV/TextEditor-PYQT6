"""Работа с документами. Сохранение всегда привязано к конкретному виджету."""

from pathlib import Path
from tempfile import TemporaryDirectory
from app.i18n import t
from app.features.coding import configure_mode
from app.features.large import LIMIT
from PyQt6.QtGui import QTextDocument

from PyQt6.QtPrintSupport import QPrinter, QPrintDialog, QPrintPreviewDialog
from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from app.core.storage import (
    track_original,
    atomic_write,
    encoded_text,
    fingerprint,
    read_text,
    same_path,
    raw_text,
)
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

    def select_tab(self, tab):
        w = self.editor
        edit = tab["text_edit"]
        if w.tools5.projects:
            if not w.tab_widget.isTabVisible(w.tab_widget.indexOf(edit)):
                w.tools5.projects.view(edit)
                return
            w.tools5.projects.active = None
        w.tab_widget.setCurrentWidget(edit)
        edit.setFocus()

    def opened(self, path, exclude=None):
        for tab in self.editor.tab_data.values():
            if tab is not exclude and tab["file_path"] and same_path(tab["file_path"], path):
                return tab
        return None

    def filters(self):
        return FILE_FILTERS.replace("Текстовые файлы", t("Текстовые файлы")).replace(
            "Все файлы", t("Все файлы")
        )

    def open_many(self):
        paths, _ = QFileDialog.getOpenFileNames(self.editor, t("Открыть"), "", self.filters())
        self.editor.open_paths(paths)

    def save_all(self):
        w = self.editor
        current = w.get_current_text_edit()
        for i in range(w.tab_widget.count()):
            tab = w.get_tab_data(i)
            if tab["modified"]:
                w.tab_widget.setCurrentWidget(tab["text_edit"])
                if not self.save_file(tab):
                    return False
        if current in w.tab_data:
            w.tab_widget.setCurrentWidget(current)
        return True

    def choose_encoding(self):
        label, ok = QInputDialog.getItem(
            self.editor, t("Открыть в кодировке…"), t("Кодировка файла"), list(ENCODINGS.values()), 0, False
        )
        if ok:
            self.open_file(encoding=next(k for k, v in ENCODINGS.items() if v == label))

    def open_file(self, file_path=None, *, encoding=None, quiet=False):
        if not file_path:
            file_path, _ = QFileDialog.getOpenFileName(self.editor, t("Открыть"), "", self.filters())
        if not file_path:
            return False
        try:
            path = Path(file_path).resolve()
            if not path.is_file():
                raise OSError(t("Обычный файл не найден — {}", path))
            existing = self.opened(path)
            if existing:
                self.select_tab(existing)
                if not quiet:
                    self.editor.note_recent(path)
                return True
            if path.stat().st_size > LIMIT:
                if quiet:
                    return False
                self.editor.space.reader(path, encoding)
                self.editor.note_recent(path)
                return True
            data = path.read_bytes()
            content, encoding, bom, newline = read_text(data, encoding)
            self.editor.new_tab(
                str(path), content, encoding=encoding, bom=bom, newline=newline, digest=fingerprint(data)
            )
            track_original(self.editor.get_current_tab_data(), data)
            if not quiet:
                self.editor.note_recent(path)
            return True
        except (OSError, ValueError, RuntimeError) as exc:
            if not quiet:
                QMessageBox.critical(self.editor, t("Не удалось открыть файл"), str(exc))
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
            self.editor,
            t("Сохранить как UTF-8…" if utf8 else "Сохранить как…"),
            tab["file_path"] or "",
            self.filters(),
        )
        if not path:
            return False
        return self._save(tab, Path(path), utf8=utf8)

    def _save(self, tab, path, *, utf8=False):
        try:
            self.write_document(tab, path, utf8=utf8)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.critical(self.editor, t("Не удалось сохранить файл"), str(exc))
            return False
        self.editor.statusBar().showMessage(f"{t('Сохранено')} • {tab['name']}", 2500)
        return True

    def write_document(self, tab, path, *, auto=False, utf8=False):
        path = path.resolve()
        if self.opened(path, exclude=tab):
            raise ValueError(t("Этот путь открыт в другой вкладке. Выберите другое имя."))
        existing = path.exists()
        if existing and not path.is_file():
            raise OSError(t("Путь не является обычным файлом — {}", path))
        same = tab["file_path"] and same_path(tab["file_path"], path)
        if existing and path.stat().st_size > LIMIT:
            raise OSError(t("Только чтение"))
        previous = path.read_bytes() if existing else None
        if same and (previous is None or fingerprint(previous) != tab["digest"]):
            raise OSError(t("Файл изменён или удалён вне редактора. Сохраните копию под другим именем."))
        encoding, bom = ("utf-8", b"") if utf8 else (tab["encoding"], tab["bom"])
        if same and not tab["modified"] and not utf8:
            return
        try:
            data = encoded_text(tab, encoding, bom)
        except UnicodeEncodeError as exc:
            raise ValueError(
                t("Новые символы не помещаются в {}. Сохраните как UTF-8.", ENCODINGS[encoding])
            ) from exc
        if (auto or self.editor.keep_versions) and previous is not None:
            self.editor.autosave_manager.backup(path, previous)
        # Во время кодирования и резервирования файл могли изменить извне.
        if existing != path.exists() or (existing and path.read_bytes() != previous):
            raise OSError(t("Файл изменился во время записи. Сохраните отдельную копию."))
        atomic_write(path, data)
        if not auto:
            self.editor.note_recent(path)
        tab.pop("untitled", None)
        self.editor.recovery.forget(tab)
        tab.update(
            file_path=str(path),
            name=path.name,
            encoding=encoding,
            bom=bom,
            digest=fingerprint(data),
            modified=False,
        )
        track_original(tab, data)
        tab["text_edit"].document().setModified(False)
        tab.pop("conflict", None)
        configure_mode(tab["text_edit"], path.name)
        self.editor.space.watch()
        self.editor.space.sync()
        self.editor.refresh_tab(tab)
        self.editor.autosave_manager.remove_draft(tab)

    def print_document(self):
        # No gutter, search marks, dark theme, or selected-text clipping in the output.
        edit = self.editor.get_current_text_edit()
        doc = QTextDocument()
        doc.setDefaultFont(self.editor.editor_commands.base_font)
        options = doc.defaultTextOption()
        options.setTabStopDistance(edit.tabStopDistance())
        doc.setDefaultTextOption(options)
        doc.setPlainText(raw_text(edit))
        return doc

    def print_file(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialog = QPrintDialog(printer, self.editor)
        try:
            if dialog.exec() == QPrintDialog.DialogCode.Accepted:
                self.print_document().print(printer)
        except (OSError, RuntimeError) as exc:
            QMessageBox.critical(self.editor, t("Не удалось напечатать документ"), str(exc))
        finally:
            dialog.deleteLater()

    def preview(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        doc = self.print_document()
        dialog = QPrintPreviewDialog(printer, self.editor)
        dialog.setWindowTitle(t("Предпросмотр печати…"))
        dialog.resize(850, 690)
        dialog.paintRequested.connect(doc.print)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def export_pdf(self, path=None):
        if not path:
            suggestion = Path(self.editor.get_current_tab_data()["name"]).stem + ".pdf"
            path, _ = QFileDialog.getSaveFileName(
                self.editor, t("Экспорт в PDF…"), suggestion, "PDF (*.pdf)"
            )
        if not path:
            return False
        try:
            path = Path(path)
            if path.suffix.lower() != ".pdf":
                path = Path(str(path) + ".pdf")
                if path.exists():
                    raise ValueError(t("Недопустимый путь PDF"))
            if self.opened(path) or path.is_symlink():
                raise ValueError(t("Недопустимый путь PDF"))
            with TemporaryDirectory() as tmp:
                target = Path(tmp) / "print.pdf"
                printer = QPrinter(QPrinter.PrinterMode.HighResolution)
                printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
                printer.setOutputFileName(str(target))
                self.print_document().print(printer)
                del printer
                data = target.read_bytes()
                if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                    raise ValueError(t("Не удалось создать PDF"))
                atomic_write(path, data)
            self.editor.statusBar().showMessage(f"{t('Сохранено')} • {path.name}", 3500)
            return True
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.critical(self.editor, t("Не удалось создать PDF"), str(exc))
            return False
