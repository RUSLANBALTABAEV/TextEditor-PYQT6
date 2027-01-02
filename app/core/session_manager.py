"""Settings and file references only. Recovery is independent of session history."""
import json
from pathlib import Path
from PyQt6.QtWidgets import QMessageBox
from app.core.storage import atomic_write
from app.utils.constants import ENCODINGS
from app.features.theme_manager import THEMES
from app.i18n import LANGUAGES, t


class SessionManager:
    def __init__(self, editor):
        self.editor = editor

    def save_session(self):
        w = self.editor
        items = []
        if w.remember_files:
            for i in range(w.tab_widget.count()):
                tab = w.get_tab_data(i)
                if tab and tab["file_path"]:
                    items.append({"file_path": tab["file_path"], "encoding": tab["encoding"],
                                  "pinned": bool(tab.get("pinned")),
                                  "bookmarks": sorted(tab["text_edit"].bookmarks),
                                  "position": tab["text_edit"].textCursor().position(),
                                  "active": w.tab_widget.currentIndex() == i})
        data = dict(tabs=items, theme=w.theme, auto_save_enabled=w.auto_save_enabled,
                    auto_save_interval=w.auto_save_interval, remember_files=w.remember_files,
                    word_wrap=w.word_wrap, font=w.editor_commands.base_font.toString(),
                    language=w.language, recent=w.recent_files if w.remember_recent else [],
                    remember_recent=w.remember_recent, recovery_enabled=w.recovery_enabled,
                    tab_size=w.tab_size, show_toolbar=w.show_toolbar, show_numbers=w.show_numbers,
                    newline=w.newline,keep_versions=w.keep_versions)
        try:
            w.config_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            atomic_write(w.session_file, json.dumps(data, ensure_ascii=False, indent=2).encode())
            return True
        except (OSError, ValueError) as exc:
            QMessageBox.critical(w, t("Не удалось сохранить настройки"), str(exc))
            return False

    def toggle_history(self):
        w = self.editor
        w.remember_files = not w.remember_files
        if not self.save_session():
            w.remember_files = not w.remember_files
        w.menu_manager.history_action.setChecked(w.remember_files)

    def load_session(self):
        w = self.editor
        data = {}
        try:
            if w.session_file.is_file():
                obj = json.loads(w.session_file.read_text(encoding="utf-8"))
                if not isinstance(obj, dict):
                    raise ValueError()
                data = obj
        except (OSError, ValueError, RecursionError):
            w.statusBar().showMessage(t("Сессия недоступна. Загружены стандартные настройки."), 8000)
        for attr, allowed in (("theme", (*THEMES, "system")), ("language", tuple(LANGUAGES)),
                              ("newline", ("\r\n","\n"))):
            if data.get(attr) in allowed:
                setattr(w, attr, data[attr])
        for attr in ("remember_files", "word_wrap", "remember_recent", "auto_save_enabled",
                     "show_toolbar", "show_numbers", "recovery_enabled", "keep_versions"):
            if type(data.get(attr)) is bool:
                setattr(w, attr, data[attr])
        for attr, low, high in (("auto_save_interval", 60_000, 86_400_000), ("tab_size", 1, 16)):
            if type(data.get(attr)) is int and low <= data[attr] <= high:
                setattr(w, attr, data[attr])
        if w.remember_recent and isinstance(data.get("recent"), list):
            w.recent_files = [path for path in data["recent"] if isinstance(path, str)
                              and "\0" not in path and Path(path).is_absolute()][:12]
        w.editor_commands.restore_font(data.get("font"))
        w.apply_preferences()
        active = None
        failed = 0
        items = data.get("tabs")
        if w.remember_files and isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                path, encoding = item.get("file_path"), item.get("encoding")
                if not isinstance(path, str) or not path or not Path(path).is_absolute():
                    continue
                if not isinstance(encoding, str) or encoding not in ENCODINGS:
                    encoding = None
                if w.file_manager.open_file(path, encoding=encoding, quiet=True):
                    w.set_position(w.get_current_text_edit(), item.get("position"))
                    edit = w.get_current_text_edit()
                    if item.get("pinned") is True:
                        w.space.pin(edit,True)
                    if isinstance(item.get("bookmarks"),list):
                        edit.bookmarks.update(n for n in item["bookmarks"] if type(n) is int and 0<=n<edit.blockCount())
                    if item.get("active") is True:
                        active = w.get_current_text_edit()
                else:
                    failed += 1
        if active is not None:
            w.tab_widget.setCurrentWidget(active)
        if w.tab_widget.count() == 0:
            w.new_tab()
        if failed:
            w.statusBar().showMessage(t("Не удалось восстановить файлов — {}", failed), 8000)
