"""Запуск TextEditor. Аргументы командной строки могут быть путями к файлам."""
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from app import __version__
from app.qt_checks import prepare_qt_checks
from app.texteditor import TextEditorApp
from app.ui.dialogs import font_dialog, LicenseDialog, ROOT
from app.utils.constants import APP_TITLE


def smoke_test(app):
    """Проверка упакованного приложения без обращения к обычному профилю."""
    with tempfile.TemporaryDirectory(prefix="TextEditor-check-") as directory:
        root = Path(directory)
        path = root / "Проверка.txt"
        path.write_text("Тест", encoding="utf-8")
        editor = TextEditorApp(profile=root / "profile")
        editor.show()
        app.processEvents()
        if editor.windowIcon().isNull() or not editor.isVisible():
            return 2
        if not getattr(app, "_editor_ru", None) or not (ROOT / "NOTICE.txt").is_file():
            return 7
        if (ROOT / "LICENSE.txt").read_text(encoding="utf-8").splitlines()[0] != APP_TITLE:
            return 8
        editor.theme_manager.change_theme("blue")
        picker = font_dialog(editor)
        picker.show()
        app.processEvents()
        if not picker.currentFont().family() or picker.currentFont().pointSize() <= 0:
            return 10
        picker.reject()
        license_dialog = LicenseDialog(editor)
        if APP_TITLE != license_dialog.heading.text() or "MIT License" not in license_dialog.body.toPlainText():
            return 9
        if not editor.file_manager.open_file(str(path)):
            return 3
        search = editor.search_replace_widget
        search.find_input.setText("Тест")
        search.replace_input.setText("Готово")
        if search.replace_all() != 1 or not editor.file_manager.save_file():
            return 4
        if path.read_text(encoding="utf-8") != "Готово":
            return 5
        QTimer.singleShot(100, editor.close)
        QTimer.singleShot(5000, lambda: app.exit(6))
        return app.exec()


def main():
    checking = sys.argv[1:] == ["--smoke-test"]
    if checking:
        prepare_qt_checks()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("TextEditor")
    app.setApplicationVersion(__version__)
    if checking:
        return smoke_test(app)
    editor = TextEditorApp()
    for path in sys.argv[1:]:
        editor.file_manager.open_file(path)
    editor.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
