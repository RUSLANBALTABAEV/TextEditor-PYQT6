"""TextEditor 4.3 regression suite. No network, real user profile or installer execution."""

import codecs
from concurrent.futures import CancelledError
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from app.qt_checks import prepare_qt_checks

prepare_qt_checks()
from PyQt6.QtCore import Qt, QTimer, QEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox
from app.core.storage import raw_text
from app.features.coding import lines, check_json, configure_mode, u16
from app.features.patterns import folder_search, apply_files, hits, pattern
from app.features.large import PAGE, LIMIT, Pages, Reader
from app.features.workbench import portable, apply_import
from app.features.extensions import Extensions, worker_request, validate
from app.features.updates import verify, check, stage, version
from app.texteditor import TextEditorApp
from app.ui.folder_search import FolderSearch
from release import publisher, sign


class Files(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory(prefix="Editor 4.3 ")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.path = self.root / "небольшой.txt"
        self.path.write_bytes(b"hello\r\n")
        self.stop = Event()

    def search(self, replacement="ok"):
        return folder_search(self.root, "*.txt", ("hello", False, False, True), replacement, self.stop)[0]


class SearchAndPaging(Files):
    def test_folder_preview_unicode_mixed_eol(self):
        data = codecs.BOM_UTF8 + "🎉\r\nhello\none\rHELLO\r\n".encode()
        self.path.write_bytes(data)
        (plan,) = self.search("текст")
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual([i[0] for i in plan.rows], [2, 4])
        self.assertEqual(plan.output, codecs.BOM_UTF8 + "🎉\r\nтекст\none\rтекст\r\n".encode())

    def test_folder_backup_and_legacy_codepage(self):
        orig = "Привет hello\r\n".encode("cp1251")
        self.path.write_bytes(orig)
        backups = {}
        self.assertEqual(apply_files(self.search("мир"), backups.__setitem__, lambda p: False), 1)
        self.assertEqual(backups[self.path], orig)
        self.assertEqual(self.path.read_bytes(), "Привет мир\r\n".encode("cp1251"))

    def test_folder_cancel_and_excludes(self):
        venv = self.root / "venv"
        venv.mkdir()
        (venv / "test.txt").write_bytes(b"hello")
        self.assertEqual(len(self.search()), 1)
        self.stop.set()
        self.assertEqual(self.search(), [])
        self.assertEqual(self.path.read_bytes(), b"hello\r\n")

    def test_preflight_checks_all_before_any_write(self):
        p = self.root / "a.txt"
        p.write_bytes(b"hello")
        plans = self.search()
        self.path.write_bytes(b"external")
        with self.assertRaises(OSError):
            apply_files(plans, self.fail, lambda p: False)
        self.assertEqual(p.read_bytes(), b"hello")

    def test_preview_preserves_open_file(self):
        with self.assertRaises(ValueError):
            apply_files(self.search(), self.fail, lambda p: True)
        self.assertEqual(self.path.read_bytes(), b"hello\r\n")

    def test_invalid_codepage_output_does_not_touch_file(self):
        data = "Привет hello".encode("cp1251")
        self.path.write_bytes(data)
        with self.assertRaises(UnicodeError):
            self.search("🙂")
        self.assertEqual(self.path.read_bytes(), data)

    def test_limit_blocks_partial_replacement(self):
        with self.assertRaises(ValueError):
            hits("abc", pattern(".", True, False, False), "x", True, limit=2)

    def test_utf8_across_pages(self):
        data = "x" * (PAGE - 1) + "🙂text"
        self.path.write_bytes(data.encode())
        pages = Pages(self.path)
        self.assertEqual(pages.read(0)[0] + pages.read(1)[0], data)

    def test_utf16_surrogates_and_32_alignment(self):
        for enc, bom, unit in (("utf-16-le", codecs.BOM_UTF16_LE, 2), ("utf-32-be", codecs.BOM_UTF32_BE, 4)):
            data = "x" * (PAGE // unit - 2) + "🙂text"
            self.path.write_bytes(bom + data.encode(enc))
            pages = Pages(self.path)
            self.assertEqual(pages.read(0)[0] + pages.read(1)[0], data)
            self.assertNotIn("\ufffd", pages.read(0, PAGE)[0])
            self.assertEqual(pages.find("🙂", 0, self.stop), PAGE - unit)

    def test_stream_crosses_read_chunk(self):
        self.path.write_bytes(b"x" * ((1 << 20) - 2) + "🙂abc".encode())
        pages = Pages(self.path)
        self.assertEqual(pages.find("🙂abc", 0, self.stop), (1 << 20) - 2)
        self.stop.set()
        self.assertEqual(pages.find("abc", 0, self.stop), -1)


class Publisher(Files):
    def setUp(self):
        super().setUp()
        self.public = self.root / "update.pub"
        self.folder = self.root / "private"
        self.key = publisher(self.public, self.folder)
        self.pk = self.public.read_bytes()
        self.package = self.root / "TextEditor-4.4-x64-Setup.exe"
        self.package.write_bytes(b"test fixture")
        self.manifest = sign(self.package, self.key, "4.4")
        self.data = self.manifest.read_bytes()
        self.cache = self.root / "cache"

    def test_signed_offline_installation(self):
        data, info = check(self.manifest, self.pk, False)
        self.assertEqual(info["version"], "4.4")
        target = stage(self.manifest, data, self.pk, False, self.cache, self.stop)
        self.assertEqual(target.read_bytes(), self.package.read_bytes())
        self.assertEqual((target.parent / "release.json").read_bytes(), data)

    def test_corrupted_same_size_does_not_replace_cached_package(self):
        target = stage(self.manifest, self.data, self.pk, False, self.cache, self.stop)
        self.package.write_bytes(b"test fixturX")
        with self.assertRaises(ValueError):
            stage(self.manifest, self.data, self.pk, False, self.cache, self.stop)
        self.assertEqual(target.read_bytes(), b"test fixture")

    def test_wrong_publisher(self):
        other = self.root / "other.pub"
        publisher(other, self.root / "other")
        with self.assertRaises(ValueError):
            verify(self.data, other.read_bytes())
        with self.assertRaises(RuntimeError):
            publisher(other, self.folder)

    def test_altered_metadata(self):
        obj = json.loads(self.data)
        obj["release"]["file"] = "../another.exe"
        with self.assertRaises(ValueError):
            verify(json.dumps(obj).encode(), self.pk)

    def test_cancel_before_commit(self):
        self.stop.set()
        with self.assertRaises(CancelledError):
            stage(self.manifest, self.data, self.pk, False, self.cache, self.stop)
        self.assertFalse(list(self.cache.rglob("*.exe")))

    def test_prior_release_requires_explicit_maintenance(self):
        for v in ("4.2", "4.3"):
            setup = self.root / f"TextEditor-{v}-x64-Setup.exe"
            setup.write_bytes(b"backup")
            data = sign(setup, self.key, v).read_bytes()
            with self.assertRaises(ValueError):
                verify(data, self.pk)
            self.assertEqual(verify(data, self.pk, True)["version"], v)

    def test_portable_not_setup(self):
        exe = self.root / "TextEditor.exe"
        exe.write_bytes(b"portable")
        manifest = sign(exe, self.key).read_bytes()
        self.assertEqual(verify(manifest, self.pk, True, True)["file"], exe.name)
        with self.assertRaises(ValueError):
            verify(manifest, self.pk, True)

    def test_installer_stages_before_replacing(self):
        script = (Path(__file__).resolve().parent / "installer" / "TextEditor.nsi").read_text(
            encoding="utf-8-sig"
        )
        core = script.split('Section "$(core)" Core')[1].split("SectionEnd")[0]
        self.assertLess(core.index("GetTempFileName"), core.index("MoveFileExW"))
        self.assertLess(core.index("MoveFileExW"), core.index("WriteUninstaller"))
        self.assertNotIn(r'Delete "$INSTDIR\TextEditor.exe"', core)
        self.assertIn("/EXPLORER=", script)

    def test_transport_and_version(self):
        self.assertGreater(version("4.10"), version("4.9"))
        for url in ("http://example.invalid", "file:///test", "https://user@example.invalid"):
            with self.assertRaises(ValueError):
                check(url, self.pk, False)


class Workbench(Files):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.w = TextEditorApp(profile=self.root / "profile")
        self.addCleanup(self.dispose)
        self.w.show()
        self.app.processEvents()
        self.e = self.w.get_current_text_edit()
        self.space = self.w.space

    def dispose(self):
        for e in self.w.tab_data:
            e.document().setModified(False)
        self.w.close()
        self.w.deleteLater()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def open(self):
        self.assertTrue(self.w.file_manager.open_file(str(self.path)))
        self.e = self.w.get_current_text_edit()
        return self.e

    def test_split_shares_text_and_undo(self):
        self.space.split()
        self.space.second.insertPlainText("Привет")
        self.assertEqual(raw_text(self.e), "Привет")
        self.assertTrue(self.w.get_current_tab_data()["modified"])
        self.e.undo()
        self.assertEqual(raw_text(self.space.second), "")
        self.space.split(False)
        self.assertEqual(self.space.splitter.orientation(), Qt.Orientation.Vertical)
        self.space.split(False)
        self.assertIsNone(self.space.second)

    def test_split_switch_and_close(self):
        self.space.split()
        self.open()
        self.assertEqual(raw_text(self.space.second), "hello\n")
        self.w.close_current_tab()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertEqual(raw_text(self.space.second), "")

    def test_pin_close_persistence(self):
        self.open()
        self.space.pin()
        self.space.bookmark()
        self.assertEqual(self.w.tab_widget.currentIndex(), 0)
        self.assertFalse(self.w.close_tab(0))
        self.assertTrue(self.w.session_manager.save_session())
        row = json.loads(self.w.session_file.read_bytes())["tabs"][0]
        self.assertTrue(row["pinned"])
        self.assertEqual(row["bookmarks"], [0])
        self.space.pin()
        self.assertTrue(self.w.close_tab(0))

    def test_bookmarks_follow_insertions(self):
        self.e.setPlainText("A\nB\nC")
        self.w.set_position(self.e, 2)
        self.space.bookmark()
        self.w.set_position(self.e, 0)
        self.e.insertPlainText("D\n")
        self.space.bookmark(1)
        self.assertEqual(self.e.textCursor().block().text(), "B")
        self.space.bookmark()
        self.assertEqual(list(self.e.bookmarks), [])

    def test_tree_opens_selected_file(self):
        self.space.folder(self.root)
        self.space.open_index(self.space.model.index(str(self.path)))
        self.assertEqual(raw_text(self.w.get_current_text_edit()), "hello\n")

    def test_external_change_reload(self):
        self.open()
        self.path.write_bytes(b"new")
        self.space.changed(str(self.path.resolve()))
        self.space.disk_status()
        self.assertFalse(self.space.bar.isHidden())
        self.space.reload()
        self.assertEqual(raw_text(self.e), "new")
        self.assertTrue(self.space.bar.isHidden())
        self.assertFalse(self.e.document().isModified())

    def test_external_delete_reject_and_save_copy(self):
        self.open()
        self.e.insertPlainText("local")
        self.path.unlink()
        self.space.changed(str(self.path.resolve()))
        self.space.disk_status()
        tab = self.w.get_current_tab_data()
        self.assertTrue(tab["conflict"])
        with self.assertRaises(OSError):
            self.w.file_manager.write_document(tab, self.path)
        new = self.root / "copy.txt"
        self.w.file_manager.write_document(tab, new)
        self.assertEqual(new.read_bytes(), b"localhello\r\n")
        self.assertFalse(self.path.exists())

    def test_version_recovery_does_not_overwrite(self):
        self.open()
        self.w.keep_versions = True
        self.e.setPlainText("after")
        self.assertTrue(self.w.file_manager.save_file())
        QTimer.singleShot(15, lambda: self.app.activeModalWidget().accept())
        self.space.versions()
        self.assertEqual(raw_text(self.w.get_current_text_edit()), "hello\n")
        self.assertTrue(self.w.get_current_tab_data()["modified"])
        self.assertEqual(self.path.read_bytes(), b"after")

    def test_style_and_undo(self):
        for ext in (".py", ".md", ".html", ".json"):
            self.e.setPlainText("123")
            self.e.document().setModified(False)
            configure_mode(self.e, "test" + ext)
            self.app.processEvents()
            self.assertFalse(self.e.document().isModified())
            self.assertIsNotNone(self.e.syntax)
            self.e.insertPlainText("0")
            self.w.theme_manager.change_theme("dark")
            self.e.undo()
            self.assertEqual(raw_text(self.e), "123")

    def test_json_utf16_offsets(self):
        self.e.setPlainText('{\n"🙂": ]\n}')
        self.assertTrue(check_json(self.e))
        self.assertEqual(self.e.textCursor().blockNumber(), 1)
        self.assertEqual(self.e.textCursor().selectedText(), "]")
        self.e.setPlainText('{"version":4.3}')
        self.assertIsNone(check_json(self.e))

    def test_pairs_and_indentation(self):
        configure_mode(self.e, "test.py")
        QTest.keyClicks(self.e, "(")
        self.assertEqual(raw_text(self.e), "()")
        QTest.keyClick(self.e, Qt.Key.Key_Return)
        self.assertEqual(raw_text(self.e), "(\n    \n)")

    def test_markdown_heading_highlight(self):
        self.e.setPlainText("# Заголовок\n## Вторая строка")
        configure_mode(self.e, "test.md")
        self.e.syntax.rehighlight()
        for block in (self.e.document().begin(), self.e.document().lastBlock()):
            self.assertTrue(block.layout().formats())

    def test_balanced_split(self):
        self.w.resize(1150, 680)
        self.space.split()
        self.app.processEvents()
        a, b = self.space.splitter.sizes()
        self.assertLess(abs(a - b), 10)

    def test_live_preview(self):
        self.e.setPlainText("# Пример")
        self.space.preview()
        self.app.processEvents()
        self.assertEqual(self.space.markdown.browser.toPlainText(), "Пример")
        self.e.setPlainText("**второй**")
        self.space.markdown.refresh()
        self.assertEqual(self.space.markdown.browser.toPlainText(), "второй")

    def test_lines_undo(self):
        self.e.setPlainText("C\nB\nB\nA\n")
        lines(self.e, "asc")
        lines(self.e, "unique")
        self.assertEqual(raw_text(self.e), "A\nB\nC\n")
        self.e.undo()
        self.assertEqual(raw_text(self.e), "A\nB\nB\nC\n")

    def test_regexp_preview_cancel_and_apply(self):
        self.e.setPlainText("🙂 код-25 код-37")
        s = self.w.search_replace_widget
        s.regexp.setChecked(True)
        s.find_input.setText(r"код-(\d+)")
        s.replace_input.setText(r"№\1")
        self.assertTrue(s.find_next())
        self.assertEqual(self.e.textCursor().selectionStart(), u16("🙂 "))
        QTimer.singleShot(15, lambda: self.app.activeModalWidget().reject())
        s.preview()
        self.assertEqual(raw_text(self.e), "🙂 код-25 код-37")
        QTimer.singleShot(15, lambda: self.app.activeModalWidget().accept())
        s.preview()
        self.assertEqual(raw_text(self.e), "🙂 №25 №37")
        self.e.undo()
        self.assertEqual(raw_text(self.e), "🙂 код-25 код-37")

    def test_invalid_regexp_no_edits(self):
        self.e.setPlainText("original")
        s = self.w.search_replace_widget
        s.regexp.setChecked(True)
        s.find_input.setText("(")
        s.preview()
        self.assertTrue(s.total.text())
        self.assertEqual(raw_text(self.e), "original")

    def test_preview_search_thread_and_cancel(self):
        d = FolderSearch(self.w)
        d.folder.setText(str(self.root))
        d.query.setText("hello")
        d.change.setChecked(True)
        d.new.setText("привет")
        d.run()
        d.job.future.result(timeout=5)
        d.job.poll()
        self.assertEqual(d.table.topLevelItemCount(), 1)
        self.assertTrue(d.commit.isEnabled())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            d.apply()
        self.assertEqual(self.path.read_bytes(), b"hello\r\n")
        d.reset()
        self.assertFalse(d.commit.isEnabled())

    def test_folder_background_commit_and_version(self):
        d = FolderSearch(self.w)
        d.folder.setText(str(self.root))
        d.query.setText("hello")
        d.change.setChecked(True)
        d.new.setText("пример")
        d.run()
        d.job.future.result(timeout=5)
        d.job.poll()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            d.apply()
        d.job.future.result(timeout=5)
        d.job.poll()
        self.assertFalse(d.writing)
        self.assertEqual(self.path.read_bytes(), "пример\r\n".encode())
        self.assertEqual(next(self.w.backup_dir.glob("*.bak")).read_bytes(), b"hello\r\n")

    def test_large_files_use_reader(self):
        with self.path.open("wb") as f:
            f.write(b"x\n" * 65536)
            f.truncate(LIMIT + 1)
        self.open()
        dialog = self.w.findChild(Reader)
        self.assertTrue(dialog.body.isReadOnly())
        self.assertEqual(self.w.tab_widget.count(), 1)
        dialog.query.setText("x")
        dialog.find()
        dialog.cancel()
        self.assertTrue(dialog.job.stop.is_set())
        dialog.close()

    def test_settings_transfer_excludes_paths_and_malformed_values(self):
        self.open()
        options = portable(self.w)
        self.assertNotIn("recent", options)
        self.assertNotIn("tabs", options)
        apply_import(self.w, dict(options, tab_size=7, language="uz"))
        self.assertEqual(self.e.indent, 7)
        with self.assertRaises(ValueError):
            apply_import(self.w, dict(options, theme="bad", tab_size=2))
        self.assertEqual(self.w.tab_size, 7)
        self.assertEqual(self.w.language, "uz")

    def test_menu_translations(self):
        for lang in ("en", "uz"):
            self.w.language = lang
            self.w.apply_preferences()
            for obj, src, _ in self.w.menu_manager.labels:
                name = obj.title() if hasattr(obj, "title") else obj.text()
                self.assertNotRegex(name, "[А-я]", src)

    def test_child_process_csv_and_diff(self):
        self.assertEqual(worker_request(self.w, "csv", ['one;two\n"1;2";🙂'])[1], ["1;2", "🙂"])
        delta = worker_request(self.w, "diff", ["А\nБ", "А\nВ"])
        self.assertIn("-Б\n+В", delta)

    def test_worker_failure_does_not_change_document(self):
        self.e.insertPlainText("unsaved")
        with self.assertRaises(ValueError):
            worker_request(self.w, "unknown", ["text"])
        self.assertEqual(raw_text(self.e), "unsaved")
        self.assertTrue(self.e.document().isModified())

    def test_extensions_api_permission_and_lifecycle(self):
        spec = dict(id="sample", api=1, name="Sample", operation="unique", access="current-text")
        for extra in (
            dict(api=2),
            dict(id="../out"),
            dict(operation="command"),
            dict(access="disk"),
            dict(source="x"),
        ):
            with self.assertRaises(ValueError):
                validate(dict(spec, **extra))
        manager = self.w.extensions
        manager.install(spec)
        manager.disabled.add("sample")
        manager.persist()
        reloaded = Extensions(self.w, False)
        self.assertIn("sample", reloaded.specs)
        self.assertIn("sample", reloaded.disabled)
        self.assertEqual(Extensions(self.w, True).specs, {})
        reloaded.remove("sample")
        reloaded.remove("csv")
        self.assertNotIn("sample", Extensions(self.w, False).specs)
        self.assertNotIn("csv", Extensions(self.w, False).specs)
