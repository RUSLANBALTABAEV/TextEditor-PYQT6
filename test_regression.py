"""Дополнительные проверки 4.3. Данные, настройки и результаты сборки изолированы."""
import codecs
import json
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack

from app.qt_checks import prepare_qt_checks

prepare_qt_checks()
from PyQt6.QtCore import QTimer, Qt, QCoreApplication, QEvent, QSaveFile
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox
from PyQt6.QtTest import QTest

import build_exe
from app.core import storage
from app.texteditor import TextEditorApp

B = QMessageBox.StandardButton


class Regression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["Tests"])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.question = stack.enter_context(patch.object(QMessageBox, "question", return_value=B.Cancel))
        self.error = stack.enter_context(patch.object(QMessageBox, "critical", return_value=B.Ok))
        self.pick = stack.enter_context(patch.object(QFileDialog, "getSaveFileName", return_value=("", "")))
        self.w = self.make_window()
        self.files = self.w.file_manager
        self.search = self.w.search_replace_widget
        self.tabs = self.w.tab_widget

    def make_window(self):
        w = TextEditorApp(profile=self.root / "profile")
        def dispose():
            w.autosave_timer.stop()
            w.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.addCleanup(dispose)
        return w

    def open(self, content=b"OLD", name="demo.txt"):
        path = self.root / name
        path.write_bytes(content)
        self.assertTrue(self.files.open_file(path))
        return path, self.tabs.currentWidget()

    def test_short_write_preserves_original(self):
        path, edit = self.open()
        edit.setPlainText("MODIFIED")
        class PartialWrite(QSaveFile):
            def write(self, data):
                return super().write(data[:3])
        with patch.object(storage, "QSaveFile", PartialWrite):
            self.assertFalse(self.files.save_file())
        self.assertEqual(path.read_bytes(), b"OLD")
        self.assertTrue(edit.document().isModified())
        self.assertTrue(self.error.called)

    def test_failed_flush_preserves_original(self):
        path, edit = self.open()
        edit.setPlainText("modified")
        class FailedFlush(QSaveFile):
            def flush(self):
                return False
        with patch.object(storage, "QSaveFile", FailedFlush):
            self.assertFalse(self.files.save_file())
        self.assertEqual(path.read_bytes(), b"OLD")
        self.assertTrue(edit.document().isModified())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux RLIMIT_FSIZE")
    def test_real_three_byte_limit(self):
        # Ограничение действует лишь в отдельном процессе, на тестовом файле.
        path = self.root / "limit.txt"
        path.write_bytes(b"ORIGINAL")
        child = """
import resource, signal, sys
from pathlib import Path
from app.core.storage import atomic_write
path = Path(sys.argv[1])
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (3, resource.getrlimit(resource.RLIMIT_FSIZE)[1]))
try:
    atomic_write(path, b'MODIFIED')
except OSError:
    sys.exit(0)
sys.exit(1)
"""
        result = subprocess.run([sys.executable, "-B", "-c", child, str(path)],
                                cwd=Path(__file__).resolve().parent, timeout=30)
        self.assertEqual(path.read_bytes(), b"ORIGINAL")
        self.assertEqual(result.returncode, 0)

    def test_external_change(self):
        path, edit = self.open()
        edit.insertPlainText("mine")
        path.write_bytes(b"elsewhere")
        self.assertFalse(self.files.save_file())
        self.w.auto_save_enabled = True
        self.w.autosave_manager.autosave()
        self.assertEqual(path.read_bytes(), b"elsewhere")
        self.assertTrue(edit.document().isModified())

    def test_session_is_metadata_only(self):
        path, edit = self.open()
        edit.setPlainText("PRIVATE")
        self.w.session_manager.save_session()
        raw = self.w.session_file.read_text(encoding="utf-8")
        self.assertNotIn("PRIVATE", raw)
        self.assertNotIn("content", json.loads(raw)["tabs"][0])
        self.w.menu_manager.history_action.trigger()
        self.assertFalse(json.loads(self.w.session_file.read_text(encoding="utf-8"))["tabs"])

    def test_malformed_session(self):
        self.w.config_dir.mkdir(exist_ok=True)
        self.w.session_file.write_bytes(b"{")
        clone = self.make_window()
        self.assertEqual(clone.tab_widget.count(), 1)
        self.assertFalse(clone.auto_save_enabled)

    def test_duplicate_open(self):
        path, edit = self.open()
        edit.setPlainText("edited")
        self.w.new_tab()
        self.assertTrue(self.files.open_file(path))
        self.assertIs(self.tabs.currentWidget(), edit)
        self.assertEqual(self.tabs.count(), 3)
        self.assertEqual(edit.toPlainText(), "edited")

    def test_save_as_open_file(self):
        path, edit = self.open()
        self.w.new_tab()
        self.tabs.currentWidget().setPlainText("second")
        self.pick.return_value = (str(path), "")
        self.assertFalse(self.files.save_as_file())
        self.assertEqual(path.read_bytes(), b"OLD")

    def test_tab_reorder(self):
        p1, e1 = self.open(name="a.txt")
        p2, e2 = self.open(name="b.txt")
        self.tabs.tabBar().moveTab(2, 0)
        e1.setPlainText("one")
        e2.setPlainText("two")
        self.files.save_file()
        self.assertEqual((p1.read_bytes(), p2.read_bytes()), (b"OLD", b"two"))
        self.assertTrue(self.w.get_tab_data(self.tabs.indexOf(e1))["modified"])

    def test_failed_save_as_keeps_tab(self):
        self.w.new_tab()
        self.tabs.currentWidget().setPlainText("abc")
        self.pick.return_value = (str(self.root), "")
        self.question.return_value = B.Yes
        self.w.close_current_tab()
        self.assertEqual(self.tabs.count(), 2)
        self.assertTrue(self.error.called)

    def test_explicit_save_empty(self):
        path, edit = self.open()
        edit.clear()
        self.question.return_value = B.Yes
        self.w.close_current_tab()
        self.assertEqual(path.read_bytes(), b"")
        self.assertEqual(self.tabs.count(), 1)

    def test_last_tab_cancellation(self):
        self.tabs.currentWidget().setPlainText("abc")
        self.w.close_current_tab()
        self.assertEqual(self.tabs.currentWidget().toPlainText(), "abc")

    def test_draft_recovery_and_discard(self):
        self.w.new_tab()
        self.tabs.currentWidget().setPlainText("мой текст")
        self.w.autosave_manager.toggle_autosave()
        self.w.autosave_manager.autosave()
        draft = next(self.w.draft_dir.glob("*.txt"))
        self.assertTrue(self.w.get_current_tab_data()["modified"])
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(draft), "")):
            self.w.autosave_manager.recover()
        self.assertEqual(self.tabs.currentWidget().toPlainText(), "мой текст")
        self.assertIsNone(self.w.get_current_tab_data()["file_path"])
        self.question.return_value = B.No
        self.w.close_current_tab()
        self.w.close_current_tab()
        self.assertFalse(draft.exists())

    def test_keep_latest_backups_and_clear(self):
        path, edit = self.open()
        self.w.auto_save_enabled = True
        for n in range(23):
            edit.setPlainText(str(n))
            self.w.autosave_manager.autosave()
        backups = list(self.w.backup_dir.glob("*.bak"))
        self.assertEqual(len(backups), 20)
        self.assertIn(b"21", [p.read_bytes() for p in backups])
        other = self.w.backup_dir / "other.bak"
        other.write_bytes(b"KEEP")
        self.question.return_value = B.Yes
        self.w.clear_history()
        self.assertEqual(list(self.w.backup_dir.iterdir()), [other])
        self.assertEqual(path.read_bytes(), b"22")

    def test_legacy_unrepresentable(self):
        path, edit = self.open("Привет".encode("cp1251"))
        edit.insertPlainText("📝")
        self.assertFalse(self.files.save_file())
        self.assertEqual(path.read_bytes(), "Привет".encode("cp1251"))
        target = self.root / "utf8.txt"
        self.pick.return_value = (str(target), "")
        self.assertTrue(self.files.save_as_file(utf8=True))
        self.assertIn("📝", target.read_text(encoding="utf-8"))

    def test_utf16_bom_crlf_nbsp(self):
        text = "А\u00a0Б\r\nС"
        path, edit = self.open(codecs.BOM_UTF16_LE + text.encode("utf-16-le"))
        edit.insertPlainText("1")
        self.assertTrue(self.files.save_file())
        self.assertEqual(path.read_bytes(), codecs.BOM_UTF16_LE + ("1" + text).encode("utf-16-le"))

    def test_real_buttons(self):
        edit = self.tabs.currentWidget()
        edit.setPlainText("Кот кот котёнок")
        self.w.show()
        self.w.show_replace()
        self.app.processEvents()
        self.search.find_input.setText("кот")
        self.search.whole_words.setChecked(True)
        self.search.case_sensitive.setChecked(True)
        self.search.next_btn.click()
        self.assertEqual(edit.textCursor().selectionStart(), 4)
        self.search.previous_btn.click()
        self.assertEqual(edit.textCursor().selectionStart(), 4)
        self.search.replace_input.setText("пёс")
        QTimer.singleShot(40, lambda: self.app.activeModalWidget().accept() if self.app.activeModalWidget() else None)
        self.search.replace_all_btn.click()
        self.assertEqual(edit.toPlainText(), "Кот пёс котёнок")

    def test_replace_skips_unrelated_selection(self):
        edit = self.tabs.currentWidget()
        edit.setPlainText("XYZ")
        edit.selectAll()
        self.search.find_input.setText("abc")
        self.search.replace_input.setText("123")
        self.search.replace_next()
        self.assertEqual(edit.toPlainText(), "XYZ")

    def test_replace_empty_or_longer(self):
        edit = self.tabs.currentWidget()
        edit.setPlainText("aaa")
        self.search.find_input.setText("a")
        self.search.replace_input.setText("aa")
        self.assertEqual(self.search.replace_all(), 3)
        self.assertEqual(edit.toPlainText(), "aaaaaa")
        self.search.replace_input.clear()
        self.assertEqual(self.search.replace_all(), 6)
        self.assertEqual(edit.toPlainText(), "")

    def test_shortcuts(self):
        self.w.show()
        self.w.activateWindow()
        self.tabs.currentWidget().setFocus()
        self.app.processEvents()
        if not self.w.isActiveWindow():
            QTest.qWaitForWindowActive(self.w, 2500)
        def key(k):
            self.assertIsNotNone(self.app.focusWidget(), "Редактор не получил фокус клавиатуры")
            QTest.keyClick(self.app.focusWidget(), k, Qt.KeyboardModifier.ControlModifier)
            self.app.processEvents()
        key(Qt.Key.Key_T)
        self.assertEqual(self.tabs.count(), 2)
        key(Qt.Key.Key_F)
        self.assertTrue(self.search.find_input.hasFocus())
        key(Qt.Key.Key_H)
        self.assertTrue(self.search.replace_input.isVisible())
        QTest.keyClick(self.app.focusWidget(), Qt.Key.Key_Escape)
        self.assertFalse(self.search.isVisible())
        key(Qt.Key.Key_W)
        self.assertEqual(self.tabs.count(), 1)

    def test_undo_clears_dirty(self):
        p, edit = self.open()
        edit.insertPlainText("x")
        edit.undo()
        self.assertFalse(self.w.get_current_tab_data()["modified"])

    def test_cursor_move_does_not_rescan(self):
        p, edit = self.open()
        self.w.recount()
        with patch("app.texteditor.raw_text", side_effect=AssertionError):
            for _ in range(10):
                self.w.update_status()

    def test_autosave_interval(self):
        self.w.menu_manager.autosave_action.trigger()
        self.w.autosave_manager.set_autosave_interval(2)
        self.assertEqual(self.w.autosave_timer.interval(), 120000)
        self.assertIs(self.w.autosave_timer, self.w.autosave_manager.autosave_timer)
        self.w.menu_manager.autosave_action.trigger()
        self.assertFalse(self.w.autosave_timer.isActive())


class BuildRegression(unittest.TestCase):
    def test_stale_binary_and_unrelated_files(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for name in ("main.py", "app/texteditor.py", "TextEditor.ico", "LICENSE.txt",
                         "test_texteditor.py", "test_regression.py", "build/keep", "TextEditor.spec",
                         "dist/TextEditor.exe", "dist/TextEditor"):
                file = base / name
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_bytes(b"OLD")
            with patch.object(build_exe, "ROOT", base), patch.object(build_exe, "run"):
                with self.assertRaisesRegex(RuntimeError, "did not produce"):
                    build_exe.build(native=True)
            for name in ("dist/TextEditor.exe", "dist/TextEditor", "build/keep", "TextEditor.spec"):
                self.assertEqual((base / name).read_bytes(), b"OLD")

    def test_version_resource(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "version.txt"
            build_exe.make_version_file(path)
            data = path.read_text(encoding="utf-8")
            compile(data, str(path), "eval")
            self.assertIn("filevers=(5, 0, 0, 0)", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
