"""Обычный текст с нумерацией видимых блоков."""

from PyQt6.QtCore import Qt, QRect, pyqtSignal
from app.features.coding import key_for_code
from PyQt6.QtGui import QPainter, QColor, QTextFormat, QTextCursor
from PyQt6.QtWidgets import QPlainTextEdit, QWidget, QTextEdit


class Bookmarks:
    """Cursors stay attached to text as other lines are inserted or removed."""

    def __init__(self, editor):
        self.editor = editor
        self.items = []

    def __iter__(self):
        return iter({c.blockNumber() for c in self.items if not c.isNull()})

    def clear(self):
        self.items.clear()

    def update(self, numbers):
        seen = set(self)
        for n in numbers:
            if n not in seen:
                self.items.append(QTextCursor(self.editor.document().findBlockByNumber(n)))
                seen.add(n)

    def toggle(self, n):
        if n in self:
            self.items[:] = [c for c in self.items if c.blockNumber() != n]
        else:
            self.update([n])


class Gutter(QWidget):
    def paintEvent(self, event):
        editor = self.parentWidget()
        colors = editor.colors
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor(colors["paper"]))
        painter.setFont(editor.font())
        block = editor.firstVisibleBlock()
        active = editor.textCursor().blockNumber()
        marked = set(editor.bookmarks)
        while block.isValid():
            top = round(editor.blockBoundingGeometry(block).translated(editor.contentOffset()).top())
            if top > event.rect().bottom():
                break
            number = block.blockNumber()
            if block.isVisible():
                if number in marked:
                    painter.setBrush(QColor(colors["accent"]))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(4, top + 5, 7, 7)
                painter.setPen(QColor(colors["accent" if active == number else "subtle"]))
                painter.drawText(
                    QRect(0, top, self.width() - 14, editor.fontMetrics().height()),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(number + 1),
                )
            block = block.next()


class DocumentEdit(QPlainTextEdit):
    zoom_requested = pyqtSignal(int)
    paths_dropped = pyqtSignal(list)

    def __init__(self, colors):
        super().__init__()
        self.colors = colors
        self.pairs = []
        self.multi = None
        self.matches = []
        self.bookmarks = Bookmarks(self)
        self.indent = 4
        self.wheel_delta = 0
        self.show_numbers = True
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
        self.gutter.setVisible(self.show_numbers)
        if not self.show_numbers:
            width = 0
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
        self.setExtraSelections(
            [selection, *self.matches, *self.pairs, *(self.multi.marks() if self.multi else [])]
        )
        self.gutter.update()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if hasattr(self.window(), "statusbar_manager"):
            self.window().update_status()

    def mousePressEvent(self, event):
        if self.multi:
            self.multi.clear()
        super().mousePressEvent(event)

    def setTextCursor(self, cursor):
        if not cursor.block().isVisible():
            doc = self.document()
            b = doc.begin()
            while b.isValid():
                if not b.isVisible():
                    b.setVisible(True)
                    b.setLineCount(1)
                b = b.next()
            doc.markContentsDirty(0, doc.characterCount())
        super().setTextCursor(cursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not getattr(self, "code_mode", ""):
            return
        b = self.firstVisibleBlock()
        painter = QPainter(self.viewport())
        color = QColor(self.colors["subtle"])
        color.setAlpha(70)
        painter.setPen(color)
        while b.isValid():
            rect = self.blockBoundingGeometry(b).translated(self.contentOffset())
            if rect.top() > event.rect().bottom():
                break
            if b.isVisible():
                text = b.text()[:200].expandtabs(self.indent)
                count = len(text) - len(text.lstrip())
                for col in range(self.indent, count + 1, self.indent):
                    x = int(
                        self.contentOffset().x()
                        + self.document().documentMargin()
                        + col * self.fontMetrics().horizontalAdvance(" ")
                    )
                    painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
            b = b.next()
        painter.end()

    def keyPressEvent(self, event):
        if getattr(self, "placeholders", []) and event.key() == Qt.Key.Key_Tab:
            self.setTextCursor(self.placeholders.pop(0))
            return
        if self.multi and self.multi.key(event):
            return
        if not key_for_code(self, event):
            super().keyPressEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.wheel_delta += event.angleDelta().y() or event.pixelDelta().y()
            steps = int(self.wheel_delta / 120)
            if steps:
                self.wheel_delta -= 120 * steps
                self.zoom_requested.emit(steps)
            event.accept()
        else:
            super().wheelEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            accept_files(event)
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            accept_files(event)
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            paths = accept_files(event)
            if paths:
                self.paths_dropped.emit(paths)
        else:
            super().dropEvent(event)


def accept_files(event):
    paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
    if paths and event.possibleActions() & Qt.DropAction.CopyAction:
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        return paths
    event.ignore()
    return []
