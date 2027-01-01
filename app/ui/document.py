"""Обычный текст с нумерацией видимых блоков."""
from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import QPainter, QColor, QTextFormat
from PyQt6.QtWidgets import QPlainTextEdit, QWidget, QTextEdit


class Gutter(QWidget):
    def paintEvent(self, event):
        editor = self.parentWidget()
        colors = editor.colors
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor(colors["paper"]))
        painter.setFont(editor.font())
        block = editor.firstVisibleBlock()
        active = editor.textCursor().blockNumber()
        while block.isValid():
            top = round(editor.blockBoundingGeometry(block).translated(editor.contentOffset()).top())
            if top > event.rect().bottom():
                break
            number = block.blockNumber()
            if block.isVisible():
                painter.setPen(QColor(colors["accent" if active == number else "subtle"]))
                painter.drawText(QRect(0, top, self.width() - 14, editor.fontMetrics().height()),
                                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                                 str(number + 1))
            block = block.next()


class DocumentEdit(QPlainTextEdit):
    def __init__(self, colors):
        super().__init__()
        self.colors = colors
        self.gutter = Gutter(self)
        self.blockCountChanged.connect(self.update_gutter)
        self.updateRequest.connect(self.update_numbers)
        self.cursorPositionChanged.connect(self.highlight)
        self.setFrameShape(self.Shape.NoFrame)
        self.document().setDocumentMargin(12)
        self.setCursorWidth(2)
        self.setCenterOnScroll(False)
        self.update_gutter()
        self.highlight()

    def setPlainText(self, text):
        super().setPlainText(text)
        self.document().setModified(True)

    def clear(self):
        super().clear()
        self.document().setModified(True)

    def update_gutter(self):
        width = 28 + max(2, len(str(self.blockCount()))) * self.fontMetrics().horizontalAdvance("9")
        self.setViewportMargins(width, 0, 0, 0)
        self.gutter.setGeometry(0, 0, width, self.contentsRect().height())
        self.gutter.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_gutter()

    def update_numbers(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())

    def highlight(self):
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(self.colors["row"]))
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        selection.cursor = self.textCursor()
        selection.cursor.clearSelection()
        self.setExtraSelections([selection])
        self.gutter.update()
