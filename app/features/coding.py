"""Code-specific operations on plain text documents."""

import json
import re
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QSyntaxHighlighter, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QTextBrowser, QDockWidget
from pygments.lexers.python import PythonLexer
from pygments.lexers.data import JsonLexer
from pygments.lexers.html import HtmlLexer
from pygments.lexers.markup import MarkdownLexer
from pygments.lexers.web import JavascriptLexer, CssLexer
from pygments.lexers.shell import BashLexer, PowerShellLexer
from pygments.lexers.sql import SqlLexer
from pygments.token import Comment, Keyword, String, Number, Name, Generic, Operator
from app.core.storage import raw_text
from app.i18n import t

MODES = {
    ".py": PythonLexer,
    ".pyw": PythonLexer,
    ".json": JsonLexer,
    ".html": HtmlLexer,
    ".htm": HtmlLexer,
    ".md": MarkdownLexer,
    ".markdown": MarkdownLexer,
    ".css": CssLexer,
    ".js": JavascriptLexer,
    ".sh": BashLexer,
    ".zsh": BashLexer,
    ".ps1": PowerShellLexer,
    ".sql": SqlLexer,
}
KEEP = QTextCursor.MoveMode.KeepAnchor


def u16(s):
    return len(s.encode("utf-16-le")) // 2


def replace_region(edit, text, selection=False):
    c = edit.textCursor()
    if not selection or not c.hasSelection():
        c.select(QTextCursor.SelectionType.Document)
    c.beginEditBlock()
    c.insertText(text)
    c.endEditBlock()
    edit.setTextCursor(c)


def lines(edit, mode):
    c = edit.textCursor()
    selected = c.hasSelection()
    if selected:
        start = edit.document().findBlock(c.selectionStart())
        end = edit.document().findBlock(max(c.selectionStart(), c.selectionEnd() - 1))
        c.setPosition(start.position())
        c.setPosition(end.position() + end.length() - 1, KEEP)
        edit.setTextCursor(c)
        text = c.selectedText().replace("\u2029", "\n")
    else:
        text = raw_text(edit)
    trailing = text.endswith("\n")
    values = text.removesuffix("\n").split("\n")
    if mode in ("asc", "desc"):
        values.sort(key=str.casefold, reverse=mode == "desc")
    elif mode == "unique":
        values = list(dict.fromkeys(values))
    elif mode == "empty":
        values = [v for v in values if v.strip()]
    elif mode == "trim":
        values = [v.rstrip() for v in values]
    else:
        return
    replace_region(edit, "\n".join(values) + ("\n" if trailing and values else ""), selected)


class Colorizer(QSyntaxHighlighter):
    def __init__(self, edit, lexer):
        self.edit = edit
        self.lexer = lexer(stripnl=False, ensurenl=False)
        super().__init__(edit.document())

    def highlightBlock(self, text):
        if len(text) > 12000 or not text:
            return
        light = QColor(self.edit.colors["paper"]).lightness() > 130
        palette = (
            ("#52734a", "#7435b5", "#ae430a", "#0656b1", "#046c75", "#ac1461")
            if light
            else ("#9ebc93", "#d6a7ff", "#ffb785", "#8fcaff", "#6de3c4", "#ff94c4")
        )
        offset = 0
        source = text + "\n" if isinstance(self.lexer, MarkdownLexer) else text
        for _, token, part in self.lexer.get_tokens_unprocessed(source):
            length = u16(part.rstrip("\n"))
            if not length:
                continue
            for idx, typ in enumerate(
                (
                    Comment,
                    Keyword,
                    String,
                    Number,
                    Name.Function,
                    Generic,
                    Name.Tag,
                    Name.Attribute,
                    Name.Builtin,
                    Name.Decorator,
                    Operator,
                )
            ):
                if token in typ:
                    self.setFormat(offset, length, QColor(palette[(0, 1, 2, 3, 4, 5, 1, 3, 4, 5, 5)[idx]]))
                    break
            offset += length


def configure_mode(edit, name):
    mode = Path(name).suffix.lower()
    kind = MODES.get(mode)
    current = getattr(edit, "syntax", None)
    edit.code_mode = mode if kind else ""
    if current:
        if kind and isinstance(current.lexer, kind):
            return
        current.setDocument(None)
        current.deleteLater()
    edit.syntax = Colorizer(edit, kind) if kind and edit.document().characterCount() < 1_000_000 else None


def key_for_code(edit, event):
    if not getattr(edit, "code_mode", "") or edit.isReadOnly():
        return False
    if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
        return False
    text = event.text()
    c = edit.textCursor()
    left = c.block().text().encode("utf-16-le")[: c.positionInBlock() * 2].decode("utf-16-le", "ignore")
    right = edit.document().characterAt(c.position())
    pairs = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
    if event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
        pad = re.match(r"[ \t]*", left)[0]
        extra = left.rstrip().endswith((":", "{", "(", "["))
        middle = "\n" + pad + (" " * edit.indent if extra else "")
        suffix = "\n" + pad if extra and right and right == pairs.get(left[-1:]) else ""
        c.insertText(middle + suffix)
        c.setPosition(c.position() - len(suffix))
    elif text and text in pairs.values() and right == text and not c.hasSelection():
        c.movePosition(QTextCursor.MoveOperation.Right)
    elif text in pairs and not (text in "'\"" and left[-1:].isalnum() and not c.hasSelection()):
        selected = c.selectedText()
        c.insertText(text + selected + pairs[text])
        c.movePosition(QTextCursor.MoveOperation.Left)
    elif (
        event.key() == Qt.Key.Key_Backspace
        and left
        and pairs.get(left[-1]) == right
        and not c.hasSelection()
    ):
        c.beginEditBlock()
        c.deleteChar()
        c.deletePreviousChar()
        c.endEditBlock()
    else:
        return False
    edit.setTextCursor(c)
    return True


def check_json(edit, pretty=False):
    try:
        value = json.loads(raw_text(edit), parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
    except json.JSONDecodeError as e:
        c = edit.textCursor()
        c.setPosition(u16(e.doc[: e.pos]))
        c.movePosition(QTextCursor.MoveOperation.Right, KEEP)
        edit.setTextCursor(c)
        edit.centerCursor()
        return f"{t('Стр.')} {e.lineno}   {t('Столб.')} {e.colno}  ·  {e.msg}"
    except (ValueError, RecursionError) as e:
        return str(e)
    if pretty:
        replace_region(edit, json.dumps(value, ensure_ascii=False, indent=edit.indent, allow_nan=False))
    return None


class SafeMarkdown(QTextBrowser):
    def loadResource(self, kind, url):
        return None

    def render_markdown(self, text):
        opts = QTextDocument.MarkdownFeature
        self.document().setMarkdown(text, opts.MarkdownDialectGitHub | opts.MarkdownNoHTML)


class MarkdownDock(QDockWidget):
    def __init__(self, w):
        super().__init__("Markdown", w)
        self.w = w
        self.browser = SafeMarkdown()
        self.browser.setMinimumWidth(210)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.setWidget(self.browser)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        self.visibilityChanged.connect(self.refresh)
        w.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self)
        self.hide()

    def refresh(self):
        edit = self.w.get_current_text_edit()
        if self.isVisible() and edit:
            self.browser.render_markdown(raw_text(edit))
            self.sync(edit)

    def sync(self, edit):
        if not self.isVisible() or edit is not self.w.get_current_text_edit():
            return
        line = edit.firstVisibleBlock().blockNumber() + 1
        hits = [s for a, b, s in getattr(edit, "outline", []) if a <= line]
        if hits and edit.code_mode in (".md", ".markdown"):
            c = self.browser.document().find(hits[-1])
            if not c.isNull():
                self.browser.verticalScrollBar().setValue(
                    int(self.browser.document().documentLayout().blockBoundingRect(c.block()).top())
                )
                return
        src = edit.verticalScrollBar()
        dst = self.browser.verticalScrollBar()
        dst.setValue(round(src.value() * dst.maximum() / max(1, src.maximum())))
