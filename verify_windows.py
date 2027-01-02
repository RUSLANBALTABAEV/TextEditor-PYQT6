"""Run the actual setup cycle only on a clean Windows test account."""

import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from app import __version__
from windows_installer import SETUP_NAME, ROOT, check_pe

UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\TextEditorPyQt"
SHELL = r"Software\Classes\*\shell\TextEditorPyQt"
DOCUMENT = r"Software\Classes\TextEditorPyQt.Document"
OPENWITH = r"Software\Classes\.txt\OpenWithProgids"
DEFAULT = r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.txt\UserChoice"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def value(key, name="", exists=False):
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as sub:
            return True if exists else winreg.QueryValueEx(sub, name)[0]
    except FileNotFoundError:
        return None


def wait_until(check, label, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = check()
        if found:
            return found
        time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for {label}")


def editor_window(filename):
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user.FindWindowW.restype = wintypes.HWND
    return user.FindWindowW(None, f"{filename} — TextEditor {__version__} · Open Source")


def check_editor(exe, work):
    env = dict(os.environ, TEXTEDITOR_VERIFY="1",USERPROFILE=str(work), HOME=str(work))
    subprocess.run([exe, "--smoke-test"], check=True, env=env, timeout=120)
    print("PASS installed app smoke test", flush=True)
    a = work / "Первый документ.txt"
    b = work / "Ikkinchi & test.txt"
    a.write_text("hello", encoding="utf-8")
    b.write_text("salom", encoding="utf-8")
    proc = subprocess.Popen([exe, a], env=env)
    win = None
    try:
        win = wait_until(lambda: editor_window(a.name), "first file")
        subprocess.run([exe, b], env=env, timeout=90, check=True)
        other = wait_until(lambda: editor_window(b.name), "second file")
        require(win == other, "Second document did not open in the first editor")
    finally:
        if win:
            user = ctypes.WinDLL("user32", use_last_error=True)
            user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user.PostMessageW(win, 0x0010, 0, 0)
        proc.wait(timeout=40)
    require(
        proc.returncode == 0 and a.read_bytes() == b"hello" and b.read_bytes() == b"salom",
        "Closing the installed app changed a document or failed",
    )
    print("PASS Unicode paths and second launch in the same editor", flush=True)
    return a


def check_blocked_update(exe, install):
    # Deliberately deny deletion of this test EXE until setup returns.
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    create = api.CreateFileW
    create.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    create.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    old = exe.read_bytes()
    h = create(str(exe), 0x80000000, 1, None, 3, 0, None)
    if h in (None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        result = subprocess.run(install, timeout=120)
        require(result.returncode != 0, "Update of locked executable unexpectedly succeeded")
    finally:
        api.CloseHandle(h)
    require(exe.read_bytes() == old, "A blocked update changed the executable")
    print("PASS blocked update preserved installed EXE", flush=True)


def verify():
    if sys.platform != "win32":
        raise RuntimeError("Requires a clean Windows x64 test account.")
    setup, portable = ROOT / "dist" / SETUP_NAME, ROOT / "dist" / "TextEditor.exe"
    check_pe(setup)
    check_pe(portable, app=True)
    for key in (UNINSTALL, SHELL, DOCUMENT):
        require(not value(key, exists=True), f"Use a clean Windows test account. Found {key}")
    require(value(OPENWITH, "TextEditorPyQt.Document") is None, "Existing file integration detected")
    original_default = value(DEFAULT, "ProgId")
    # The installer must only target this disposable test directory. NSIS /D is always last.
    with tempfile.TemporaryDirectory(prefix="Editor50-") as d:
        work = Path(d)
        target = work / "Проверка TextEditor"
        uninstaller = target / "Uninstall.exe"
        install = subprocess.list2cmdline([str(setup)]) + " /S /D=" + str(target)
        exe = target / "TextEditor.exe"
        test_document = None
        marker = target / "user-file.txt"
        try:
            for step in ("install", "upgrade", "repair"):
                if step == "repair":
                    require(exe.is_file() and exe.parent == target, "Missing installed file")
                    exe.unlink()  # Disposable test installation only.
                subprocess.run(install, check=True, timeout=120)
                require(value(UNINSTALL, "DisplayVersion") == __version__, "Wrong version")
                require(Path(value(UNINSTALL, "InstallLocation") or "") == target, "Unexpected install path")
                require(exe.read_bytes() == portable.read_bytes(), "Installed bytes differ")
                require(value(SHELL + r"\command") == f'"{exe}" "%1"', "Shell command mismatch")
                require(
                    value(OPENWITH, "TextEditorPyQt.Document") is not None, "OpenWith registration missing"
                )
                require(value(DEFAULT, "ProgId") == original_default, "Default application changed")
                require(uninstaller.is_file(), "Uninstaller missing")
                print("PASS", step, flush=True)
                if step == "install":
                    test_document = check_editor(exe, work)
                    marker.write_bytes(b"KEEP")
                    check_blocked_update(exe, install)
                if step == "upgrade":
                    subprocess.run(install.replace(" /S /D=", " /S /EXPLORER=0 /D="), check=True, timeout=120)
                    require(
                        not value(SHELL, exists=True) and value(OPENWITH, "TextEditorPyQt.Document") is None,
                        "Explorer integration was not removed",
                    )
                    require(value(DEFAULT, "ProgId") == original_default, "Default app changed")
                    subprocess.run(install.replace(" /S /D=", " /S /EXPLORER=1 /D="), check=True, timeout=120)
                    require(value(SHELL + r"\command") == f'"{exe}" "%1"', "Explorer integration missing")
                    print("PASS Explorer integration off and on", flush=True)
        finally:
            if uninstaller.is_file() and Path(value(UNINSTALL, "InstallLocation") or "") == target:
                subprocess.run([uninstaller, "/S"], cwd=work, check=True, timeout=120)
                wait_until(lambda: not value(UNINSTALL, exists=True) and not uninstaller.exists(), "removal")
        for key in (UNINSTALL, SHELL, DOCUMENT):
            require(not value(key, exists=True), f"Key remains after removal: {key}")
        require(
            not exe.exists() and value(OPENWITH, "TextEditorPyQt.Document") is None,
            "Application or OpenWith entry was left behind",
        )
        require(
            marker.read_bytes() == b"KEEP" and test_document.read_bytes() == b"hello", "User files changed"
        )
        require((work / ".texteditor" / __version__.split(".")[0] / "session.json").is_file(), "Test profile missing")
        require(value(DEFAULT, "ProgId") == original_default, "Default application changed")
        print("PASS uninstall, registry cleanup, document and profile preservation", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--clean-account",
        action="store_true",
        required=True,
        help="Use only in a disposable Windows account. Installs and uninstalls this build.",
    )
    parser.parse_args()
    verify()
