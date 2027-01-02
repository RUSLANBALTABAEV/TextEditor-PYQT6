from app.i18n import t
from datetime import datetime

from PyQt6.QtGui import QFont, QFontDatabase, QFontInfo
from PyQt6.QtWidgets import QDialog, QMessageBox, QPlainTextEdit

from app.ui.dialogs import font_dialog

from app.core.storage import raw_text


def default_font():
    f = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    installed = set(QFontDatabase.families())
    preferred = ("Cascadia Mono", "Consolas", "DejaVu Sans Mono")
    fallback = QFontInfo(f).family() or f.family() or next(iter(sorted(installed)), "Monospace")
    f.setFamily(next((s for s in preferred if s in installed), fallback))
    f.setPointSize(12)
    return f


class EditorCommands:
    def __init__(self, editor):
        self.editor = editor
        self.base_font = default_font()
        self.font = QFont(self.base_font)

    def current(self):
        return self.editor.space.focused()

    def undo(self):
        if self.current().multi:
            self.current().multi.clear()
        self.current().undo()

    def redo(self):
        self.current().redo()

    def cut(self):
        self.current().cut()

    def copy(self):
        self.current().copy()

    def paste(self):
        edit = self.current()
        if getattr(edit, "multi", None):
            from PyQt6.QtWidgets import QApplication

            edit.multi.write(QApplication.clipboard().text())
        else:
            edit.paste()

    def delete(self):
        self.current().textCursor().removeSelectedText()

    def select_all(self):
        self.current().selectAll()

    def insert_datetime(self):
        self.current().insertPlainText(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def setup_edit(self, edit):
        mode = QPlainTextEdit.LineWrapMode
        edit.setLineWrapMode(mode.WidgetWidth if self.editor.word_wrap else mode.NoWrap)
        edit.setFont(self.font)
        edit.indent = self.editor.tab_size
        edit.setTabStopDistance(self.editor.tab_size * edit.fontMetrics().horizontalAdvance(" "))
        edit.show_numbers = self.editor.show_numbers
        edit.update_gutter()

    def refresh_all(self):
        for edit in self.editor.tab_data:
            self.setup_edit(edit)
        projects = getattr(getattr(self.editor, "tools5", None), "projects", None)
        if projects:
            for i in range(projects.right.count()):
                view = projects.right.widget(i)
                view.colors = self.editor.theme_manager.get_theme_colors()
                self.setup_edit(view)
                view.highlight()
        if self.editor.space.second is not None:
            self.setup_edit(self.editor.space.second)
        self.editor.update_status()

    def toggle_word_wrap(self):
        self.editor.word_wrap = not self.editor.word_wrap
        self.editor.menu_manager.wrap_action.setChecked(self.editor.word_wrap)
        self.refresh_all()

    def restore_font(self, value):
        if not isinstance(value, str) or not value.partition(",")[0].strip() or len(value) > 1024:
            return
        font = QFont()
        if (
            font.fromString(value)
            and 1 <= font.pointSizeF() <= 512
            and font.family() in QFontDatabase.families()
        ):
            self.base_font = font
            self.font = QFont(font)

    def change_font(self):
        dialog = font_dialog(self.editor)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                chosen = dialog.selectedFont()
                if not 1 <= chosen.pointSizeF() <= 512:
                    QMessageBox.information(
                        self.editor, t("Шрифт"), t("Выберите размер от 1 до 512 пунктов.")
                    )
                    return
                self.base_font = QFont(chosen)
                self.zoom_reset()
        finally:
            dialog.deleteLater()

    def _zoom(self, delta):
        self.font.setPointSizeF(max(1, min(512, self.font.pointSizeF() + delta)))
        self.refresh_all()

    def zoom_in(self):
        self._zoom(1)

    def zoom_out(self):
        self._zoom(-1)

    def zoom_reset(self):
        self.font = QFont(self.base_font)
        self.refresh_all()

    def show_statistics(self):
        text = raw_text(self.current())
        stats = (
            ("Строк", self.current().blockCount()),
            ("Слов", len(text.split())),
            ("Символов", len(text)),
            ("Без пробельных символов", sum(not c.isspace() for c in text)),
        )
        QMessageBox.information(
            self.editor, t("Статистика документа"), "\n".join(f"{t(key)}   {n}" for key, n in stats)
        )
