"""Сборка TextEditor из корня проекта. Windows EXE создаётся только на Windows."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app import __version__
from app.build_info import TARGET
from windows_installer import compile_installer, compiler_path, SETUP_NAME

ROOT = Path(__file__).resolve().parent


def run(args, *, timeout=None):
    subprocess.run([str(x) for x in args], cwd=ROOT, check=True, timeout=timeout)


def authenticode(path):
    cert = os.environ.get("TEXTEDITOR_CERT_SHA1", "").strip()
    if not cert:
        return
    if sys.platform != "win32" or not re.fullmatch("[0-9a-fA-F]{40}", cert):
        raise ValueError("Windows certificate thumbprint must have 40 hex digits")
    tool = os.environ.get("TEXTEDITOR_SIGNTOOL", "signtool.exe")
    run([tool, "sign", "/sha1", cert, "/fd", "SHA256", path], timeout=180)
    run([tool, "verify", "/pa", path], timeout=60)


def make_version_file(path):
    numbers = tuple(int(part) for part in __version__.split("."))
    version = (numbers + (0, 0, 0, 0))[:4]
    data = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={version}, prodvers={version}, mask=0x3f,
                    flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
        StringStruct('FileDescription', 'TextEditor {__version__}'),
        StringStruct('FileVersion', '{__version__}'),
        StringStruct('InternalName', 'TextEditor'),
        StringStruct('OriginalFilename', 'TextEditor.exe'),
        StringStruct('ProductName', 'TextEditor {TARGET.title()}'),
        StringStruct('ProductVersion', '{__version__}')])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""
    path.write_text(data, encoding="utf-8")


def build(native=False, installer=False):
    windows = sys.platform == "win32"
    if installer and not windows:
        raise RuntimeError("Run build_installer.bat on Windows x64 to create the setup EXE.")
    if not windows and not (native and sys.platform.startswith("linux")):
        raise RuntimeError(
            "For a Windows EXE run build_windows.bat on Windows. For a local Linux binary use --native."
        )
    for name in (
        "main.py",
        "app/texteditor.py",
        "TextEditor.ico",
        "LICENSE.txt",
        "test_texteditor.py",
        "test_regression.py",
    ):
        if not (ROOT / name).is_file():
            raise FileNotFoundError(name)
    if installer and not (ROOT / "installer" / "TextEditor.nsi").is_file():
        raise FileNotFoundError("installer/TextEditor.nsi")
    try:
        from PyQt6.QtCore import QLibraryInfo
    except ImportError as exc:
        raise RuntimeError(
            f"{exc}. Run build_installer.bat or use the active environment: "
            "python -m pip install -r requirements-build.txt"
        ) from exc
    translation = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) / "qtbase_ru.qm"
    if not translation.is_file():
        raise FileNotFoundError(translation)
    python = sys.executable
    run([python, "-m", "pip", "check"])
    try:
        run([python, "-m", "PyInstaller", "--version"], timeout=30)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "Install the build tools: python -m pip install -r requirements-build.txt"
        ) from exc
    run([python, "-B", "-m", "unittest", "discover", "-v"], timeout=180)
    run([python, "-B", ROOT / "main.py", "--smoke-test"], timeout=60)
    signing = None
    if windows and os.environ.get("TEXTEDITOR_SIGN") == "1":
        from release import publisher, sign

        signing = publisher()
    binary = "TextEditor.exe" if windows else "TextEditor"
    with TemporaryDirectory(prefix=".te-build-", dir=ROOT) as temp:
        workspace = Path(temp)
        out = workspace / "output"
        cmd = [
            python,
            "-m",
            "PyInstaller",
            "--onefile",
            "--windowed",
            "--noupx",
            "--name",
            "TextEditor",
            "--distpath",
            out,
            "--workpath",
            workspace / "work",
            "--specpath",
            workspace,
            "--paths",
            ROOT,
            "--add-data",
            f"{ROOT / 'TextEditor.ico'}:.",
            "--add-data",
            f"{ROOT / 'LICENSE.txt'}:.",
            "--add-data",
            f"{ROOT / 'NOTICE.txt'}:.",
            "--add-data",
            f"{translation}:translations",
        ]
        for filename in ("COPYING", "COPYING.LESSER", "THIRD_PARTY.md"):
            cmd.extend(["--add-data", f"{ROOT / filename}:."])
        if TARGET != "full":
            for name in ("full", "stream"):
                cmd.extend(["--exclude-module", "app.v5." + name])
        if TARGET == "open":
            for name in ("projects", "code", "edit"):
                cmd.extend(["--exclude-module", "app.v5." + name])
        if windows:
            version_file = workspace / "version.txt"
            make_version_file(version_file)
            cmd.extend(["--icon", ROOT / "TextEditor.ico", "--version-file", version_file])
        if (ROOT / "update.pub").is_file():
            cmd.extend(["--add-data", f"{ROOT / 'update.pub'}:."])
        cmd.append(ROOT / "main.py")
        run(cmd)
        candidate = out / binary
        if not candidate.is_file() or not candidate.stat().st_size:
            raise RuntimeError(f"Build did not produce a new {binary}.")
        if windows:
            authenticode(candidate)
        run([candidate, "--smoke-test"], timeout=120)
        target = ROOT / "dist" / binary
        target.parent.mkdir(exist_ok=True)
        os.replace(candidate, target)
        print(f"OK - TextEditor {__version__} - dist/{binary}", flush=True)
        if installer:
            # Если NSIS недоступен, собранный и проверенный редактор всё равно остаётся в dist.
            compiler = compiler_path(workspace)
            setup = compile_installer(target, workspace, compiler)
            authenticode(setup)
            os.replace(setup, target.parent / SETUP_NAME)
            print(f"OK - Windows installer - dist/{SETUP_NAME}", flush=True)
        if signing:
            print("Signed", sign(target, signing))
            if installer:
                print("Signed", sign(target.parent / SETUP_NAME, signing))
        return target


def main():
    parser = argparse.ArgumentParser(description="Build and test TextEditor")
    parser.add_argument("--native", action="store_true", help="Allow Linux builds on Linux")
    parser.add_argument(
        "--installer",
        action="store_true",
        help="Also build the multilingual per-user Windows setup EXE with NSIS",
    )
    args = parser.parse_args()
    try:
        build(args.native, installer=args.installer)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Build failed - {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
