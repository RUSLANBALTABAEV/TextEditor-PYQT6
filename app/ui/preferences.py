"""Apply settings explicitly. Cancelling does not alter open documents."""
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QWidget, QCheckBox, QComboBox, QDialog, QFormLayout, QLabel,
                             QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QHBoxLayout)
from app.core.editor_commands import default_font
from app.i18n import LANGUAGES, t
from app.ui.menu import THEME_NAMES
from app.ui.dialogs import font_dialog


class Preferences(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.editor = w
        screen = w.screen().availableGeometry()
        self.resize(min(screen.width() - 20, 610), min(screen.height() - 28, 410))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)
        self.heading = QLabel()
        self.heading.setObjectName("dialogHeading")
        layout.addWidget(self.heading)
        self.pages = QTabWidget()
        layout.addWidget(self.pages, 1)
        self.texts = []
        self.page_names = []
        def page(name):
            box = QWidget()
            form = QFormLayout(box)
            form.setContentsMargins(20, 24, 20, 16)
            form.setSpacing(14)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            self.pages.addTab(box, "")
            self.page_names.append(name)
            return form

        def field(form, text, obj):
            label = QLabel()
            label.setBuddy(obj)
            form.addRow(label, obj)
            self.texts.append((label, text))
            return obj

        def check(form, text):
            obj = QCheckBox()
            form.addRow(obj)
            self.texts.append((obj, text))
            return obj

        general = page("Общие")
        self.language = field(general, "Язык интерфейса", QComboBox())
        for key, name in LANGUAGES.items():
            self.language.addItem(name, key)
        self.theme = field(general, "Тема", QComboBox())
        for key in THEME_NAMES:
            self.theme.addItem("", key)
        self.toolbar = check(general, "Показывать панель инструментов")
        self.numbers = check(general, "Показывать номера строк")
        appearance = page("Оформление")
        self.font_btn = field(appearance, "Шрифт", QPushButton())
        self.font_btn.clicked.connect(self.choose_font)
        self.width_box = field(appearance, "Ширина табуляции", QSpinBox())
        self.width_box.setRange(1, 16)
        self.wrap = check(appearance, "Перенос строк")
        files = page("Файлы")
        self.eol = field(files, "Строки в новых документах", QComboBox())
        self.eol.addItem("LF", "\n")
        self.eol.addItem("CRLF", "\r\n")
        self.remember = check(files, "Открывать прежние файлы при запуске")
        self.recent = check(files, "Запоминать недавние документы")
        recovery = page("Восстановление")
        self.autosave = check(recovery, "Автоматически сохранять изменения в оригинал")
        self.interval = field(recovery, "Интервал в минутах", QSpinBox())
        self.interval.setRange(1, 1440)
        self.snapshots = check(recovery, "Аварийные копии каждые 10 секунд")
        note = QLabel()
        note.setWordWrap(True)
        recovery.addRow(note)
        self.texts.append((note, "Снимки хранятся локально без шифрования. После сбоя редактор предложит открыть их как отдельные документы."))
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for label, callback in (("По умолчанию", lambda: self.load(True)),
                                ("Применить", self.apply), ("Отмена", self.reject), ("OK", self.commit)):
            b = QPushButton()
            self.texts.append((b, label))
            buttons.addWidget(b)
            if label == "По умолчанию":
                buttons.addStretch(1)
            if label == "OK":
                b.setDefault(True)
                b.setObjectName("primary")
            b.clicked.connect(callback)
        self.translate()
        self.load()

    def translate(self):
        self.setWindowTitle(t("Настройки"))
        self.heading.setText(t("Настройки"))
        for i, label in enumerate(self.page_names):
            self.pages.setTabText(i, t(label))
        for obj, label in self.texts:
            obj.setText(t(label))
        for i, label in enumerate(THEME_NAMES.values()):
            self.theme.setItemText(i, t(label))

    def load(self, defaults=False):
        w = self.editor
        self.language.setCurrentIndex(self.language.findData("ru" if defaults else w.language))
        self.theme.setCurrentIndex(self.theme.findData("system" if defaults else w.theme))
        self.eol.setCurrentIndex(self.eol.findData("\n" if defaults else w.newline))
        self.width_box.setValue(4 if defaults else w.tab_size)
        self.interval.setValue(5 if defaults else w.auto_save_interval // 60000)
        for obj, value, default in ((self.toolbar, w.show_toolbar, True), (self.wrap, w.word_wrap, True),
                                    (self.numbers, w.show_numbers, True), (self.remember, w.remember_files, True),
                                    (self.recent, w.remember_recent, True), (self.autosave, w.auto_save_enabled, False),
                                    (self.snapshots, w.recovery_enabled, True)):
            obj.setChecked(default if defaults else value)
        self.set_font(default_font() if defaults else w.editor_commands.base_font)

    def set_font(self, font):
        self.chosen = QFont(font)
        self.font_btn.setText(f"{font.family()}   {font.pointSizeF():g} pt")

    def choose_font(self):
        dialog = font_dialog(self.editor, self.chosen)
        if dialog.exec() == QDialog.DialogCode.Accepted and 1 <= dialog.selectedFont().pointSizeF() <= 512:
            self.set_font(dialog.selectedFont())
        dialog.deleteLater()

    def apply(self):
        w = self.editor
        w.word_wrap = self.wrap.isChecked()
        w.show_numbers = self.numbers.isChecked()
        w.show_toolbar = self.toolbar.isChecked()
        w.tab_size = self.width_box.value()
        w.remember_files = self.remember.isChecked()
        w.remember_recent = self.recent.isChecked()
        if not w.remember_recent:
            w.recent_files.clear()
        w.newline = self.eol.currentData()
        w.auto_save_enabled = self.autosave.isChecked()
        w.auto_save_interval = self.interval.value() * 60000
        w.recovery_enabled = self.snapshots.isChecked()
        commands = w.editor_commands
        if commands.base_font != self.chosen:
            commands.base_font = QFont(self.chosen)
            commands.font = QFont(self.chosen)
        w.language = self.language.currentData()
        w.theme = self.theme.currentData()
        w.apply_preferences()
        self.translate()
        return w.session_manager.save_session()

    def commit(self):
        if self.apply():
            self.accept()
