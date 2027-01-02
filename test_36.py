"""TextEditor 5.0 integration checks. Every profile and document is disposable."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from contextlib import ExitStack

from app.qt_checks import prepare_qt_checks
prepare_qt_checks()
from PyQt6.QtCore import Qt, QCoreApplication, QEvent, QUrl, QMimeData, QPoint, QPointF, QTimer
from PyQt6.QtGui import QWheelEvent, QDropEvent, QDragEnterEvent
from PyQt6.QtPrintSupport import QPrintPreviewDialog
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox, QInputDialog
from PyQt6.QtTest import QTest
from app.core.instance import Instance
from app.features import theme_manager
from app.ui.preferences import Preferences
from app.ui.dialogs import font_dialog
from app.texteditor import TextEditorApp
from app.i18n import CATALOG
from app import __version__


B = QMessageBox.StandardButton
ROOT = Path(__file__).resolve().parent


class Release36(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["Release36"])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="Тест 36 ")))
        self.profile = self.root / "profile"
        self.ask = stack.enter_context(patch.object(QMessageBox, "question", return_value=B.Cancel))
        self.error = stack.enter_context(patch.object(QMessageBox, "critical", return_value=B.Ok))
        self.warning = stack.enter_context(patch.object(QMessageBox, "warning", return_value=B.Ok))
        self.w = self.create()
        self.files = self.w.file_manager
        self.s = self.w.search_replace_widget
        self.edit = self.w.get_current_text_edit()

    def create(self):
        w = TextEditorApp(profile=self.profile)
        def dispose():
            w.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.addCleanup(dispose)
        return w

    def write(self, name="Бир файл.txt", text="Привет"):
        p = self.root / name
        p.write_bytes(text.encode("utf-8"))
        return p

    def test_version(self):
        self.assertEqual(__version__, "5.0")
        self.assertIn("5.0", self.w.windowTitle())
        self.assertIn("preflight.py", (ROOT / "build_windows.bat").read_text(encoding="utf-8"))

    def test_languages(self):
        self.edit.insertPlainText("Salom")
        d = Preferences(self.w)
        for lang, title, filename in (("en", "Settings", "File"), ("uz", "Sozlamalar", "Fayl"),
                                      ("ru", "Настройки", "Файл")):
            d.language.setCurrentIndex(d.language.findData(lang))
            self.assertTrue(d.apply())
            self.assertEqual(d.windowTitle(), title)
            self.assertEqual(self.w.menuBar().actions()[0].text(), filename)
            self.assertEqual(self.edit.toPlainText(), "Salom")
            picker = font_dialog(self.w)
            self.assertTrue(picker.windowTitle())
            self.assertTrue(self.edit.document().isUndoAvailable())
        for source, options in CATALOG.items():
            self.assertEqual(set(options), {"en", "uz"})
            for value in options.values():
                self.assertTrue(value)
                self.assertEqual(source.count("{}"), value.count("{}"))

    def test_preferences_cancel(self):
        d = Preferences(self.w)
        d.theme.setCurrentIndex(2)
        d.numbers.setChecked(False)
        d.reject()
        self.assertEqual(self.w.theme, "system")
        self.assertTrue(self.edit.show_numbers)

    def test_preferences_persist(self):
        d = Preferences(self.w)
        d.theme.setCurrentIndex(d.theme.findData("blue"))
        d.numbers.setChecked(False)
        d.width_box.setValue(8)
        d.toolbar.setChecked(False)
        d.eol.setCurrentIndex(1)
        d.autosave.setChecked(True)
        d.snapshots.setChecked(False)
        d.interval.setValue(17)
        d.language.setCurrentIndex(1)
        self.assertTrue(d.apply())
        other = self.create()
        self.assertEqual(other.theme, "blue")
        self.assertEqual(other.language, "en")
        self.assertFalse(other.get_current_text_edit().show_numbers)
        self.assertTrue(other.toolbar_manager.toolbar.isHidden())
        self.assertEqual(other.tab_size, 8)
        self.assertEqual(other.get_current_tab_data()["newline"], "\r\n")
        self.assertEqual(other.autosave_timer.interval(), 17*60000)
        self.assertFalse(other.recovery.timer.isActive())

    def test_preferences_reset(self):
        self.w.theme_manager.change_theme("blue")
        d = Preferences(self.w)
        d.load(True)
        d.commit()
        self.assertEqual(self.w.theme, "system")
        self.assertEqual(self.w.tab_size, 4)

    def test_invalid_preferences(self):
        self.profile.mkdir(exist_ok=True)
        self.w.session_file.write_text(json.dumps({"tab_size": True, "language": [], "newline": {},
            "recent": [123, "relative.txt"], "theme": {}, "show_toolbar": 0}), encoding="utf-8")
        w = self.create()
        self.assertEqual(w.language, "ru")
        self.assertEqual(w.recent_files, [])
        self.assertTrue(w.show_toolbar)
        self.assertEqual(w.tab_size, 4)

    def test_system_theme_and_override(self):
        with patch.object(theme_manager.QApplication, "styleHints") as hints:
            hints.return_value.colorScheme.return_value = Qt.ColorScheme.Dark
            self.w.system_theme_changed(Qt.ColorScheme.Dark)
            self.assertEqual(self.edit.colors, theme_manager.THEMES["dark"])
            self.w.theme_manager.change_theme("blue")
            hints.return_value.colorScheme.return_value = Qt.ColorScheme.Light
            self.w.system_theme_changed(Qt.ColorScheme.Light)
            self.assertEqual(self.edit.colors, theme_manager.THEMES["blue"])

    def test_open_many(self):
        a, b = self.write("один.txt"), self.write("икки.txt")
        with patch.object(QFileDialog, "getOpenFileNames", return_value=([str(a),str(b),str(a)],"")):
            self.files.open_many()
        self.assertEqual(self.w.tab_widget.count(), 2)
        self.assertEqual(self.w.recent_files, [str(a), str(b)])

    def test_drop_files_on_editor(self):
        self.w.show()
        data = QMimeData()
        paths = [self.write("a.txt"), self.write("b.txt")]
        data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        args = (Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        enter = QDragEnterEvent(QPoint(10, 10), *args)
        drop = QDropEvent(QPointF(10, 10), *args)
        for event in (enter, drop):
            QApplication.sendEvent(self.edit.viewport(), event)
            self.assertTrue(event.isAccepted())
        self.assertEqual(self.w.tab_widget.count(), 2)
        self.assertEqual(self.w.get_current_tab_data()["file_path"], str(paths[-1]))

    def test_remote_url_ignored(self):
        data = QMimeData()
        data.setUrls([QUrl("https://example.invalid/file")])
        event = QDragEnterEvent(QPoint(), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier)
        self.w.dragEnterEvent(event)
        self.assertFalse(event.isAccepted())

    def test_recent_limited_and_clear(self):
        for n in range(15):
            self.files.open_file(self.write(f"{n} & file.txt"))
        self.assertEqual(len(self.w.recent_files), 12)
        self.w.menu_manager.refresh_recent()
        self.w.menu_manager.recent.actions()[3].trigger()
        self.assertEqual(self.w.get_current_tab_data()["name"], "11 & file.txt")
        self.w.clear_recent()
        self.assertEqual(self.create().recent_files, [])

    def test_disable_recent(self):
        self.files.open_file(self.write())
        d = Preferences(self.w)
        d.recent.setChecked(False)
        d.remember.setChecked(False)
        d.apply()
        self.files.open_file(self.write("second.txt"))
        self.w.session_manager.save_session()
        self.assertEqual(self.w.recent_files, [])
        self.assertNotIn("second.txt", self.w.session_file.read_text(encoding="utf-8"))

    def test_close_button_after_reorder(self):
        self.files.open_file(self.write("1.txt"))
        tab = self.w.get_current_tab_data()
        self.files.open_file(self.write("2.txt"))
        self.w.tab_widget.tabBar().moveTab(1, 2)
        tab["close_button"].click()
        self.assertNotIn(tab["text_edit"], self.w.tab_data)
        self.assertEqual(self.w.get_current_tab_data()["name"], "2.txt")

    def test_narrow_search(self):
        self.w.resize(400, 460)
        self.w.show()
        self.w.show_search()
        self.app.processEvents()
        self.assertTrue(self.s.compact)
        self.assertLessEqual(self.s.minimumSizeHint().width(), 400)
        self.w.resize(900, 600)
        self.app.processEvents()
        self.assertFalse(self.s.compact)

    def test_snapshot_disable_and_clear(self):
        self.edit.insertPlainText("private")
        self.w.recovery.checkpoint()
        path = self.w.get_current_tab_data()["snapshot"]
        d = Preferences(self.w)
        d.snapshots.setChecked(False)
        self.assertTrue(d.apply())
        self.assertFalse(path.exists())
        self.w.recovery.checkpoint()
        self.assertFalse(self.w.get_current_tab_data().get("snapshot"))
        self.assertTrue(self.edit.document().isModified())

    def test_reopen_named_context(self):
        p = self.write()
        self.files.open_file(p)
        edit = self.w.get_current_text_edit()
        self.w.set_position(edit, 3)
        self.w.new_tab()
        menu = self.w.menu_manager.tab_menu(edit)
        next(a for a in menu.actions() if a.text() == "Закрыть вкладку").trigger()
        p.write_bytes(b"UPDATED")
        self.w.menu_manager.actions["reopen"].trigger()
        reopened = self.w.get_current_text_edit()
        self.assertEqual(reopened.toPlainText(), "UPDATED")
        self.assertEqual(reopened.textCursor().position(), 3)

    def test_reopen_untitled(self):
        self.edit.insertPlainText("В памяти")
        self.ask.return_value = B.No
        self.w.close_current_tab()
        self.assertTrue(self.w.reopen_tab())
        self.assertEqual(self.w.get_current_text_edit().toPlainText(), "В памяти")
        self.assertTrue(self.w.get_current_tab_data()["modified"])

    def test_cancel_close_others(self):
        self.edit.insertPlainText("не закрывать")
        self.w.new_tab()
        self.assertFalse(self.w.close_others(self.w.get_current_text_edit()))
        self.assertIn(self.edit, self.w.tab_data)
        self.assertFalse(self.w.closed_tabs)

    def test_save_all_reordered(self):
        a, b = self.write("а.txt"), self.write("б.txt")
        self.files.open_file(a)
        self.w.get_current_text_edit().setPlainText("ONE")
        self.files.open_file(b)
        active = self.w.get_current_text_edit()
        active.setPlainText("TWO")
        self.w.tab_widget.tabBar().moveTab(2, 0)
        self.assertTrue(self.files.save_all())
        self.assertIs(self.w.get_current_text_edit(), active)
        self.assertEqual((a.read_bytes(), b.read_bytes()), (b"ONE", b"TWO"))

    def test_save_all_cancel(self):
        self.edit.insertPlainText("cancel")
        p = self.write(text="DISK")
        self.files.open_file(p)
        self.w.get_current_text_edit().insertPlainText("test")
        with patch.object(QFileDialog, "getSaveFileName", return_value=("", "")):
            self.assertFalse(self.files.save_all())
        self.assertIs(self.w.get_current_text_edit(), self.edit)
        self.assertEqual(p.read_bytes(), b"DISK")

    def test_go_line_unicode(self):
        self.edit.insertPlainText("😀测试\nabc\n123")
        with patch.object(QInputDialog, "getInt", return_value=(2, True)):
            self.w.goto_line()
        self.assertEqual(self.edit.textCursor().blockNumber(), 1)
        self.assertEqual(self.edit.textCursor().positionInBlock(), 0)

    def test_wheel_zoom(self):
        initial = self.edit.font().pointSizeF()
        def scroll(amount):
            event = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, amount), Qt.MouseButton.NoButton,
                                Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.ScrollUpdate, False)
            QApplication.sendEvent(self.edit.viewport(), event)
        scroll(60)
        scroll(60)
        self.assertEqual(self.edit.font().pointSizeF(), initial + 1)
        scroll(-120)
        self.assertEqual(self.edit.font().pointSizeF(), initial)
        self.assertFalse(self.edit.document().isModified())

    def test_fullscreen_escape(self):
        self.w.show()
        self.w.menu_manager.fullscreen.trigger()
        self.app.processEvents()
        self.assertTrue(self.w.isFullScreen())
        self.w.show_search()
        self.w.escape_pressed()
        self.assertTrue(self.w.isFullScreen())
        self.w.escape_pressed()
        self.assertFalse(self.w.isFullScreen())

    def prepare_search(self):
        self.edit.insertPlainText("😀 кот Кот котик")
        self.w.new_tab(content="хомяк")
        self.w.new_tab(content="рыба кот")
        self.w.show()
        self.s.show_all()
        self.s.find_input.setText("кот")
        self.s.whole_words.setChecked(True)
        self.s.refresh()

    def test_all_tabs_navigation(self):
        self.prepare_search()
        last = self.w.get_current_text_edit()
        self.assertTrue(self.s.find_next())
        self.assertIs(self.w.get_current_text_edit(), last)
        self.s.find_next()
        self.assertIs(self.w.get_current_text_edit(), self.edit)
        self.assertEqual(self.edit.textCursor().selectionStart(), 3)
        self.s.find_previous()
        self.assertIs(self.w.get_current_text_edit(), last)

    def test_matches_and_cleanup(self):
        self.prepare_search()
        self.assertEqual([len(e.matches) for e in self.w.tab_data], [2, 0, 1])
        self.s.case_sensitive.setChecked(True)
        self.s.refresh()
        self.assertEqual(len(self.edit.matches), 1)
        self.s.hide()
        self.assertTrue(all(not e.matches for e in self.w.tab_data))

    def test_replace_many_and_undo(self):
        self.prepare_search()
        self.s.replace_input.setText("пёс")
        self.assertEqual(self.s.replace_all(), 0)
        self.ask.return_value = B.Yes
        self.assertEqual(self.s.replace_all(), 3)
        self.assertEqual(self.edit.toPlainText(), "😀 пёс пёс котик")
        self.edit.undo()
        self.assertEqual(self.edit.toPlainText(), "😀 кот Кот котик")

    def test_cancel_long_search(self):
        self.edit.setPlainText("x " * 5000)
        self.w.show()
        self.s.show_search()
        self.s.find_input.setText("x")
        self.s.refresh()
        self.s.find_input.setText("z")
        self.s.refresh()
        self.assertFalse(self.edit.matches)
        self.assertFalse(self.s.work.isActive())

    def test_killed_process_recovery(self):
        path = self.write(text="ORIGINAL")
        code = """
import sys
from pathlib import Path
from app.qt_checks import prepare_qt_checks
prepare_qt_checks()
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
from app.texteditor import TextEditorApp
app = QApplication([])
w = TextEditorApp(profile=Path(sys.argv[1]))
w.show()
w.open_paths([sys.argv[2]])
w.get_current_text_edit().setPlainText("Edited 🖊")
w.new_tab()
w.get_current_text_edit().insertPlainText("Draft 36")
assert w.recovery.timer.isActive()
assert w.recovery.timer.interval() == 10000
w.recovery.timer.start(100)
QTimer.singleShot(20000, app.quit)
app.exec()
"""
        child = subprocess.Popen([sys.executable, "-B", "-c", code, str(self.profile), str(path)], cwd=ROOT,
                                 env=dict(os.environ, PYTHONUTF8="1"))
        try:
            until = time.monotonic() + 15
            while len(self.w.recovery.pending()) < 2 and child.poll() is None and time.monotonic() < until:
                time.sleep(.05)
            self.assertIsNone(child.poll())
            self.assertEqual(len(self.w.recovery.pending()), 2)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
        self.ask.return_value = B.Yes
        self.w.recovery.offer(startup=True)
        recovered = [tab for tab in self.w.tab_data.values() if tab["modified"]]
        self.assertEqual({tab["text_edit"].toPlainText() for tab in recovered}, {"Edited 🖊", "Draft 36"})
        self.assertTrue(all(tab["file_path"] is None for tab in recovered))
        self.assertEqual(path.read_bytes(), b"ORIGINAL")
        self.assertFalse(self.w.recovery.pending())
        self.ask.return_value = B.No
        self.w.close()
        self.assertFalse(list(self.w.recovery.folder.glob("*.json")))

    def test_snapshot_after_save(self):
        path = self.write()
        self.files.open_file(path)
        self.w.get_current_text_edit().insertPlainText("1")
        self.w.recovery.checkpoint()
        snapshot = self.w.get_current_tab_data()["snapshot"]
        self.assertTrue(snapshot.exists())
        self.assertTrue(self.files.save_file())
        self.assertFalse(snapshot.exists())

    def test_cancel_close_keeps_snapshot(self):
        self.edit.insertPlainText("cancel")
        self.w.recovery.checkpoint()
        self.w.close_current_tab()
        self.assertTrue(self.w.get_current_tab_data()["snapshot"].is_file())

    def test_failed_save_keeps_snapshot(self):
        path = self.write(text="original")
        self.files.open_file(path)
        self.w.get_current_text_edit().insertPlainText("1")
        self.w.recovery.checkpoint()
        path.write_bytes(b"changed")
        self.assertFalse(self.files.save_file())
        self.assertTrue(self.w.get_current_tab_data()["snapshot"].is_file())

    def test_broken_snapshot_preserved(self):
        folder = self.w.recovery.folder
        folder.mkdir(parents=True)
        bad = folder / ("0"*32 + ".json")
        bad.write_bytes(b"{")
        self.ask.return_value = B.Yes
        self.w.recovery.offer()
        self.assertTrue(self.warning.called)
        self.assertTrue(bad.is_file())

    def test_undo_removes_snapshot(self):
        self.edit.insertPlainText("undo")
        self.w.recovery.checkpoint()
        path = self.w.get_current_tab_data()["snapshot"]
        self.edit.undo()
        self.assertFalse(path.exists())

    def test_pdf_multilingual(self):
        from PyQt6.QtPdf import QPdfDocument
        text = "Салом — Toshkent 36"
        self.edit.insertPlainText((text + "\n")*160)
        self.w.theme_manager.change_theme("dark")
        path = self.root / "экспорт.pdf"
        self.assertTrue(self.files.export_pdf(path))
        pdf = QPdfDocument(None)
        try:
            self.assertEqual(pdf.load(str(path)), QPdfDocument.Error.None_)
            self.assertGreater(pdf.pageCount(), 1)
            page = pdf.getAllText(0).text()
            self.assertIn("Toshkent", page)
            self.assertIn("Салом", page)
        finally:
            pdf.close()
        self.assertTrue(self.edit.document().isModified())

    def test_pdf_blocks_open_file(self):
        path = self.write("draft.pdf", "draft")
        self.files.open_file(path)
        self.assertFalse(self.files.export_pdf(path))
        self.assertEqual(path.read_bytes(), b"draft")

    def test_pdf_failure_preserves_original(self):
        path = self.write("export.pdf","old")
        with patch("app.core.file_manager.atomic_write", side_effect=OSError("full")):
            self.assertFalse(self.files.export_pdf(path))
        self.assertEqual(path.read_bytes(), b"old")

    def test_print_preview(self):
        self.edit.insertPlainText("Preview")
        seen = []
        def close_preview():
            dlg = self.app.activeModalWidget()
            seen.append(isinstance(dlg, QPrintPreviewDialog))
            if dlg:
                dlg.reject()
        QTimer.singleShot(150, close_preview)
        self.files.preview()
        self.assertEqual(seen, [True])
        self.assertTrue(self.edit.document().isModified())

    def test_instance_passes_unicode_path(self):
        instance = Instance(self.profile)
        self.assertTrue(instance.start([]))
        self.addCleanup(instance.stop)
        received = []
        instance.requested.connect(received.append)
        p = self.write("имя с пробелом & 5.0.txt")
        code = """
from app.core.instance import Instance
from PyQt6.QtCore import QCoreApplication
from pathlib import Path
import sys
a = QCoreApplication([])
instance = Instance(Path(sys.argv[1]))
sys.exit(1 if instance.start(sys.argv[2:]) else 0)
"""
        child = subprocess.Popen([sys.executable, "-B", "-c", code, str(self.profile), str(p)], cwd=ROOT)
        try:
            until = time.monotonic() + 12
            while (child.poll() is None or not received) and time.monotonic() < until:
                QTest.qWait(20)
                if child.poll() not in (None, 0):
                    break
            self.assertEqual(child.poll(), 0)
            self.assertEqual(received, [[str(p)]])
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)

    def test_session_cursor(self):
        self.files.open_file(self.write())
        self.w.set_position(self.w.get_current_text_edit(), 4)
        self.w.session_manager.save_session()
        self.assertEqual(self.create().get_current_text_edit().textCursor().position(), 4)

    def test_installer_shell_cleanup(self):
        text = (ROOT / "installer/TextEditor.nsi").read_text(encoding="utf-8-sig")
        for lang in ("Russian", "English", "Uzbek"):
            self.assertIn(f'MUI_LANGUAGE "{lang}"', text)
        self.assertIn("MUI_PAGE_DIRECTORY", text)
        self.assertIn("OpenWithProgids", text)
        self.assertIn("RemoveShell", text.split('Section "Uninstall"')[1])
        self.assertNotIn("UserChoice", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
