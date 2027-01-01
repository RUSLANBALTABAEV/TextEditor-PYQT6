"""Основное окно. Состояние документа привязано к виджету, независимо от его позиции."""
import re
from pathlib import Path

from PyQt6.QtCore import QSettings, QTimer
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QTabWidget, QMessageBox)

from app.core.editor_commands import EditorCommands
from app.core.file_manager import FileManager
from app.core.session_manager import SessionManager
from app.core.storage import raw_text
from app.features.autosave import AutoSaveManager
from app.features.theme_manager import ThemeManager
from app.features.search_replace import SearchReplaceWidget
from app.ui.document import DocumentEdit
from app.ui.dialogs import configure_ui
from app.ui.menu import MenuManager
from app.ui.statusbar import StatusBarManager
from app.ui.toolbar import ToolbarManager
from app.utils.constants import APP_TITLE, AUTOSAVE_INTERVAL

Button = QMessageBox.StandardButton


class TextEditorApp(QMainWindow):
    def __init__(self, *, profile=None):
        configure_ui()
        super().__init__()
        self.setObjectName("TextEditorApp")
        self.setWindowTitle(APP_TITLE)
        self.resize(1160, 720)
        self.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[1] / "TextEditor.ico")))
        self.config_dir = Path(profile) if profile else Path.home() / ".texteditor" / "3.5"
        self.session_file = self.config_dir / "session.json"
        self.backup_dir = self.config_dir / "backups"
        self.draft_dir = self.config_dir / "drafts"
        self.settings = QSettings(str(self.config_dir / "window.ini"), QSettings.Format.IniFormat)
        self.tab_data = {}
        self.tab_counter = 0
        self.theme = "light"
        self.word_wrap = True
        self.remember_files = True
        self.auto_save_enabled = False
        self.auto_save_interval = AUTOSAVE_INTERVAL
        self.closing = False
        self.file_manager = FileManager(self)
        self.editor_commands = EditorCommands(self)
        self.session_manager = SessionManager(self)
        self.autosave_manager = AutoSaveManager(self)
        self.autosave_timer = self.autosave_manager.autosave_timer
        self.theme_manager = ThemeManager(self)
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.setMovable(True)
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setUsesScrollButtons(True)
        self.search_replace_widget = SearchReplaceWidget(self)
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tab_widget)
        layout.addWidget(self.search_replace_widget)
        self.setCentralWidget(central)
        self.menu_manager = MenuManager(self)
        self.menu_manager.create_menu()
        self.toolbar_manager = ToolbarManager(self)
        self.toolbar_manager.create_toolbar()
        self.statusbar_manager = StatusBarManager(self)
        self.stats_timer = QTimer(self)
        self.stats_timer.setSingleShot(True)
        self.stats_timer.timeout.connect(self.recount)
        self.tab_widget.tabCloseRequested.connect(self.close_tab)
        self.tab_widget.currentChanged.connect(self.on_tab_changed)
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.activated.connect(self.search_replace_widget.hide)
        self.session_manager.load_session()
        if self.draft_dir.is_dir() and next(self.draft_dir.glob("*.txt"), None):
            self.statusBar().showMessage("Есть аварийные черновики. Файл → Восстановить черновик…", 12000)
        geometry = self.settings.value("geometry")
        if geometry is not None:
            try:
                self.restoreGeometry(geometry)
            except TypeError:
                pass

    def new_tab(self, file_path=None, content=None, *, encoding="utf-8", bom=b"", newline="\n", digest=None):
        edit = DocumentEdit(self.theme_manager.get_theme_colors())
        self.editor_commands.setup_edit(edit)
        if content is not None:
            edit.setPlainText(content)
        edit.document().setModified(False)
        if file_path:
            name = Path(file_path).name
        else:
            self.tab_counter += 1
            name = f"Новый {self.tab_counter}"
        tab = dict(text_edit=edit, name=name, modified=False, file_path=file_path, encoding=encoding,
                   bom=bom, newline=newline, digest=digest, counts=None, draft=None)
        self.tab_data[edit] = tab
        edit.document().modificationChanged.connect(lambda changed: self.set_dirty(edit, changed))
        edit.textChanged.connect(lambda: self.queue_stats(edit))
        edit.cursorPositionChanged.connect(self.update_status)
        index = self.tab_widget.addTab(edit, name)
        self.tab_widget.setCurrentWidget(edit)
        self.refresh_tab(tab)
        edit.setFocus()
        return index

    def set_dirty(self, edit, changed):
        tab = self.tab_data.get(edit)
        if tab:
            tab["modified"] = bool(changed)
            self.refresh_tab(tab)

    def refresh_tab(self, tab):
        edit = tab["text_edit"]
        index = self.tab_widget.indexOf(edit)
        if index >= 0:
            title = tab["name"] + (" *" if tab["modified"] else "")
            self.tab_widget.setTabText(index, title.replace("&", "&&"))
            self.tab_widget.setTabToolTip(index, tab["file_path"] or "Новый документ")
            if self.get_current_text_edit() is edit:
                self.setWindowTitle(f"{title} — {APP_TITLE}")
                self.update_status()

    def get_current_text_edit(self):
        return self.tab_widget.currentWidget()

    def get_tab_data(self, index):
        return self.tab_data.get(self.tab_widget.widget(index))

    def get_current_tab_data(self):
        return self.tab_data.get(self.get_current_text_edit())

    def on_tab_changed(self, index):
        tab = self.get_tab_data(index)
        if tab:
            self.refresh_tab(tab)
            if not tab["counts"]:
                self.stats_timer.start(0)

    def queue_stats(self, edit):
        if edit in self.tab_data:
            self.tab_data[edit]["counts"] = None
            if edit is self.get_current_text_edit():
                self.stats_timer.start(180)

    def recount(self):
        tab = self.get_current_tab_data()
        if tab and tab["counts"] is None:
            text = raw_text(tab["text_edit"])
            tab["counts"] = (len(text.split()), len(text))
            self.update_status()

    def update_status(self):
        self.statusbar_manager.update_status()

    def show_search(self):
        self.search_replace_widget.show_search()

    def show_replace(self):
        self.search_replace_widget.show_replace()

    def confirm(self, tab):
        if not tab["modified"]:
            return True
        reply = QMessageBox.question(self, "Сохранение",
            f"Сохранить изменения в документе «{tab['name']}»?",
            Button.Yes | Button.No | Button.Cancel, Button.Cancel)
        if reply == Button.Yes:
            return self.file_manager.save_file(tab)
        return reply == Button.No

    def close_current_tab(self):
        self.close_tab(self.tab_widget.currentIndex())

    def close_tab(self, index):
        tab = self.get_tab_data(index)
        if not tab or self.closing:
            return
        self.closing = True
        try:
            if not self.confirm(tab):
                return
            self.autosave_manager.remove_draft(tab)
            edit = tab["text_edit"]
            del self.tab_data[edit]
            self.tab_widget.removeTab(self.tab_widget.indexOf(edit))
            edit.deleteLater()
            if not self.tab_widget.count():
                self.new_tab()
            self.get_current_text_edit().setFocus()
        finally:
            self.closing = False

    def closeEvent(self, event):
        event.ignore()
        if self.closing:
            return
        self.closing = True
        try:
            for i in range(self.tab_widget.count()):
                tab = self.get_tab_data(i)
                if not self.confirm(tab):
                    self.tab_widget.setCurrentIndex(i)
                    return
            if not self.session_manager.save_session():
                if QMessageBox.question(self, "Выход", "Закрыть без сохранения настроек?",
                                        Button.Yes | Button.No, Button.No) != Button.Yes:
                    return
            for tab in self.tab_data.values():
                self.autosave_manager.remove_draft(tab)
            self.settings.setValue("geometry", self.saveGeometry())
            self.autosave_timer.stop()
            event.accept()
        finally:
            self.closing = False

    def clear_history(self):
        answer = QMessageBox.question(self, "Очистка копий",
            f"Удалить резервные копии и аварийные черновики {APP_TITLE}? "
            "Исходные файлы и открытые вкладки сохранятся.",
            Button.Yes | Button.No, Button.No)
        if answer != Button.Yes:
            return
        try:
            for folder, pattern in ((self.draft_dir, r"[0-9a-f]{32}\.txt"),
                                    (self.backup_dir, r"[0-9a-f]{16}_\d+_[0-9a-f]{12}_.+\.bak")):
                if folder.is_dir() and not folder.is_symlink():
                    for path in folder.iterdir():
                        if path.is_file() and re.fullmatch(pattern, path.name):
                            path.unlink()
            self.statusBar().showMessage("Локальные копии очищены", 3000)
        except OSError as exc:
            QMessageBox.critical(self, "Не удалось очистить копии", str(exc))
