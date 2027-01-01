"""Offline kit. Never executes Windows binaries during the Python test suite."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import windows_installer as inst

ROOT = Path(__file__).resolve().parent


class OfflineKit(unittest.TestCase):
    def test_launcher_uses_active_environment_first(self):
        text = (ROOT / "START.bat").read_text(encoding="ascii")
        self.assertLess(text.index("%VIRTUAL_ENV%"), text.index(".venv-build"))
        self.assertLess(text.index("goto launch"), text.index("call build_windows.bat"))
        self.assertNotIn("pip install", text.lower())
        self.assertIn("from app.texteditor import TextEditorApp", text)

    def test_no_network_in_batch_install(self):
        script = (ROOT / "build_windows.bat").read_text(encoding="ascii")
        steps = [s for s in script.splitlines() if " install " in s and "-m pip" in s]
        self.assertEqual(len(steps), 1)
        for flag in ("--no-index", "--require-hashes", "--find-links=wheels"):
            self.assertIn(flag, steps[0])
        self.assertIn("TEXTEDITOR_OFFLINE=1", script)

    def test_offline_wheel_hashes(self):
        wheelhouse = ROOT / "wheels"
        locked = {}
        for name in ("runtime.lock", "build.lock"):
            for line in (wheelhouse / name).read_text(encoding="ascii").splitlines():
                if not line.startswith("-r "):
                    pkg, digest = line.split(" --hash=sha256:")
                    locked[pkg] = digest
        self.assertEqual(len(locked), 10)
        self.assertTrue(set((ROOT / "requirements.txt").read_text().splitlines()).issubset(locked))
        hashes = set()
        for package in wheelhouse.glob("*.whl"):
            with package.open("rb") as f:
                hashes.add(hashlib.file_digest(f, "sha256").hexdigest())
        self.assertEqual(hashes, set(locked.values()))

    def test_bundled_nsis_never_downloads(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, MAKENSIS="", TEXTEDITOR_OFFLINE="1"), \
             patch.object(inst, "urlopen") as network:
            path = inst.compiler_path(Path(temp))
            network.assert_not_called()
            inst.check_pe(path)
            self.assertTrue((path.parent / "Contrib" / "Language files" / "Uzbek.nsh").exists())

    def test_missing_nsis_without_network(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(inst, "ROOT", Path(temp)), \
             patch.dict(os.environ, {"MAKENSIS": "", "TEXTEDITOR_OFFLINE": "1", "ProgramFiles": "",
                                     "ProgramFiles(x86)": "", "LOCALAPPDATA": ""}), \
             patch.object(inst, "urlopen") as network:
            with self.assertRaisesRegex(RuntimeError, "Missing installer"):
                inst.compiler_path(Path(temp))
            network.assert_not_called()
