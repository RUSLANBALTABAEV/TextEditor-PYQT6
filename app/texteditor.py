"""Основное окно. Состояние документа привязано к виджету, независимо от его позиции."""

import re
from app.features.workbench import Workspace
from app.features.extensions import Extensions
from app.features.coding import configure_mode
from pathlib import Path

from PyQt6.QtCore import QSettings, QTimer, Qt
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QInputDialog,
    QMainWindow,
    QToolButton,
    QTabBar,
    QWidget,
    QVBoxLayout,
    QTabWidget,
    QMessageBox,
)

from app.core.editor_commands import EditorCommands
from app.core.file_manager import FileManager
from app.core.session_manager import SessionManager
from app.core.storage import raw_text
from app.features.autosave import AutoSaveManager
from app.features.theme_manager import ThemeManager
from app.features.search_replace import SearchReplaceWidget
from app.ui.document import DocumentEdit, accept_files
from app.ui.preferences import Preferences
from app.features.recovery import Recovery
from app.i18n import t, use_language
from app.v5.editions import NAMES, edition, MAJOR
from app.ui.dialogs import configure_ui
from app.ui.menu import MenuManager
from app.ui.statusbar import StatusBarManager
from app.ui.toolbar import ToolbarManager
from app.utils.constants import APP_TITLE, AUTOSAVE_INTERVAL

Button = QMessageBox.StandardButton


class TextEditorApp(QMainWindow):
    def __init__(self, *, profile=None, safe=False):
        configure_ui()
        super().__init__()
        self.setObjectName("TextEditorApp")
        self.setWindowTitle(APP_TITLE)
        screen = self.screen().availableGeometry()
        self.resize(min(1160, screen.width() - 40), min(720, screen.height() - 60))
        self.setAcceptDrops(True)
        self.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[1] / "TextEditor.ico")))
        self.config_dir = Path(profile) if profile else Path.home() / ".texteditor" / str(MAJOR)
        self.tier = edition(self.config_dir)
        self.session_file = self.config_dir / "session.json"
        self.backup_dir = self.config_dir / "backups"
        self.draft_dir = self.config_dir / "drafts"
        self.settings = QSettings(str(self.config_dir / "window.ini"), QSettings.Format.IniFormat)
        self.keep_versions = False
        self.safe = safe
        self.extensions = Extensions(self, safe)
        self.tab_data = {}
        self.tab_counter = 0
        self.theme = "system"
        self.language = "ru"
        self.tab_size = 4
        self.newline = "\n"
        self.recent_files = []
        self.closed_tabs = []
        self.remember_recent = True
        self.show_toolbar = True
        self.show_numbers = True
        self.recovery_enabled = True
        self.recovery = Recovery(self)
        self.was_maximized = False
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
        self.tab_widget.setTabsClosable(False)
        self.tab_widget.setMovable(True)
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setUsesScrollButtons(True)
        self.search_replace_widget = SearchReplaceWidget(self)
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.space = Workspace(self, layout)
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
        self.escape.activated.connect(self.escape_pressed)
        bar = self.tab_widget.tabBar()
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        bar.customContextMenuRequested.connect(self.show_tab_menu)
        QApplication.styleHints().colorSchemeChanged.connect(self.system_theme_changed)
        from app.v5.ui import Tools

        self.tools5 = Tools(self)
        self.session_manager.load_session()
        self.tools5.ready()
        if self.draft_dir.is_dir() and next(self.draft_dir.glob("*.txt"), None):
            self.statusBar().showMessage(
                t("Есть аварийные черновики. Файл → Восстановить черновик…"), 12000
            )
        geometry = self.settings.value("geometry")
        if geometry is not None:
            try:
                self.restoreGeometry(geometry)
            except TypeError:
                pass

    def new_tab(
        self, file_path=None, content=None, *, encoding="utf-8", bom=b"", newline=None, digest=None
    ):
        edit = DocumentEdit(self.theme_manager.get_theme_colors())
        edit.zoom_requested.connect(self.editor_commands._zoom)
        edit.paths_dropped.connect(self.open_paths)
        self.editor_commands.setup_edit(edit)
        if content is not None:
            edit.setPlainText(content)
        edit.document().setModified(False)
        if file_path:
            name = Path(file_path).name
        else:
            self.tab_counter += 1
            name = f"{t('Новый')} {self.tab_counter}"
        tab = dict(
            text_edit=edit,
            name=name,
            modified=False,
            file_path=file_path,
            encoding=encoding,
            bom=bom,
            newline=newline or self.newline,
            digest=digest,
            counts=None,
            draft=None,
        )
        if not file_path:
            tab["untitled"] = self.tab_counter
        self.tab_data[edit] = tab
        configure_mode(edit, name)
        edit.document().modificationChanged.connect(lambda changed: self.set_dirty(edit, changed))
        edit.textChanged.connect(lambda: self.queue_stats(edit))
        if self.tools5.analysis:
            edit.cursorPositionChanged.connect(lambda: self.tools5.analysis.highlight(edit))
            edit.textChanged.connect(self.tools5.analysis.schedule)
            edit.verticalScrollBar().valueChanged.connect(
                lambda _: self.space.markdown and self.space.markdown.sync(edit)
            )
        edit.cursorPositionChanged.connect(self.update_status)
        index = self.tab_widget.addTab(edit, name)
        bar = self.tab_widget.tabBar()
        close = QToolButton(bar)
        close.setObjectName("tabClose")
        close.setText("×")
        close.setFixedSize(20, 20)
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(lambda: self.close_tab(self.tab_widget.indexOf(edit)))
        tab["close_button"] = close
        bar.setTabButton(index, QTabBar.ButtonPosition.RightSide, close)
        self.tab_widget.setCurrentWidget(edit)
        self.refresh_tab(tab)
        edit.setFocus()
        if file_path:
            self.space.watch()
        return self.tab_widget.indexOf(edit)

    def set_dirty(self, edit, changed):
        tab = self.tab_data.get(edit)
        if tab:
            changed = changed or tab.get("format_dirty", False)
            tab["modified"] = bool(changed)
            if not changed:
                self.recovery.forget(tab)
                self.autosave_manager.remove_draft(tab)
            self.refresh_tab(tab)

    def refresh_tab(self, tab):
        edit = tab["text_edit"]
        index = self.tab_widget.indexOf(edit)
        if index >= 0:
            title = tab["name"] + (" *" if tab["modified"] else "")
            if "close_button" in tab:
                tab["close_button"].setToolTip(t("Закрыть вкладку") + " · " + tab["name"])
                tab["close_button"].setAccessibleName(t("Закрыть вкладку") + " " + tab["name"])
            if self.tools5.projects:
                right = self.tools5.projects.right
                for i in range(right.count()):
                    if right.widget(i).origin is edit:
                        right.setTabText(i, title)
            label = ("◆ " if tab.get("pinned") else "") + title
            self.tab_widget.setTabText(index, label.replace("&", "&&"))
            self.tab_widget.setTabToolTip(index, tab["file_path"] or t("Новый документ"))
            if self.get_current_text_edit() is edit:
                self.setWindowTitle(
                    f"{title} — {APP_TITLE} · {NAMES[self.tier]}"
                    + (" · " + t("Безопасный режим") if self.safe else "")
                )
                self.update_status()

    def right_view(self):
        projects = getattr(getattr(self, "tools5", None), "projects", None)
        if projects and projects.active and projects.active.origin in self.tab_data:
            return projects.active

    def get_current_text_edit(self):
        if v := self.right_view():
            return v.origin
        return self.tab_widget.currentWidget()

    def get_tab_data(self, index):
        return self.tab_data.get(self.tab_widget.widget(index))

    def get_current_tab_data(self):
        return self.tab_data.get(self.get_current_text_edit())

    def on_tab_changed(self, index):
        if self.tools5.projects:
            self.tools5.projects.active = None
        if self.tools5.analysis:
            self.tools5.analysis.schedule()
        tab = self.get_tab_data(index)
        if tab:
            self.refresh_tab(tab)
            self.space.sync()
            self.search_replace_widget.schedule()
            if not tab["counts"]:
                self.stats_timer.start(0)

    def queue_stats(self, edit):
        if edit in self.tab_data:
            if self.space.markdown and edit is self.get_current_text_edit():
                self.space.markdown.timer.start(200)
            self.tab_data[edit]["counts"] = None
            self.tab_data[edit].pop("snapshot_revision", None)
            self.search_replace_widget.schedule()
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
        reply = QMessageBox.question(
            self,
            t("Сохранение"),
            t("Сохранить изменения в документе «{}»?", tab["name"]),
            Button.Yes | Button.No | Button.Cancel,
            Button.Cancel,
        )
        if reply == Button.Yes:
            return self.file_manager.save_file(tab)
        return reply == Button.No

    def close_current_tab(self):
        self.close_tab(self.tab_widget.indexOf(self.get_current_text_edit()))

    def close_tab(self, index):
        tab = self.get_tab_data(index)
        if not tab or self.closing:
            return
        if tab.get("pinned"):
            self.statusBar().showMessage(t("Сначала открепите вкладку."), 3000)
            return False
        self.closing = True
        try:
            if not self.confirm(tab):
                return False
            self.autosave_manager.remove_draft(tab)
            self.recovery.forget(tab)
            edit = tab["text_edit"]
            # Only paths and cursor positions are retained for named files.
            # A discarded untitled tab can be restored from RAM until exit.
            if tab["file_path"] or tab["modified"]:
                self.closed_tabs.append(
                    (
                        tab["file_path"],
                        tab["encoding"],
                        edit.textCursor().position(),
                        raw_text(edit) if not tab["file_path"] else None,
                        tab["newline"],
                    )
                )
                self.closed_tabs = self.closed_tabs[-12:]
            self.tools5.detaching(edit)
            del self.tab_data[edit]
            self.tab_widget.removeTab(self.tab_widget.indexOf(edit))
            tab["close_button"].deleteLater()
            edit.deleteLater()
            self.space.watch()
            if not self.tab_widget.count():
                self.new_tab()
            self.get_current_text_edit().setFocus()
            self.search_replace_widget.schedule()
            return True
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
                if (
                    QMessageBox.question(
                        self,
                        t("Выход"),
                        t("Закрыть без сохранения настроек?"),
                        Button.Yes | Button.No,
                        Button.No,
                    )
                    != Button.Yes
                ):
                    return
            for tab in self.tab_data.values():
                self.autosave_manager.remove_draft(tab)
                self.recovery.forget(tab)
            self.tools5.shutdown()
            self.recovery.timer.stop()
            self.closed_tabs.clear()
            if self.isFullScreen():
                self.toggle_fullscreen()
            self.settings.setValue("geometry", self.saveGeometry())
            self.autosave_timer.stop()
            event.accept()
        finally:
            self.closing = False

    def clear_history(self):
        answer = QMessageBox.question(
            self,
            t("Очистка копий"),
            t("Удалить резервные копии, черновики и аварийные снимки? Открытые документы сохранятся."),
            Button.Yes | Button.No,
            Button.No,
        )
        if answer != Button.Yes:
            return
        try:
            for tab in self.tab_data.values():
                self.recovery.forget(tab)
                self.autosave_manager.remove_draft(tab)
            self.closed_tabs.clear()
            for folder, pattern in (
                (self.recovery.folder, r"[0-9a-f]{32}\.json"),
                (self.draft_dir, r"[0-9a-f]{32}\.txt"),
                (self.backup_dir, r"[0-9a-f]{16}_\d+_[0-9a-f]{12}_.+\.bak"),
            ):
                if folder.is_dir() and not folder.is_symlink():
                    for path in folder.iterdir():
                        if path.is_file() and re.fullmatch(pattern, path.name):
                            path.unlink()
            self.statusBar().showMessage(t("Локальные копии очищены"), 3000)
        except OSError as exc:
            QMessageBox.critical(self, t("Не удалось очистить копии"), str(exc))

    def apply_preferences(self):
        use_language(self.language)
        self.menu_manager.translate()
        self.tools5.translate()
        self.search_replace_widget.translate()
        self.toolbar_manager.toolbar.setWindowTitle(t("Инструменты"))
        self.toolbar_manager.toolbar.setVisible(self.show_toolbar)
        self.space.translate()
        self.menu_manager.versions_action.setChecked(self.keep_versions)
        self.menu_manager.history_action.setChecked(self.remember_files)
        self.menu_manager.wrap_action.setChecked(self.word_wrap)
        self.theme_manager.apply_theme()
        self.editor_commands.refresh_all()
        self.autosave_manager.sync()
        self.recovery.sync()
        for tab in self.tab_data.values():
            if tab.get("untitled"):
                tab["name"] = f"{t('Новый')} {tab['untitled']}"
            self.refresh_tab(tab)

    def preferences(self):
        dialog = Preferences(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def system_theme_changed(self, scheme):
        if self.theme == "system":
            self.theme_manager.apply_theme()

    def toggle_fullscreen(self):
        if not self.isFullScreen():
            self.was_maximized = self.isMaximized()
            self.showFullScreen()
        elif self.was_maximized:
            self.showMaximized()
        else:
            self.showNormal()
        self.menu_manager.fullscreen.setChecked(self.isFullScreen())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "search_replace_widget"):
            self.search_replace_widget.set_compact(event.size().width() < 650)
        if hasattr(self, "statusbar_manager"):
            self.statusbar_manager.fit(event.size().width())

    def escape_pressed(self):
        if getattr(self.space.focused(), "multi", None):
            self.space.focused().multi.clear()
        elif not self.search_replace_widget.isHidden():
            self.search_replace_widget.hide()
        elif self.isFullScreen():
            self.toggle_fullscreen()

    def note_recent(self, path):
        if self.remember_recent:
            path = str(path)
            self.recent_files = [path] + [p for p in self.recent_files if Path(p) != Path(path)][:11]

    def clear_recent(self):
        self.recent_files.clear()
        self.session_manager.save_session()

    def dragEnterEvent(self, event):
        accept_files(event)

    def dropEvent(self, event):
        self.open_paths(accept_files(event))

    def open_paths(self, paths):
        initial = self.get_current_tab_data() if self.tab_widget.count() == 1 else None
        success = False
        for path in paths:
            if self.file_manager.open_file(path):
                success = True
        if (
            success
            and initial
            and not initial["file_path"]
            and not initial["modified"]
            and not initial.get("pinned")
            and initial["text_edit"].document().isEmpty()
            and self.tab_widget.count() > 1
            and initial["text_edit"] is not self.get_current_text_edit()
        ):
            self.close_tab(self.tab_widget.indexOf(initial["text_edit"]))
        return success

    def show_tab_menu(self, pos):
        bar = self.tab_widget.tabBar()
        menu = self.menu_manager.tab_menu(self.tab_widget.widget(bar.tabAt(pos)))
        try:
            menu.exec(bar.mapToGlobal(pos))
        finally:
            menu.deleteLater()

    def duplicate(self, edit):
        tab = self.tab_data[edit]
        self.new_tab(content=raw_text(edit), newline=tab["newline"])
        self.get_current_text_edit().document().setModified(True)

    def close_others(self, keep):
        for edit in list(self.tab_data):
            if (
                edit is not keep
                and not self.tab_data[edit].get("pinned")
                and not self.close_tab(self.tab_widget.indexOf(edit))
            ):
                return False
        return True

    @staticmethod
    def set_position(edit, position):
        if type(position) is int:
            cursor = edit.textCursor()
            cursor.setPosition(max(0, min(position, edit.document().characterCount() - 1)))
            edit.setTextCursor(cursor)

    def reopen_tab(self):
        if not self.closed_tabs:
            self.statusBar().showMessage(t("Нет закрытых вкладок"), 3000)
            return False
        path, encoding, pos, text, eol = self.closed_tabs.pop()
        if path:
            if not self.file_manager.open_file(path, encoding=encoding):
                return False
        else:
            self.new_tab(content=text, newline=eol)
            self.get_current_text_edit().document().setModified(True)
        self.set_position(self.get_current_text_edit(), pos)
        return True

    def goto_line(self):
        edit = self.get_current_text_edit()
        line, ok = QInputDialog.getInt(
            self,
            t("Перейти к строке…"),
            t("Номер строки"),
            edit.textCursor().blockNumber() + 1,
            1,
            edit.blockCount(),
        )
        if ok:
            block = edit.document().findBlockByNumber(line - 1)
            if block.isValid():
                self.set_position(edit, block.position())
                edit.centerCursor()
                edit.setFocus()
