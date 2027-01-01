"""Search over the visual tab order using Qt's UTF-16 positions throughout."""
from PyQt6.QtCore import QTimer, QElapsedTimer
from PyQt6.QtGui import QTextDocument, QTextCursor, QColor
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLineEdit, QPushButton,
                             QLabel, QCheckBox, QGridLayout, QTextEdit, QMessageBox)
from app.i18n import t


class SearchReplaceWidget(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setObjectName("search")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        self.work = QTimer(self)
        self.work.timeout.connect(self.scan)
        self.job = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 9, 14, 9)
        first = QHBoxLayout()
        self.find_input = QLineEdit()
        self.find_input.returnPressed.connect(self.find_next)
        self.previous_btn = QPushButton()
        self.previous_btn.clicked.connect(self.find_previous)
        self.next_btn = QPushButton()
        self.next_btn.setObjectName("primary")
        self.next_btn.clicked.connect(self.find_next)
        self.close_btn = QPushButton("×")
        self.close_btn.setFixedWidth(34)
        self.close_btn.clicked.connect(self.hide)
        self.find_input.textChanged.connect(self.schedule)
        for widget in (self.find_input, self.previous_btn, self.next_btn, self.close_btn):
            first.addWidget(widget, 1 if widget is self.find_input else 0)
        outer.addLayout(first)
        self.options = QGridLayout()
        self.compact = None
        self.case_sensitive = QCheckBox()
        self.whole_words = QCheckBox()
        self.all_tabs = QCheckBox()
        self.total = QLabel()
        for box in (self.case_sensitive, self.whole_words, self.all_tabs):
            box.toggled.connect(self.schedule)
        outer.addLayout(self.options)
        self.set_compact(True)
        self.replace_row = QWidget()
        row = QHBoxLayout(self.replace_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.replace_input = QLineEdit()
        self.replace_input.returnPressed.connect(self.replace_next)
        self.replace_btn = QPushButton()
        self.replace_btn.clicked.connect(self.replace_next)
        self.replace_all_btn = QPushButton()
        self.replace_all_btn.clicked.connect(self.replace_all)
        row.addWidget(self.replace_input, 1)
        row.addWidget(self.replace_btn)
        row.addWidget(self.replace_all_btn)
        outer.addWidget(self.replace_row)
        self.translate()
        self.hide()

    def translate(self):
        self.find_input.setPlaceholderText(t("Текст для поиска"))
        self.previous_btn.setText(t("Назад"))
        self.next_btn.setText(t("Найти"))
        self.case_sensitive.setText(t("Учитывать регистр"))
        self.whole_words.setText(t("Целые слова"))
        self.all_tabs.setText(t("Все вкладки"))
        self.close_btn.setToolTip(t("Закрыть") + " (Esc)")
        self.replace_input.setPlaceholderText(t("Новый текст"))
        self.replace_btn.setText(t("Заменить"))
        self.replace_all_btn.setText(t("Заменить все"))
        self.schedule()

    def set_compact(self, compact):
        if compact == self.compact:
            return
        self.compact = compact
        for i, widget in enumerate((self.case_sensitive, self.whole_words, self.all_tabs, self.total)):
            self.options.removeWidget(widget)
            row, col = divmod(i, 2 if compact else 4)
            self.options.addWidget(widget, row, col)
        self.options.setColumnStretch(1, 1 if compact else 0)
        self.options.setColumnStretch(2, 0 if compact else 1)
        self.options.setHorizontalSpacing(14)

    def show_search(self):
        self.set_compact(self.editor.width() < 650)
        self.replace_row.hide()
        self.show()
        self.find_input.setFocus()
        self.find_input.selectAll()
        self.schedule()

    def show_all(self):
        self.all_tabs.setChecked(True)
        self.show_search()

    def show_replace(self):
        self.show_search()
        self.replace_row.show()

    def showEvent(self, event):
        super().showEvent(event)
        self.schedule()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.reset()
        edit = self.editor.get_current_text_edit()
        if edit:
            edit.setFocus()

    def flags(self, backward=False):
        f = QTextDocument.FindFlag
        result = f.FindBackward if backward else f(0)
        if self.case_sensitive.isChecked():
            result |= f.FindCaseSensitively
        if self.whole_words.isChecked():
            result |= f.FindWholeWords
        return result

    def targets(self):
        tabs = self.editor.tab_widget
        if self.all_tabs.isChecked():
            return [tabs.widget(i) for i in range(tabs.count())]
        return [tabs.currentWidget()] if tabs.currentWidget() else []

    def schedule(self):
        self.work.stop()
        self.job = None
        if not self.isHidden():
            self.timer.start(100)

    def reset(self):
        self.timer.stop()
        self.work.stop()
        self.job = None
        self.total.clear()
        for edit in self.editor.tab_data:
            if edit.matches:
                edit.matches.clear()
                edit.highlight()

    def refresh(self):
        self.reset()
        if self.isHidden() or not self.find_input.text():
            return
        self.job = self.iter_matches()
        self.work.start(5)
        self.scan()

    def scan(self):
        clock = QElapsedTimer()
        clock.start()
        while self.job is not None and clock.elapsed() < 10:
            try:
                next(self.job)
            except StopIteration:
                self.job = None
                self.work.stop()

    def iter_matches(self):
        count = 0
        query, flags = self.find_input.text(), self.flags()
        for edit in self.targets():
            doc = edit.document()
            cursor = QTextCursor(doc)
            marks = []
            while True:
                cursor = doc.find(query, cursor, flags)
                if cursor.isNull():
                    break
                mark = QTextEdit.ExtraSelection()
                mark.cursor = cursor
                mark.format.setBackground(QColor("#ffe091"))
                mark.format.setForeground(QColor("#342400"))
                marks.append(mark)
                count += 1
                if count % 100 == 0:
                    self.total.setText(f"{t('Совпадений')}  {count}…")
                    yield
            edit.matches = marks
            edit.highlight()
        self.total.setText(f"{t('Совпадений')}  {count}")

    def find_next(self):
        return self._find(False)

    def find_previous(self):
        return self._find(True)

    def _find(self, backward):
        active = self.editor.get_current_text_edit()
        query = self.find_input.text()
        if not active or not query:
            return False
        pool = self.targets()
        start = pool.index(active)
        for step in range(len(pool) + 1):
            edit = pool[(start + (-step if backward else step)) % len(pool)]
            doc = edit.document()
            if step == 0:
                c = edit.textCursor()
                pos = c.selectionStart() if backward else c.selectionEnd()
            else:
                pos = doc.characterCount() - 1 if backward else 0
            match = doc.find(query, pos, self.flags(backward))
            if not match.isNull():
                self.editor.tab_widget.setCurrentWidget(edit)
                edit.setTextCursor(match)
                edit.ensureCursorVisible()
                return True
        self.editor.statusBar().showMessage(t("Текст не найден"), 2500)
        return False

    def replace_next(self):
        edit = self.editor.get_current_text_edit()
        query = self.find_input.text()
        if not edit or not query:
            return
        c = edit.textCursor()
        if c.hasSelection():
            match = edit.document().find(query, c.selectionStart(), self.flags())
            if (not match.isNull() and match.selectionStart() == c.selectionStart()
                    and match.selectionEnd() == c.selectionEnd()):
                c.insertText(self.replace_input.text())
                edit.setTextCursor(c)
        self.find_next()

    def replace_all(self):
        query, replacement = self.find_input.text(), self.replace_input.text()
        if not query:
            return 0
        targets = self.targets()
        b = QMessageBox.StandardButton
        if len(targets) > 1 and QMessageBox.question(self.editor, t("Заменить все"),
                t("Заменить во всех вкладках?"), b.Yes | b.No, b.No) != b.Yes:
            return 0
        count = 0
        for edit in targets:
            doc, flags = edit.document(), self.flags()
            cursor = QTextCursor(doc)
            cursor.beginEditBlock()
            try:
                while True:
                    match = doc.find(query, cursor, flags)
                    if match.isNull():
                        break
                    match.insertText(replacement)
                    cursor.setPosition(match.position())
                    count += 1
            finally:
                cursor.endEditBlock()
        self.editor.statusBar().showMessage(t("Выполнено замен — {}", count) if count else t("Текст не найден"), 3500)
        return count
