"""Второй этап сборки. Передаём NSIS только проверенный EXE и файлы лицензии."""

import hashlib
import io
import mmap
import os
from pathlib import Path
import shutil
import struct
import subprocess
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

from app import __version__
from app.build_info import TARGET

# Данные nsis-3.13.zip из @nsis/release-data 0.2.0, поле artifacts.zip.
NSIS_URL = "https://downloads.sourceforge.net/project/nsis/NSIS%203/3.13/nsis-3.13.zip"
NSIS_SHA256 = "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8"
NSIS_SIZE = 2363925
SETUP_NAME = f"TextEditor-{__version__}-x64-Setup.exe"
ROOT = Path(__file__).resolve().parent


def unpack_compiler(data, folder):
    if len(data) != NSIS_SIZE or hashlib.sha256(data).hexdigest() != NSIS_SHA256:
        raise RuntimeError(
            "The NSIS download failed verification. No downloaded code was run. "
            "Install NSIS 3 from https://nsis.sourceforge.io/Download and retry."
        )
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(folder)
    except BadZipFile as exc:
        raise RuntimeError("Invalid NSIS archive.") from exc
    # Учитываем и MakeNSIS.exe, и makensis.exe на Windows.
    for candidate in sorted(folder.rglob("makensis.exe"), key=lambda p: len(p.parts)):
        if candidate.is_file():
            return candidate
    raise RuntimeError("makensis.exe was not found in the verified NSIS package.")


def compiler_path(workspace):
    specified = os.environ.get("MAKENSIS")
    if specified:
        path = Path(specified.strip('"'))
        if not path.is_absolute() or not path.is_file():
            raise RuntimeError("MAKENSIS must contain the full path to makensis.exe.")
        return path
    archive = ROOT / "installer" / "nsis-3.13.zip"
    if archive.is_file():
        return unpack_compiler(archive.read_bytes(), workspace / "nsis-tool")
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        location = os.environ.get(variable)
        if not location:
            continue
        prefix = Path(location)
        if variable == "LOCALAPPDATA":
            prefix /= "Programs"
        for extra in ("", "Bin"):
            candidate = prefix / "NSIS" / extra / "makensis.exe"
            if candidate.is_file():
                return candidate
    if os.environ.get("TEXTEDITOR_OFFLINE") == "1":
        raise RuntimeError(
            "Missing installer/nsis-3.13.zip. Extract the complete offline package or install NSIS 3."
        )
    print("Downloading portable NSIS 3.13 from SourceForge for this build only...", flush=True)
    try:
        with urlopen(
            Request(NSIS_URL, headers={"User-Agent": f"TextEditor-Build/{__version__}"}), timeout=45
        ) as response:
            if not response.geturl().lower().startswith("https://"):
                raise OSError("The mirror did not use HTTPS")
            data = response.read(NSIS_SIZE + 1)
    except OSError as exc:
        raise RuntimeError(
            "NSIS download failed. Install NSIS 3 from https://nsis.sourceforge.io/Download and retry."
        ) from exc
    return unpack_compiler(data, workspace / "nsis-tool")


def check_pe(path, *, app=False):
    """Проверить формат результата, не запуская мастер установки."""
    with path.open("rb") as f:
        header = f.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise RuntimeError(f"Invalid Windows executable: {path.name}")
        f.seek(struct.unpack_from("<I", header, 60)[0])
        signature = f.read(6)
    if len(signature) != 6 or signature[:4] != b"PE\x00\x00" or (app and signature[4:] != b"\x64\x86"):
        raise RuntimeError(f"Unexpected PE format or architecture: {path.name}")


def compile_installer(exe, workspace, compiler):
    check_pe(exe, app=True)
    stage = workspace / "setup"
    stage.mkdir()
    shutil.copyfile(exe, stage / "TextEditor.exe")
    for name in (
        "LICENSE.txt",
        "NOTICE.txt",
        "COPYING",
        "COPYING.LESSER",
        "THIRD_PARTY.md",
        "installer/TextEditor.nsi",
    ):
        shutil.copyfile(ROOT / name, stage / Path(name).name)
    numeric = ".".join((__version__.split(".") + ["0"] * 4)[:4])
    prefix = "/" if os.name == "nt" else "-"
    cmd = [
        str(compiler),
        prefix + "V3",
        prefix + "INPUTCHARSET",
        "UTF8",
        prefix + "DEDITION=" + ("Open Source" if TARGET == "open" else TARGET.title()),
        prefix + "DAPPVERSION=" + __version__,
        prefix + "DVERSION4=" + numeric,
        "TextEditor.nsi",
    ]
    env = os.environ.copy()
    if os.name == "nt":
        # Не использовать заголовки и плагины другой установки NSIS.
        env.pop("NSISDIR", None)
        env.pop("NSISCONFDIR", None)
    subprocess.run(cmd, cwd=stage, check=True, timeout=300, env=env)
    setup = stage / SETUP_NAME
    check_pe(setup)
    if setup.stat().st_size <= exe.stat().st_size:
        # Установщик использует SetCompress off, поэтому он больше вложенного EXE.
        raise RuntimeError("Installer payload is missing or incomplete.")
    with setup.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
        if mapped.find(exe.read_bytes()) == -1:
            raise RuntimeError("NSIS did not embed the verified TextEditor.exe.")
    return setup
