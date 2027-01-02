"""Диалоги и локализация. Все окна используют палитру редактора."""

from pathlib import Path
import sys

from app.i18n import t, use_language
from PyQt6.QtGui import QFont, QFontInfo
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFontDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QTextBrowser,
    QGroupBox,
    QLineEdit,
)

from app.v5.editions import NAMES
from app.utils.constants import APP_TITLE

ROOT = Path(__file__).resolve().parents[2]


def configure_ui():
    """Один стиль и один переводчик на процесс, включая окна из сборки."""
    app = QApplication.instance()
    if not getattr(app, "_editor_style", False):
        app.setStyle("Fusion")
        if sys.platform == "win32":
            from PyQt6.QtGui import QFontDatabase

            fonts = QFontDatabase.families()
            for family in ("Segoe UI Variable Text", "Segoe UI"):
                if family in fonts:
                    app.setFont(QFont(family, 10))
                    break
        app._editor_style = True
    use_language("ru")


def font_dialog(editor, font=None):
    initial = QFont(font or editor.editor_commands.font)
    # У ряда семейств первое начертание в системном списке — жирный курсив.
    # Qt выбирает его, если у входного QFont не задано точное имя начертания.
    initial.setStyleName(QFontInfo(initial).styleName())
    dialog = QFontDialog(initial, editor)
    dialog.setOption(QFontDialog.FontDialogOption.DontUseNativeDialog, True)
    dialog.setWindowTitle(t("Выбор шрифта"))
    dialog.setObjectName("chooseFont")
    dialog.setPalette(editor.palette())
    dialog.resize(636, 444)
    for group in dialog.findChildren(QGroupBox):
        preview = group.findChild(QLineEdit)
        if preview is not None:
            preview.setText("Аа Бб Яя   Aa Zz   123")
            preview.setAccessibleName(t("Пример шрифта"))
    buttons = dialog.findChild(QDialogButtonBox)
    if buttons:
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok:
            ok.setText(t("Применить"))
            ok.setObjectName("primary")
    return dialog


class LicenseDialog(QDialog):
    def __init__(self, editor):
        super().__init__(editor)
        self.setWindowTitle(t("Лицензионное соглашение") + " — " + APP_TITLE)
        self.setObjectName("license")
        self.setPalette(editor.palette())
        self.resize(640, 494)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(21, 16, 21, 17)
        layout.setSpacing(12)
        self.heading = QLabel(APP_TITLE)
        self.heading.setObjectName("dialogHeading")
        layout.addWidget(self.heading)
        layout.addWidget(QLabel(NAMES[editor.tier] + "  ·  " + t("Лицензия исходного кода")))
        self.body = QTextBrowser()
        self.body.setOpenExternalLinks(False)
        self.body.setAccessibleName(t("Текст лицензии"))
        self.body.document().setDocumentMargin(13)
        try:
            text = (ROOT / "LICENSE.txt").read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            text = t("Не удалось прочитать LICENSE.txt. Проверьте комплектность поставки.")
        self.body.setPlainText(text.removeprefix(APP_TITLE).lstrip())
        layout.addWidget(self.body, 1)
        note = QLabel(t("Исходное уведомление хранится в NOTICE.txt. У Qt и PyQt6 свои лицензии."))
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox()
        copy = buttons.addButton(t("Скопировать"), QDialogButtonBox.ButtonRole.ActionRole)
        copy.clicked.connect(self.copy_text)
        self.copy_button = copy
        close = QPushButton(t("Закрыть"))
        close.setObjectName("primary")
        close.setDefault(True)
        buttons.addButton(close, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def copy_text(self):
        QApplication.clipboard().setText(f"{APP_TITLE}\n\n{self.body.toPlainText()}")
        self.copy_button.setText(t("Скопировано"))
