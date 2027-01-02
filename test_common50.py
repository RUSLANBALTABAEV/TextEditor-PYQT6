"""Acceptance tests present in every customer source distribution."""

import json
import tempfile
import threading
import unittest
from pathlib import Path

from app.qt_checks import prepare_qt_checks

prepare_qt_checks()
from PyQt6.QtCore import QEvent
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import QApplication

from app.core.storage import atomic_write
from app.texteditor import TextEditorApp
from app.v5.journal import choose, commit, rollback
from app.v5.profile import migrate
from app.v5.profile import rollback as restore_profile
from app.v5.search import search
from preflight import verify


class Files50(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.root = Path(tmp.name)
        self.addCleanup(tmp.cleanup)

    def editor(self, profile="p"):
        w = TextEditorApp(profile=self.root / profile)

        def clean():
            for edit, tab in w.tab_data.items():
                tab.pop("format_dirty", None)
                edit.document().setModified(False)
            w.close()
            w.deleteLater()
            self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.app.processEvents()

        self.addCleanup(clean)
        return w


class Common50(Files50):
    def test_crash_at_7(self):
        files = [self.root / f"{i:02}.txt" for i in range(20)]
        for p in files:
            p.write_bytes(b"foo\r\nfoo")
        plans, _ = search(
            [self.root], "*.txt", ("foo", False, True, False), "bar", threading.Event(), "", False
        )
        history = self.root / "hist"
        count = 0

        def crash(p, data):
            nonlocal count
            atomic_write(p, data)
            count += 1
            if count == 7:
                raise OSError("interrupted")

        with self.assertRaises(OSError):
            commit(history, plans, lambda p, b: None, lambda p: False, crash)
        self.assertEqual(sum(p.read_bytes() == b"bar\r\nbar" for p in files), 7)
        files[2].write_bytes(b"outside")
        journal = next(history.glob("*/operation.json"))
        self.assertEqual(rollback(journal), [str(files[2].resolve())])
        self.assertEqual(sum(p.read_bytes() == b"foo\r\nfoo" for p in files), 19)
        self.assertEqual(files[2].read_bytes(), b"outside")
        self.assertEqual(rollback(journal), [str(files[2].resolve())])

    def test_selection(self):
        p = self.root / "a.txt"
        p.write_bytes(b"x\r\nx\nx\r")
        plans, _ = search(
            [self.root], "*.txt", ("x", False, True, False), "y", threading.Event(), "", False
        )
        self.assertEqual(choose(plans[0], [1]).output, b"x\r\ny\nx\r")

    def test_roots_exclusions(self):
        roots = []
        for i in range(2):
            r = self.root / str(i)
            r.mkdir()
            roots.append(r)
            for f in ["a.txt", "b.txt", "c.txt"]:
                (r / f).write_bytes(b"x")
            (r / ".gitignore").write_bytes(b"b.txt")
        plans, _ = search(roots, "*.txt", ("x", False, True, False), None, threading.Event(), "a.*", True)
        self.assertEqual([p.path.name for p in plans], ["c.txt"] * 2)

    def test_profile_roundtrip(self):
        for old in ["3.6", "4.3", "4.9"]:
            root = self.root / old
            path = root / old
            path.mkdir(parents=True)
            src = path / "session.json"
            src.write_text('{"language":"uz","tabs":[{"x":1}]}')
            dest = migrate(root)
            copy = dest / "session.json"
            self.assertEqual(json.loads(copy.read_bytes())["language"], "uz")
            self.assertEqual("tabs" in json.loads(copy.read_bytes()), old != "3.6")
            copy.write_bytes(b"{}")
            self.assertEqual(migrate(root), dest)
            prev = restore_profile(root)
            self.assertEqual((prev / "session.json").read_bytes(), b"{}")
            self.assertEqual(json.loads(copy.read_bytes())["language"], "uz")
            self.assertEqual(json.loads(src.read_bytes())["tabs"], [{"x": 1}])

    def test_bad_session(self):
        root = self.root / "4.3"
        root.mkdir()
        (root / "session.json").write_bytes(b"{")
        self.assertIn("invalid", (migrate(self.root) / "migration.json").read_text())

    def test_preflight_missing(self):
        with self.assertRaisesRegex(ValueError, "PyQt6|pyqt6"):
            verify(self.root, Path(__file__).parent / "wheels" / "runtime.lock")

    def test_mixed_save(self):
        w = self.editor()
        p = self.root / "a.txt"
        p.write_bytes(b"\xef\xbb\xbfaaa\r\nbbb\nccc\rddd")
        w.open_paths([p])
        e = w.get_current_text_edit()
        w.set_position(e, 4)
        e.insertPlainText("new\n")
        w.file_manager.write_document(w.get_current_tab_data(), p)
        self.assertEqual(p.read_bytes(), b"\xef\xbb\xbfaaa\r\nnew\r\nbbb\nccc\rddd")

    def test_key_conflict(self):
        w = self.editor()
        k = w.tools5
        with self.assertRaises(ValueError):
            k.key("Сохранить", QKeySequence("Ctrl+O"))
        k.key("Сохранить", QKeySequence("Ctrl+Alt+F9"))
        self.assertEqual(k.commands["Сохранить"].shortcut().toString(), "Ctrl+Alt+F9")

    def test_100_snapshots(self):
        w = self.editor()
        w.get_current_text_edit().insertPlainText("0")
        for i in range(1, 100):
            w.new_tab()
            w.get_current_text_edit().insertPlainText(str(i))
        w.recovery.checkpoint()
        self.assertEqual(len(list(w.recovery.folder.glob("*.json"))), 100)
        self.assertEqual(w.recovery.pending(), [])

    def test_merge_source(self):
        w = self.editor()
        p = self.root / "p.txt"
        p.write_bytes(b"base")
        w.open_paths([p])
        w.get_current_text_edit().insertPlainText("L")
        w.recovery.checkpoint()
        p.write_bytes(b"D")
        data = json.loads(w.get_current_tab_data()["snapshot"].read_bytes())
        self.assertEqual(data["base"], "base")
        self.assertEqual(w.tools5.records()[0][1][0], "merge")
        self.assertEqual(p.read_bytes(), b"D")
