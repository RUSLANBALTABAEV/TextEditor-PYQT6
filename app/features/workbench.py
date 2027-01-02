"""Document operations for split views, folders, saved versions and external changes."""

from pathlib import Path
import json
from datetime import datetime
from PyQt6.QtCore import QObject, Qt, QTimer, QFileSystemWatcher
from PyQt6.QtGui import QFileSystemModel
from PyQt6.QtWidgets import (
    QDockWidget,
    QTreeView,
    QHBoxLayout,
    QWidget,
    QLabel,
    QPushButton,
    QDialog,
    QFileDialog,
    QMessageBox,
    QVBoxLayout,
    QListWidget,
    QPlainTextEdit,
    QSplitter,
)

from app.features.coding import MarkdownDock, check_json
from app.features.large import LIMIT, Reader
from app.ui.document import DocumentEdit
from app.core.storage import track_original, raw_text, read_text, atomic_write, fingerprint
from app.ui.folder_search import FolderSearch
from app.i18n import t, LANGUAGES
from app.features.theme_manager import THEMES

FIELDS = (
    "theme",
    "language",
    "show_numbers",
    "show_toolbar",
    "word_wrap",
    "tab_size",
    "newline",
    "remember_files",
    "remember_recent",
    "auto_save_interval",
    "recovery_enabled",
    "keep_versions",
)


def portable(w):
    return {**{name: getattr(w, name) for name in FIELDS}, "font": w.editor_commands.base_font.toString()}


def apply_import(w, obj):
    if not isinstance(obj, dict):
        raise ValueError(t("Ошибка"))
    values = portable(w)
    for key, old in values.items():
        if key not in obj:
            continue
        data = obj[key]
        if type(old) is not type(data):
            raise ValueError(key)
        values[key] = data
    if (
        values["theme"] not in (*THEMES, "system")
        or values["language"] not in LANGUAGES
        or values["newline"] not in ("\r\n", "\n")
        or not 1 <= values["tab_size"] <= 16
        or not 60000 <= values["auto_save_interval"] <= 86400000
    ):
        raise ValueError(t("Ошибка"))
    w.editor_commands.restore_font(values.pop("font"))
    for key, val in values.items():
        setattr(w, key, val)
    if not w.remember_recent:
        w.recent_files.clear()
    w.apply_preferences()
    w.session_manager.save_session()


class Workspace(QObject):
    def __init__(self, w, layout):
        super().__init__(w)
        self.w = w
        self.second = self.root = self.explorer = self.markdown = None
        self.watcher = QFileSystemWatcher(self)
        self.check = QTimer(self)
        self.check.setSingleShot(True)
        self.check.timeout.connect(self.disk_status)
        self.watcher.fileChanged.connect(self.changed)
        self.watcher.directoryChanged.connect(self.changed)
        self.bar = QWidget()
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(12, 6, 12, 6)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        row.addWidget(self.notice, 1)
        self.labels = []
        for name, slot in (
            ("Перечитать", self.reload),
            ("Сравнить", self.compare_disk),
            ("Сохранить копию", w.file_manager.save_as_file),
            ("×", self.bar.hide),
        ):
            b = QPushButton()
            self.labels.append((b, name))
            b.clicked.connect(lambda _, f=slot: f())
            row.addWidget(b)
        self.bar.hide()
        layout.addWidget(self.bar)
        self.splitter = QSplitter()
        self.splitter.setChildrenCollapsible(False)
        w.tab_widget.setMinimumSize(140, 110)
        self.splitter.addWidget(w.tab_widget)
        layout.addWidget(self.splitter, 1)

    def translate(self):
        for b, label in self.labels:
            b.setText(t(label))
        if self.explorer and self.root:
            self.explorer.setWindowTitle(t("Папка") + "  ·  " + self.root.name)
        self.disk_status()

    def focused(self):
        if self.second is not None and self.second.hasFocus():
            return self.second
        return self.w.right_view() or self.w.get_current_text_edit()

    def split(self, horizontal=True):
        mode = Qt.Orientation.Horizontal if horizontal else Qt.Orientation.Vertical
        if self.second is not None and self.splitter.orientation() == mode:
            self.second.hide()
            self.second.deleteLater()
            self.second = None
            self.w.get_current_text_edit().setFocus()
            return
        self.splitter.setOrientation(mode)
        if self.second is None:
            edit = DocumentEdit(self.w.theme_manager.get_theme_colors())
            edit.setMinimumSize(140, 110)
            self.second = edit
            edit.paths_dropped.connect(self.w.open_paths)
            edit.zoom_requested.connect(self.w.editor_commands._zoom)
            edit.cursorPositionChanged.connect(self.w.update_status)
            self.splitter.addWidget(edit)
        self.sync()
        self.splitter.setSizes([10000] * self.splitter.count())

    def sync(self):
        edit = self.w.get_current_text_edit()
        if not edit:
            return
        if self.second is not None:
            if self.second.document() is not edit.document():
                self.second.setDocument(edit.document())
            self.second.code_mode = getattr(edit, "code_mode", "")
            self.second.bookmarks = edit.bookmarks
            self.w.editor_commands.setup_edit(self.second)
        if self.markdown:
            self.markdown.refresh()
        self.disk_status()

    def folder(self, root=None):
        if root is None:
            root = QFileDialog.getExistingDirectory(self.w, t("Папка"), str(self.root or Path.home()))
        if not root:
            return
        self.root = Path(root)
        if not self.explorer:
            self.explorer = QDockWidget(self.w)
            self.tree = QTreeView()
            self.model = QFileSystemModel(self.tree)
            self.model.setReadOnly(True)
            self.tree.setModel(self.model)
            self.tree.setHeaderHidden(True)
            self.tree.setUniformRowHeights(True)
            self.tree.setAnimated(False)
            self.tree.setMinimumWidth(175)
            self.tree.setIndentation(14)
            for i in range(1, 4):
                self.tree.hideColumn(i)
            self.tree.doubleClicked.connect(self.open_index)
            self.explorer.setWidget(self.tree)
            self.w.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.explorer)
            self.w.resizeDocks([self.explorer], [230], Qt.Orientation.Horizontal)
        self.tree.setRootIndex(self.model.setRootPath(str(self.root)))
        self.explorer.setWindowTitle(t("Папка") + "  ·  " + self.root.name)
        self.explorer.show()

    def open_index(self, idx):
        p = Path(self.model.filePath(idx))
        if p.is_file():
            self.w.open_paths([p])

    def toggle_tree(self):
        if self.explorer:
            self.explorer.setVisible(not self.explorer.isVisible())
        else:
            self.folder()

    def folder_search(self):
        d = FolderSearch(self.w)
        d.exec()
        d.deleteLater()

    def preview(self):
        if not self.markdown:
            self.markdown = MarkdownDock(self.w)
        self.markdown.setVisible(not self.markdown.isVisible())
        self.markdown.refresh()
        if self.markdown.isVisible():
            self.w.resizeDocks([self.markdown], [max(260, self.w.width() // 3)], Qt.Orientation.Horizontal)

    def json(self):
        error = check_json(self.focused())
        if error:
            QMessageBox.warning(self.w, "JSON", error)
        else:
            self.w.statusBar().showMessage(t("JSON корректен"), 4000)

    def watch(self):
        paths = {tab["file_path"] for tab in self.w.tab_data.values() if tab["file_path"]}
        desired = paths | {str(Path(p).parent) for p in paths}
        existing = set(self.watcher.files() + self.watcher.directories())
        if existing - desired:
            self.watcher.removePaths(list(existing - desired))
        if desired - existing:
            self.watcher.addPaths(list(desired - existing))

    def changed(self, name):
        for tab in self.w.tab_data.values():
            path = tab["file_path"]
            if path and name in (path, str(Path(path).parent)):
                tab["verify_disk"] = True
        self.check.start(200)

    def disk_status(self):
        tab = self.w.get_current_tab_data()
        if not tab or not tab["file_path"]:
            self.bar.hide()
            return
        p = Path(tab["file_path"])
        if tab.pop("verify_disk", False):
            try:
                tab["conflict"] = (
                    not p.is_file()
                    or p.stat().st_size > LIMIT
                    or fingerprint(p.read_bytes()) != tab["digest"]
                )
            except OSError:
                tab["conflict"] = True
            self.watch()
        self.notice.setText(t("Файл изменён или удалён вне редактора."))
        self.bar.setVisible(bool(tab.get("conflict")))

    def read_disk(self):
        tab = self.w.get_current_tab_data()
        if not tab["file_path"]:
            return
        try:
            p = Path(tab["file_path"])
            if p.stat().st_size > LIMIT:
                self.reader(p)
                return
            data = p.read_bytes()
            return data, read_text(data, tab["encoding"])
        except (OSError, ValueError) as e:
            QMessageBox.warning(self.w, t("Не удалось открыть файл"), str(e))

    def reload(self):
        tab = self.w.get_current_tab_data()
        b = QMessageBox.StandardButton
        if not tab["file_path"]:
            return
        if (
            tab["modified"]
            and QMessageBox.question(
                self.w, t("Перечитать"), t("Отменить свои правки и перечитать файл?"), b.Yes | b.No, b.No
            )
            != b.Yes
        ):
            return
        result = self.read_disk()
        if result:
            data, (text, enc, bom, eol) = result
            edit = tab["text_edit"]
            pos = edit.textCursor().position()
            tab.pop("format_dirty", None)
            edit.setPlainText(text)
            edit.document().setModified(False)
            edit.bookmarks.clear()
            self.w.set_position(edit, pos)
            tab.update(encoding=enc, bom=bom, newline=eol, digest=fingerprint(data), conflict=False)
            track_original(tab, data)
            self.watch()
            self.sync()
            self.w.refresh_tab(tab)

    def compare_disk(self):
        result = self.read_disk()
        if result:
            self.w.extensions.diff(result[1][0], raw_text(self.focused()))

    def reader(self, path, encoding=None):
        cls = Reader
        if self.w.tier == "full":
            from app.v5.stream import Log

            cls = Log
        dialog = cls(self.w, path, encoding)
        dialog.show()
        dialog.raise_()
        return dialog

    def pin(self, edit=None, value=None):
        edit = edit or self.w.get_current_text_edit()
        tab = self.w.tab_data[edit]
        pinned = not tab.get("pinned", False) if value is None else value
        tab["pinned"] = pinned
        tab["close_button"].setVisible(not pinned)
        if pinned:
            index = self.w.tab_widget.indexOf(edit)
            dest = sum(bool(t.get("pinned")) for t in self.w.tab_data.values()) - 1
            self.w.tab_widget.tabBar().moveTab(index, dest)
        self.w.refresh_tab(tab)

    def bookmark(self, direction=0):
        edit = self.focused()
        n = edit.textCursor().blockNumber()
        if direction:
            order = sorted(i for i in edit.bookmarks if i < edit.blockCount())
            if not order:
                return
            if direction < 0:
                order.reverse()
            target = next((i for i in order if (i - n) * direction > 0), order[0])
            self.w.set_position(edit, edit.document().findBlockByNumber(target).position())
            edit.centerCursor()
        else:
            edit.bookmarks.toggle(n)
            self.w.get_current_text_edit().gutter.update()
            if self.second:
                self.second.gutter.update()

    def versions(self):
        tab = self.w.get_current_tab_data()
        if not tab["file_path"]:
            self.w.statusBar().showMessage(t("Сначала сохраните файл."), 3000)
            return
        key = fingerprint(str(tab["file_path"]).encode()).hex()[:16]
        paths = sorted(self.w.backup_dir.glob(key + "_*.bak"), reverse=True)
        if not paths:
            self.w.statusBar().showMessage(t("Нет сохранённых версий."), 4000)
            return
        d = QDialog(self.w)
        d.setWindowTitle(t("История версий") + " · " + tab["name"])
        d.resize(730, 480)
        layout = QVBoxLayout(d)
        items = QListWidget()
        items.setMaximumHeight(115)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        layout.addWidget(items)
        layout.addWidget(view)
        rows = QHBoxLayout()
        layout.addLayout(rows)
        restore = QPushButton(t("Открыть копию как новый документ"))
        compare = QPushButton(t("Сравнить"))
        rows.addWidget(compare)
        rows.addWidget(restore)

        def load(index):
            try:
                data = paths[index].read_bytes()
                try:
                    text = read_text(data, tab["encoding"])[0]
                except ValueError:
                    text = read_text(data)[0]
                view.setPlainText(text)
                ok = True
            except (ValueError, OSError) as e:
                view.setPlainText(str(e))
                ok = False
            restore.setEnabled(ok)
            compare.setEnabled(ok)

        for p in paths:
            items.addItem(
                datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d  %H:%M:%S")
                + f"    ·    {p.stat().st_size:,} B"
            )
        items.currentRowChanged.connect(load)
        items.setCurrentRow(0)
        restore.clicked.connect(d.accept)
        compare.clicked.connect(lambda: self.w.extensions.diff(raw_text(view), raw_text(tab["text_edit"])))
        if d.exec():
            self.w.new_tab(content=raw_text(view))
            self.w.get_current_text_edit().document().setModified(True)
        d.deleteLater()

    def settings_transfer(self, export):
        w = self.w
        choose = QFileDialog.getSaveFileName if export else QFileDialog.getOpenFileName
        name, _ = choose(w, t("Настройки"), "TextEditor-settings.json" if export else "", "JSON (*.json)")
        if not name:
            return
        p = Path(name)
        try:
            if export:
                if w.file_manager.opened(p) or p.resolve() == w.session_file.resolve():
                    raise ValueError(t("Этот путь открыт в другой вкладке. Выберите другое имя."))
                atomic_write(p, json.dumps(portable(w), indent=2, ensure_ascii=False).encode())
            else:
                if p.stat().st_size > 1024 * 1024:
                    raise ValueError(t("Ошибка"))
                apply_import(w, json.loads(p.read_text(encoding="utf-8-sig")))
        except (ValueError, OSError, RecursionError) as e:
            QMessageBox.warning(w, t("Ошибка"), str(e))
