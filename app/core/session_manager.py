"""Хранит настройки и пути. Текст документа в сессию не записывается."""
import json
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox

from app.core.storage import atomic_write
from app.utils.constants import AUTOSAVE_INTERVAL, ENCODINGS
from app.features.theme_manager import THEMES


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
                                  "active": w.tab_widget.currentIndex() == i})
        data = dict(tabs=items, theme=w.theme, auto_save_enabled=w.auto_save_enabled,
                    auto_save_interval=w.auto_save_interval, remember_files=w.remember_files,
                    word_wrap=w.word_wrap, font=w.editor_commands.base_font.toString())
        try:
            w.config_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            atomic_write(w.session_file, json.dumps(data, ensure_ascii=False, indent=2).encode())
            return True
        except (OSError, ValueError) as exc:
            QMessageBox.critical(w, "Не удалось сохранить настройки", str(exc))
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
                    raise ValueError("Некорректный формат")
                data = obj
        except (OSError, ValueError, RecursionError):
            w.statusBar().showMessage("Сессия недоступна. Загружены стандартные настройки.", 8000)
        theme = data.get("theme")
        if isinstance(theme, str) and theme in THEMES:
            w.theme = theme
        interval = data.get("auto_save_interval")
        w.auto_save_interval = interval if type(interval) is int and 60_000 <= interval <= 86_400_000 else AUTOSAVE_INTERVAL
        w.auto_save_enabled = data.get("auto_save_enabled") is True
        w.remember_files = data.get("remember_files", True) is True
        w.word_wrap = data.get("word_wrap", True) is True
        w.editor_commands.restore_font(data.get("font"))
        w.menu_manager.history_action.setChecked(w.remember_files)
        w.menu_manager.wrap_action.setChecked(w.word_wrap)
        w.theme_manager.apply_theme()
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
                    if item.get("active") is True:
                        active = w.get_current_text_edit()
                else:
                    failed += 1
        if active is not None:
            w.tab_widget.setCurrentWidget(active)
        if w.tab_widget.count() == 0:
            w.new_tab()
        if failed:
            w.statusBar().showMessage(f"Не удалось восстановить файлов — {failed}", 8000)
        w.autosave_manager.sync()
