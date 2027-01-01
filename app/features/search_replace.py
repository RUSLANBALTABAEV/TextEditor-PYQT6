"""Поиск и замена в текущем документе с общими параметрами."""
from PyQt6.QtGui import QTextDocument, QTextCursor
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLineEdit, QPushButton,
                             QLabel, QCheckBox)


class SearchReplaceWidget(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setObjectName("search")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 10, 16, 10)
        first = QHBoxLayout()
        outer.addLayout(first)
        label = QLabel("Найти")
        label.setFixedWidth(78)
        first.addWidget(label)
        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Текст для поиска")
        self.find_input.returnPressed.connect(self.find_next)
        first.addWidget(self.find_input, 1)
        self.previous_btn = QPushButton("Назад")
        self.previous_btn.clicked.connect(self.find_previous)
        first.addWidget(self.previous_btn)
        self.next_btn = QPushButton("Найти")
        self.next_btn.clicked.connect(self.find_next)
        first.addWidget(self.next_btn)
        self.case_sensitive = QCheckBox("Учитывать регистр")
        self.whole_words = QCheckBox("Целые слова")
        first.addSpacing(12)
        first.addWidget(self.case_sensitive)
        first.addWidget(self.whole_words)
        first.addSpacing(10)
        close = QPushButton("×")
        close.setToolTip("Закрыть (Esc)")
        close.setFixedWidth(32)
        close.clicked.connect(self.hide)
        first.addWidget(close)
        self.replace_row = QWidget()
        row = QHBoxLayout(self.replace_row)
        row.setContentsMargins(0, 0, 0, 0)
        replace_label = QLabel("Заменить")
        replace_label.setFixedWidth(78)
        row.addWidget(replace_label)
        self.replace_input = QLineEdit()
        self.replace_input.setPlaceholderText("Новый текст")
        self.replace_input.returnPressed.connect(self.replace_next)
        row.addWidget(self.replace_input, 1)
        self.replace_btn = QPushButton("Заменить")
        self.replace_all_btn = QPushButton("Заменить все")
        self.replace_all_btn.setObjectName("primary")
        self.replace_btn.clicked.connect(self.replace_next)
        self.replace_all_btn.clicked.connect(self.replace_all)
        row.addWidget(self.replace_btn)
        row.addWidget(self.replace_all_btn)
        outer.addWidget(self.replace_row)
        self.hide()

    def show_search(self):
        self.replace_row.hide()
        self.show()
        self.find_input.setFocus()
        self.find_input.selectAll()

    def show_replace(self):
        self.show_search()
        self.replace_row.show()

    def hideEvent(self, event):
        super().hideEvent(event)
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

    def find_next(self):
        return self._find(False)

    def find_previous(self):
        return self._find(True)

    def _find(self, backward):
        edit = self.editor.get_current_text_edit()
        query = self.find_input.text()
        if not edit or not query:
            return False
        cursor, doc = edit.textCursor(), edit.document()
        cursor.setPosition(cursor.selectionStart() if backward else cursor.selectionEnd())
        match = doc.find(query, cursor, self.flags(backward))
        if match.isNull():
            cursor.movePosition(QTextCursor.MoveOperation.End if backward else QTextCursor.MoveOperation.Start)
            match = doc.find(query, cursor, self.flags(backward))
        if match.isNull():
            self.editor.statusBar().showMessage("Текст не найден", 2500)
            return False
        edit.setTextCursor(match)
        edit.ensureCursorVisible()
        return True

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
        edit = self.editor.get_current_text_edit()
        query, replacement = self.find_input.text(), self.replace_input.text()
        if not edit or not query:
            return 0
        doc, flags = edit.document(), self.flags()
        cursor = QTextCursor(doc)
        count = 0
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
        self.editor.statusBar().showMessage(f"Выполнено замен — {count}" if count else "Текст не найден", 3500)
        return count
