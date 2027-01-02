"""Запуск TextEditor. Аргументы командной строки могут быть путями к файлам."""

import sys

sys.dont_write_bytecode = True

if __name__ == "__main__" and sys.argv[1:] == ["--text-tool"]:
    from app.worker import run

    sys.exit(run())

import tempfile
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox
from app.core.instance import Instance
from app.i18n import t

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
        if (
            APP_TITLE != license_dialog.heading.text()
            or "MIT License" not in license_dialog.body.toPlainText()
        ):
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
        if not editor.file_manager.export_pdf(root / "test.pdf"):
            return 11
        if not (root / "test.pdf").read_bytes().startswith(b"%PDF-"):
            return 12
        for language in ("uz", "en", "ru"):
            editor.language = language
            editor.apply_preferences()
        from app.features.extensions import worker_request
        from app.features.coding import configure_mode

        if worker_request(editor, "csv", ["one,two\nПривет,🙂"]) != [["one", "two"], ["Привет", "🙂"]]:
            return 13
        configure_mode(editor.get_current_text_edit(), "test.py")
        editor.space.split()
        if editor.space.second.toPlainText() != "Готово":
            return 14
        editor.space.split()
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
    args = sys.argv[1:]
    safe = "--safe-mode" in args
    if safe:
        args.remove("--safe-mode")
    from app.v5.profile import migrate
    from app.v5.editions import preview
    import os

    try:
        root = Path.home() / ".texteditor"
        if preview() != "open":
            root = root / ("preview-" + preview())
        folder = migrate(root, safe)
        instance = Instance(folder)
        if not instance.start(args):
            return 0
    except OSError as exc:
        QMessageBox.critical(
            None,
            APP_TITLE,
            t("Закройте другой экземпляр TextEditor и повторите попытку.") + "\n" + str(exc),
        )
        return 1
    try:
        editor = TextEditorApp(profile=folder, safe=safe)

        def open_requested(paths):
            if editor.isMinimized():
                editor.showNormal()
            editor.open_paths(paths)
            editor.raise_()
            editor.activateWindow()

        instance.requested.connect(open_requested)
        editor.show()
        editor.open_paths(args)
        from app.v5.common import guard

        if not args and not os.getenv("TEXTEDITOR_VERIFY"):
            QTimer.singleShot(0, guard(editor, editor.tools5.startup))
        return app.exec()
    finally:
        instance.stop()


if __name__ == "__main__":
    sys.exit(main())
