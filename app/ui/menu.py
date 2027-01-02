"""Keep actions alive across language and theme changes."""

from pathlib import Path
from PyQt6.QtGui import QAction, QActionGroup, QKeySequence, QDesktopServices
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QInputDialog, QMessageBox, QMenu, QApplication
from app.ui.dialogs import LicenseDialog
from app.i18n import t
from app.features.coding import lines
from app.ui.updater import updates
from app.v5.editions import NAMES
from app.utils.constants import APP_TITLE

THEME_NAMES = {
    "system": "Системная",
    "light": "Светлая",
    "dark": "Тёмная",
    "blue": "Синяя",
    "monokai": "Monokai",
}


class MenuManager:
    def __init__(self, editor):
        self.editor = editor
        self.actions = {}
        self.themes = {}
        self.labels = []

    def translate(self):
        for obj, label, key in self.labels:
            if isinstance(obj, QMenu):
                obj.setTitle(t(label))
            else:
                obj.setText(t(label))
                shortcut = obj.shortcut().toString()
                obj.setToolTip(t(label) + (f"  ({shortcut})" if shortcut else ""))
        self.refresh_recent()

    def create_menu(self):
        w = self.editor
        f, commands, auto = w.file_manager, w.editor_commands, w.autosave_manager
        bar = w.menuBar()

        def group(name, owner=bar):
            menu = owner.addMenu(t(name))
            self.labels.append((menu, name, None))
            return menu

        def add(menu, label, slot, shortcut=None, key=None, check=False):
            action = QAction(t(label), w)
            action.setCheckable(check)
            if shortcut:
                action.setShortcuts([QKeySequence(s) for s in shortcut.split("|")])
            self.labels.append((action, label, shortcut.split("|")[0] if shortcut else None))
            action.triggered.connect(lambda checked=False: slot())
            menu.addAction(action)
            if key:
                self.actions[key] = action
            return action

        space = w.space
        menu = group("Файл")
        add(menu, "Новый", f.new_file, "Ctrl+N", "new")
        add(menu, "Открыть…", f.open_many, "Ctrl+O", "open")
        add(menu, "Открыть папку…", space.folder, "Ctrl+K")
        add(menu, "Открыть в кодировке…", f.choose_encoding)
        self.recent = group("Недавние документы", menu)
        self.recent.aboutToShow.connect(self.refresh_recent)
        add(menu, "Сохранить", f.save_file, "Ctrl+S", "save")
        add(menu, "Сохранить всё", f.save_all, "Ctrl+Alt+S", "save_all")
        add(menu, "Сохранить как…", f.save_as_file, "Ctrl+Shift+S")
        add(menu, "Сохранить как UTF-8…", lambda: f.save_as_file(utf8=True))
        menu.addSeparator()
        add(menu, "Новая вкладка", w.new_tab, "Ctrl+T", "tab")
        add(menu, "Вернуть закрытую вкладку", w.reopen_tab, "Ctrl+Shift+T", "reopen")
        add(menu, "Закрыть вкладку", w.close_current_tab, "Ctrl+W", "close")
        menu.addSeparator()
        self.autosave_action = add(menu, "Автосохранение", auto.toggle_autosave, check=True)
        add(menu, "Интервал автосохранения…", self.change_interval)
        self.history_action = add(
            menu, "Открывать прежние файлы при запуске", w.session_manager.toggle_history, check=True
        )
        add(menu, "Аварийное восстановление…", w.recovery.offer)
        add(menu, "Восстановить черновик…", auto.recover)
        add(menu, "Открыть резервную копию…", lambda: auto.recover(True))
        add(menu, "Очистить локальные копии…", w.clear_history)
        menu.addSeparator()
        add(menu, "Экспорт в PDF…", f.export_pdf, "Ctrl+Alt+P")
        add(menu, "Предпросмотр печати…", f.preview, "Ctrl+Shift+P")
        add(menu, "Печать…", f.print_file, "Ctrl+P", "print")
        add(menu, "Выход", w.close, "Ctrl+Q")
        menu = group("Правка")
        add(menu, "Отменить", commands.undo, "Ctrl+Z", "undo")
        add(menu, "Повторить", commands.redo, "Ctrl+Y|Ctrl+Shift+Z", "redo")
        menu.addSeparator()
        add(menu, "Вырезать", commands.cut, "Ctrl+X", "cut")
        add(menu, "Копировать", commands.copy, "Ctrl+C", "copy")
        add(menu, "Вставить", commands.paste, "Ctrl+V", "paste")
        add(menu, "Выделить всё", commands.select_all, "Ctrl+A")
        menu.addSeparator()
        add(menu, "Найти…", w.show_search, "Ctrl+F", "find")
        add(menu, "Искать во всех вкладках", w.search_replace_widget.show_all, "Ctrl+Shift+F")
        add(menu, "Заменить…", w.show_replace, "Ctrl+H", "replace")
        add(menu, "Найти далее", w.search_replace_widget.find_next, "F3")
        add(menu, "Найти ранее", w.search_replace_widget.find_previous, "Shift+F3")
        add(menu, "Перейти к строке…", w.goto_line, "Ctrl+G")
        add(menu, "Поиск в папке…", space.folder_search, "Ctrl+Alt+F")
        edit_lines = group("Строки", menu)
        for op, label in (
            ("asc", "Сортировка по возрастанию"),
            ("desc", "Сортировка по убыванию"),
            ("unique", "Удалить дубликаты"),
            ("empty", "Удалить пустые строки"),
            ("trim", "Убрать пробелы в конце строк"),
        ):
            add(edit_lines, label, lambda k=op: lines(space.focused(), k))
        add(menu, "Поставить или снять закладку", space.bookmark, "Ctrl+F2")
        add(menu, "Следующая закладка", lambda: space.bookmark(1), "F2")
        add(menu, "Предыдущая закладка", lambda: space.bookmark(-1), "Shift+F2")
        menu = group("Формат")
        self.wrap_action = add(menu, "Перенос строк", commands.toggle_word_wrap, check=True)
        add(menu, "Шрифт…", commands.change_font)
        themes = group("Тема", menu)
        self.theme_group = QActionGroup(w)
        for key, name in THEME_NAMES.items():
            action = add(themes, name, lambda k=key: w.theme_manager.change_theme(k), check=True)
            self.theme_group.addAction(action)
            self.themes[key] = action
        menu = group("Вид")
        add(menu, "Увеличить", commands.zoom_in, "Ctrl++|Ctrl+=", "plus")
        add(menu, "Уменьшить", commands.zoom_out, "Ctrl+-", "minus")
        add(menu, "Сбросить масштаб", commands.zoom_reset, "Ctrl+0")
        self.fullscreen = add(menu, "Во весь экран", w.toggle_fullscreen, "F11", check=True)
        add(menu, "Панель папок", space.toggle_tree, "Ctrl+B")
        add(menu, "Закрепить вкладку", space.pin, "Ctrl+Alt+T")
        add(menu, "Два окна рядом", space.split, "Ctrl+Alt+2")
        add(menu, "Два окна по вертикали", lambda: space.split(False), "Ctrl+Alt+3")
        add(menu, "Предпросмотр Markdown", space.preview, "Ctrl+Alt+M")
        menu = group("Инструменты")
        add(menu, "Настройки…", w.preferences, "Ctrl+,", "settings")
        add(menu, "Статистика", commands.show_statistics)
        add(menu, "Вставить дату и время", commands.insert_datetime, "F5")
        add(menu, "Проверить JSON", space.json, "Ctrl+Alt+J")
        add(menu, "Сравнить", lambda: w.extensions.run("diff"), "Ctrl+Alt+D")
        add(menu, "Таблица CSV", lambda: w.extensions.run("csv"))
        add(menu, "Расширения", w.extensions.manage)
        add(menu, "История версий", space.versions)
        self.versions_action = add(
            menu,
            "Хранить версии при сохранении",
            lambda: setattr(w, "keep_versions", self.versions_action.isChecked()),
            check=True,
        )
        add(menu, "Экспорт настроек…", lambda: space.settings_transfer(True))
        add(menu, "Импорт настроек…", lambda: space.settings_transfer(False))
        menu = group("Справка")
        add(menu, "Справка", self.show_help, "F1")
        add(menu, "Обновления и восстановление", lambda: updates(w))
        add(menu, "О программе", self.show_about)
        add(menu, "Лицензионное соглашение…", self.show_license)

    def refresh_recent(self):
        self.recent.clear()
        for path in self.editor.recent_files:
            action = self.recent.addAction(path.replace("&", "&&"))
            action.triggered.connect(lambda _, p=path: self.editor.file_manager.open_file(p))
        if self.editor.recent_files:
            self.recent.addSeparator()
            self.recent.addAction(t("Очистить список"), self.editor.clear_recent)
        else:
            self.recent.addAction(t("Список пуст")).setEnabled(False)

    def tab_menu(self, edit):
        w = self.editor
        menu = QMenu(w)
        tab = w.tab_data.get(edit)
        if tab:
            menu.addAction(t("Сохранить"), lambda: w.file_manager.save_file(tab))
            menu.addAction(
                t("Открепить вкладку" if tab.get("pinned") else "Закрепить вкладку"),
                lambda: w.space.pin(edit),
            )
            menu.addAction(t("Дублировать"), lambda: w.duplicate(edit))
            path = tab["file_path"]
            if path:
                menu.addAction(t("Копировать путь"), lambda: QApplication.clipboard().setText(path))
                menu.addAction(
                    t("Открыть папку"),
                    lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent))),
                )
            menu.addSeparator()
            if not tab.get("pinned"):
                menu.addAction(t("Закрыть вкладку"), lambda: w.close_tab(w.tab_widget.indexOf(edit)))
            menu.addAction(t("Закрыть остальные"), lambda: w.close_others(edit))
        menu.addAction(self.actions["reopen"])
        return menu

    def change_interval(self):
        minutes, ok = QInputDialog.getInt(
            self.editor,
            t("Автосохранение"),
            t("Интервал в минутах"),
            self.editor.auto_save_interval // 60000,
            1,
            1440,
        )
        if ok:
            self.editor.autosave_manager.set_autosave_interval(minutes)

    def show_help(self):
        lines = [
            f"{a.shortcut().toString()}    {t(label)}"
            for a, label, _ in self.labels
            if isinstance(a, QAction) and not a.shortcut().isEmpty()
        ]
        middle = (len(lines) + 1) // 2
        rows = "".join(
            f"<tr><td>{line}</td><td>{lines[i + middle] if i + middle < len(lines) else ''}</td></tr>"
            for i, line in enumerate(lines[:middle])
        )
        QMessageBox.information(self.editor, t("Горячие клавиши"), f"<table cellspacing='6'>{rows}</table>")

    def show_about(self):
        QMessageBox.about(
            self.editor,
            t("О программе"),
            f"<h2>{APP_TITLE} · {NAMES[self.editor.tier]}</h2>"
            + t("Текстовый редактор на Python и PyQt6")
            + "<br>Text Editor Team",
        )

    def show_license(self):
        dialog = LicenseDialog(self.editor)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
