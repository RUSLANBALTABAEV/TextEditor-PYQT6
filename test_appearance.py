"""Регрессии палитры, русских окон, настроек и номера версии."""
import tempfile
from pathlib import Path
import unittest

from app.qt_checks import prepare_qt_checks

prepare_qt_checks()

from PyQt6.QtCore import QCoreApplication, QEvent, QTimer
from PyQt6.QtGui import QColor, QFont, QFontInfo, QPalette
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialogButtonBox, QFontDialog,
    QGroupBox, QInputDialog, QLineEdit, QListView, QLabel, QSpinBox,
)

from app import __version__
from app.features.theme_manager import THEMES
from app.texteditor import TextEditorApp
from app.ui.dialogs import LicenseDialog, ROOT, font_dialog
from app.utils.constants import APP_TITLE


class AppearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["AppearanceTests"])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = Path(tmp.name)
        self.w = self.window()

    def window(self):
        w = TextEditorApp(profile=self.profile)
        def dispose():
            w.autosave_timer.stop()
            w.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.addCleanup(dispose)
        return w

    def test_license_version_and_notice(self):
        d = LicenseDialog(self.w)
        self.assertEqual(APP_TITLE, f"TextEditor {__version__}")
        self.assertEqual(d.heading.text(), APP_TITLE)
        self.assertIn(APP_TITLE, d.windowTitle())
        self.assertIn(APP_TITLE, self.w.windowTitle())
        self.assertEqual((ROOT / "LICENSE.txt").read_text(encoding="utf-8").splitlines()[0], APP_TITLE)
        self.assertIn("MIT License", d.body.toPlainText())
        self.assertNotIn("3.4", d.body.toPlainText())
        self.assertTrue(d.body.isReadOnly())
        self.assertIn("Copyright (c) 2024", (ROOT / "NOTICE.txt").read_text(encoding="utf-8"))

    def test_font_dialog_russian(self):
        d = font_dialog(self.w)
        self.assertTrue(d.testOption(QFontDialog.FontDialogOption.DontUseNativeDialog))
        self.assertEqual("Выбор шрифта", d.windowTitle())
        self.assertIn("Эффекты", [g.title() for g in d.findChildren(QGroupBox)])
        self.assertIn("Пример", [g.title() for g in d.findChildren(QGroupBox)])
        self.assertTrue(any("Шрифт" in l.text() for l in d.findChildren(QLabel)))
        self.assertTrue(any("Яя" in le.text() for le in d.findChildren(QLineEdit)))
        buttons = d.findChild(QDialogButtonBox)
        self.assertIn("Отмена", buttons.button(QDialogButtonBox.StandardButton.Cancel).text())

    def test_all_themes_override_opposite_system_colors(self):
        r = QPalette.ColorRole
        for name, colors in THEMES.items():
            with self.subTest(theme=name):
                other = THEMES["dark" if name in ("blue", "light") else "light"]
                pal = self.app.palette()
                for role, tag in ((r.Base, "paper"), (r.Window, "panel"),
                                  (r.WindowText, "ink"), (r.Text, "ink")):
                    pal.setColor(role, QColor(other[tag]))
                self.app.setPalette(pal)
                self.w.theme_manager.change_theme(name)
                self.assertEqual(self.w.palette().windowText().color().name(), colors["ink"])
                d = font_dialog(self.w)
                d.show()
                self.app.processEvents()
                try:
                    self.assertGreaterEqual(len(d.findChildren(QListView)), 3)
                    for view in d.findChildren(QListView) + d.findChildren(QComboBox):
                        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
                            self.assertEqual(view.palette().color(group, r.Base).name(), colors["paper"])
                            self.assertEqual(view.palette().color(group, r.Text).name(), colors["ink"])
                    for section in d.findChildren(QGroupBox) + d.findChildren(QCheckBox):
                        self.assertEqual(section.palette().windowText().color().name(), colors["ink"])
                finally:
                    d.reject()

    def test_native_font_matches_preview(self):
        d = font_dialog(self.w)
        current = self.w.editor_commands.font
        self.assertEqual(d.currentFont().family(), QFontInfo(current).family())
        self.assertEqual(d.currentFont().weight(), QFontInfo(current).weight())
        self.assertEqual(d.currentFont().italic(), current.italic())

    def test_apply_and_cancel_in_real_dialog(self):
        initial = self.w.editor_commands.font.pointSize()
        self.w.new_tab()
        def choose(accept):
            d = self.app.activeModalWidget()
            if isinstance(d, QFontDialog):
                f = QFont(d.currentFont())
                f.setPointSize(17)
                f.setUnderline(True)
                d.setCurrentFont(f)
                d.accept() if accept else d.reject()
            elif d is not None:
                d.close()
        QTimer.singleShot(30, lambda: choose(False))
        self.w.editor_commands.change_font()
        self.assertEqual(self.w.editor_commands.font.pointSize(), initial)
        QTimer.singleShot(30, lambda: choose(True))
        self.w.editor_commands.change_font()
        for edit in self.w.tab_data:
            self.assertEqual(edit.font().pointSize(), 17)
            self.assertTrue(edit.font().underline())
            self.assertFalse(edit.document().isModified())

    def test_font_restore_and_zoom_reset(self):
        cmds = self.w.editor_commands
        f = QFont(cmds.base_font)
        f.setPointSize(16)
        f.setBold(True)
        f.setItalic(True)
        f.setStrikeOut(True)
        cmds.restore_font(f.toString())
        self.w.theme_manager.change_theme("dark")
        cmds.zoom_in()
        self.assertEqual(cmds.font.pointSize(), 17)
        cmds.zoom_reset()
        self.w.new_tab()
        self.assertEqual(self.w.get_current_text_edit().font().pointSize(), 16)
        cmds.zoom_out()
        self.assertTrue(self.w.session_manager.save_session())
        restored = self.window()
        self.assertEqual(restored.theme, "dark")
        font = restored.get_current_text_edit().font()
        self.assertEqual(font.pointSize(), 16)
        self.assertTrue(font.bold() and font.italic() and font.strikeOut())

    def test_invalid_font_falls_back(self):
        self.w.session_file.write_text('{"font": ["bad"], "theme": "blue"}', encoding="utf-8")
        clone = self.window()
        self.assertEqual(clone.theme, "blue")
        self.assertEqual(clone.editor_commands.font.pointSize(), 12)

    def test_theme_preserves_font_text_and_undo(self):
        e = self.w.get_current_text_edit()
        self.w.editor_commands.zoom_in()
        before = e.font().pointSize()
        e.insertPlainText("Здравствуйте")
        for name in THEMES:
            self.w.menu_manager.themes[name].trigger()
            self.assertEqual(e.font().pointSize(), before)
            self.assertEqual(e.toPlainText(), "Здравствуйте")
            self.assertTrue(e.document().isModified())
        e.undo()
        self.assertEqual(e.toPlainText(), "")

    def test_other_dialogs_in_each_theme(self):
        for name, colors in THEMES.items():
            self.w.theme_manager.change_theme(name)
            license_dialog = LicenseDialog(self.w)
            interval = QInputDialog(self.w)
            interval.setInputMode(QInputDialog.InputMode.IntInput)
            interval.setIntValue(10)
            for d in (license_dialog, interval):
                d.show()
                self.app.processEvents()
                self.assertEqual(d.palette().window().color().name(), colors["panel"])
                self.assertEqual(d.palette().windowText().color().name(), colors["ink"])
                d.reject()
            self.assertEqual(interval.findChild(QSpinBox).value(), 10)
            self.assertEqual(license_dialog.body.palette().text().color().name(), colors["ink"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
