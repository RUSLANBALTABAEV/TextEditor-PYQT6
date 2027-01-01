"""У каждой команды один QAction. Кнопки и меню используют один экземпляр."""
from app.ui.dialogs import LicenseDialog
from PyQt6.QtGui import QAction, QActionGroup, QKeySequence
from PyQt6.QtWidgets import QInputDialog, QMessageBox
from app.utils.constants import APP_TITLE


class MenuManager:
    def __init__(self, editor):
        self.editor = editor
        self.actions = {}
        self.themes = {}

    def create_menu(self):
        w = self.editor
        f, commands, auto = w.file_manager, w.editor_commands, w.autosave_manager
        bar = w.menuBar()

        def add(menu, label, slot, shortcut=None, key=None, check=False):
            action = QAction(label, w)
            action.setCheckable(check)
            if shortcut:
                action.setShortcuts([QKeySequence(s) for s in shortcut.split("|")])
                action.setToolTip(f"{label}  ({shortcut.split('|')[0]})")
            action.triggered.connect(lambda checked=False: slot())
            menu.addAction(action)
            if key:
                self.actions[key] = action
            return action

        menu = bar.addMenu("Файл")
        add(menu, "Новый", f.new_file, "Ctrl+N", "new")
        add(menu, "Открыть…", f.open_file, "Ctrl+O", "open")
        add(menu, "Открыть в кодировке…", f.choose_encoding)
        add(menu, "Сохранить", f.save_file, "Ctrl+S", "save")
        add(menu, "Сохранить как…", f.save_as_file, "Ctrl+Shift+S")
        add(menu, "Сохранить как UTF-8…", lambda: f.save_as_file(utf8=True))
        menu.addSeparator()
        add(menu, "Новая вкладка", w.new_tab, "Ctrl+T", "tab")
        add(menu, "Закрыть вкладку", w.close_current_tab, "Ctrl+W", "close")
        menu.addSeparator()
        self.autosave_action = add(menu, "Автосохранение", auto.toggle_autosave, check=True)
        add(menu, "Интервал автосохранения…", self.change_interval)
        self.history_action = add(menu, "Открывать прежние файлы при запуске",
                                  w.session_manager.toggle_history, check=True)
        add(menu, "Восстановить черновик…", auto.recover)
        add(menu, "Открыть резервную копию…", lambda: auto.recover(True))
        add(menu, "Очистить локальные копии…", w.clear_history)
        menu.addSeparator()
        add(menu, "Печать…", f.print_file, "Ctrl+P", "print")
        add(menu, "Выход", w.close, "Ctrl+Q")
        menu = bar.addMenu("Правка")
        add(menu, "Отменить", commands.undo, "Ctrl+Z", "undo")
        add(menu, "Повторить", commands.redo, "Ctrl+Y|Ctrl+Shift+Z", "redo")
        menu.addSeparator()
        add(menu, "Вырезать", commands.cut, "Ctrl+X", "cut")
        add(menu, "Копировать", commands.copy, "Ctrl+C", "copy")
        add(menu, "Вставить", commands.paste, "Ctrl+V", "paste")
        add(menu, "Выделить всё", commands.select_all, "Ctrl+A")
        menu.addSeparator()
        add(menu, "Найти", w.show_search, "Ctrl+F", "find")
        add(menu, "Заменить", w.show_replace, "Ctrl+H", "replace")
        add(menu, "Найти далее", w.search_replace_widget.find_next, "F3")
        add(menu, "Найти ранее", w.search_replace_widget.find_previous, "Shift+F3")
        menu = bar.addMenu("Формат")
        self.wrap_action = add(menu, "Перенос строк", commands.toggle_word_wrap, check=True)
        add(menu, "Шрифт…", commands.change_font)
        themes = menu.addMenu("Тема")
        self.theme_group = QActionGroup(w)
        for key, name in (("light", "Светлая"), ("dark", "Тёмная"), ("blue", "Синяя"), ("monokai", "Monokai")):
            action = add(themes, name, lambda k=key: w.theme_manager.change_theme(k), check=True)
            self.theme_group.addAction(action)
            self.themes[key] = action
        menu = bar.addMenu("Вид")
        add(menu, "Увеличить", commands.zoom_in, "Ctrl++|Ctrl+=", "plus")
        add(menu, "Уменьшить", commands.zoom_out, "Ctrl+-", "minus")
        add(menu, "Сбросить масштаб", commands.zoom_reset, "Ctrl+0")
        menu = bar.addMenu("Инструменты")
        add(menu, "Статистика", commands.show_statistics)
        add(menu, "Вставить дату и время", commands.insert_datetime, "F5")
        menu = bar.addMenu("Справка")
        add(menu, "Справка", self.show_help, "F1")
        add(menu, "О программе", self.show_about)
        add(menu, "Лицензионное соглашение…", self.show_license)

    def change_interval(self):
        minutes, ok = QInputDialog.getInt(self.editor, "Автосохранение", "Интервал в минутах",
                                          self.editor.auto_save_interval // 60000, 1, 1440)
        if ok:
            self.editor.autosave_manager.set_autosave_interval(minutes)

    def show_help(self):
        QMessageBox.information(self.editor, APP_TITLE,
            "Ctrl+O    Открыть файл\nCtrl+S    Сохранить\nCtrl+Shift+S    Сохранить как\n"
            "Ctrl+T    Новая вкладка\nCtrl+W    Закрыть вкладку\n"
            "Ctrl+F    Найти\nCtrl+H    Заменить\nF3 / Shift+F3    Вперёд / назад\n"
            "Esc    Закрыть поиск\nF5    Дата и время\n\n"
            "Автосохранение по умолчанию выключено. При включении оно обновляет файлы, "
            "хранит предыдущие версии и аварийные черновики без шифрования. "
            "Команды восстановления и очистки находятся в меню «Файл».")

    def show_about(self):
        QMessageBox.about(self.editor, "О программе", f"<h2>{APP_TITLE}</h2>"
                          "Текстовый редактор на Python и PyQt6.<br>Text Editor Team")

    def show_license(self):
        dialog = LicenseDialog(self.editor)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
