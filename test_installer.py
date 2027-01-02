"""Контроль сборки в изолированных каталогах без запуска установки и без сети."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.qt_checks import prepare_qt_checks
import windows_installer as inst
import build_exe


def sample_pe(machine=b"\x64\x86"):
    # Короткий образец заголовка для проверки выбора архитектуры.
    return b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0" + machine


class InstallerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="TextEditor test ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.exe = self.root / "TextEditor.exe"
        self.exe.write_bytes(sample_pe() + b"application under test")
        self.compiler = self.root / "NSIS tools" / "makensis.exe"

    def test_windows_loads_native_fonts(self):
        with patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"), patch("sys.platform", "win32"):
            prepare_qt_checks()
            self.assertEqual(os.environ["QT_QPA_PLATFORM"], "windows")

    def test_linux_offscreen(self):
        with patch.dict(os.environ, QT_QPA_PLATFORM="xcb"), patch("sys.platform", "linux"):
            prepare_qt_checks()
            self.assertEqual(os.environ["QT_QPA_PLATFORM"], "offscreen")

    def test_compiler_explicit_path(self):
        self.compiler.parent.mkdir()
        self.compiler.touch()
        with patch.dict(os.environ, MAKENSIS=str(self.compiler)), patch.object(inst, "urlopen") as fetch:
            self.assertEqual(inst.compiler_path(self.root), self.compiler)
            fetch.assert_not_called()

    def test_reject_bad_tool_package(self):
        with self.assertRaisesRegex(RuntimeError, "verification"):
            inst.unpack_compiler(bytes(inst.NSIS_SIZE), self.root / "tool")
        self.assertFalse((self.root / "tool").exists())

    def test_wrong_architecture(self):
        self.exe.write_bytes(sample_pe(b"\x4c\x01"))
        with self.assertRaisesRegex(RuntimeError, "architecture"):
            inst.compile_installer(self.exe, self.root, self.compiler)

    def test_all_files_and_payload(self):
        def fake_run(cmd, cwd, **kwargs):
            self.assertEqual(cmd[0], str(self.compiler))
            self.assertTrue(any(x.endswith("DAPPVERSION=5.0") for x in cmd))
            self.assertTrue(kwargs["check"])
            self.assertEqual({p.name for p in cwd.iterdir()},
                             {"TextEditor.exe", "TextEditor.nsi", "LICENSE.txt", "NOTICE.txt","COPYING","COPYING.LESSER","THIRD_PARTY.md"})
            (cwd / inst.SETUP_NAME).write_bytes(sample_pe(b"\x4c\x01") + (cwd / "TextEditor.exe").read_bytes())
        with patch.object(inst.subprocess, "run", side_effect=fake_run):
            result = inst.compile_installer(self.exe, self.root, self.compiler)
            self.assertEqual(result.name, "TextEditor-5.0-x64-Setup.exe")
            self.assertIn(self.exe.read_bytes(), result.read_bytes())

    def test_wrong_embedded_executable(self):
        def fake_run(cmd, cwd, **kwargs):
            (cwd / inst.SETUP_NAME).write_bytes(sample_pe() + bytes(256))
        with patch.object(inst.subprocess, "run", side_effect=fake_run):
            with self.assertRaisesRegex(RuntimeError, "did not embed"):
                inst.compile_installer(self.exe, self.root, self.compiler)

    def test_missing_output_never_publishes_stale_setup(self):
        existing = self.root / inst.SETUP_NAME
        existing.write_bytes(b"previous")
        with patch.object(inst.subprocess, "run"):
            with self.assertRaises(FileNotFoundError):
                inst.compile_installer(self.exe, self.root, self.compiler)
        self.assertEqual(existing.read_bytes(), b"previous")

    def test_native_guard(self):
        with patch("sys.platform", "linux"):
            with self.assertRaisesRegex(RuntimeError, "Windows"):
                build_exe.build(native=True, installer=True)

    def test_installer_only_removes_named_files(self):
        script = (inst.ROOT / "installer" / "TextEditor.nsi").read_text(encoding="utf-8-sig")
        self.assertIn("RequestExecutionLevel user", script)
        self.assertIn('MUI_LANGUAGE "Russian"', script)
        self.assertIn("WriteUninstaller", script)
        self.assertNotIn("HKLM", script)
        self.assertNotIn("RMDir /r", script)
        self.assertNotIn(".texteditor", script.lower())
        self.assertNotIn('Delete "$INSTDIR\\*', script)


if __name__ == "__main__":
    unittest.main(verbosity=2)
