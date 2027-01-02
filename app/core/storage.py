"""Общие операции с байтами. Для текстовых файлов учитываем BOM и концы строк."""

from app.i18n import t
import codecs
import hashlib
from pathlib import Path

from PyQt6.QtCore import QIODevice, QSaveFile

from app.utils.constants import ENCODINGS

BOMS = {
    "utf-32-le": codecs.BOM_UTF32_LE,
    "utf-32-be": codecs.BOM_UTF32_BE,
    "utf-8": codecs.BOM_UTF8,
    "utf-16-le": codecs.BOM_UTF16_LE,
    "utf-16-be": codecs.BOM_UTF16_BE,
}


def fingerprint(data):
    return hashlib.sha256(data).digest()


def atomic_write(path, data):
    """Перед заменой проверяем, что Qt записал все байты во временный файл."""
    f = QSaveFile(str(path))
    f.setDirectWriteFallback(False)
    mode = QIODevice.OpenModeFlag
    if not f.open(mode.WriteOnly | mode.Unbuffered):
        raise OSError(f.errorString())
    try:
        # При ограничении размера файла буферизованный write() может принять
        # все данные, даже если ОС записала лишь часть. Не публикуем такой файл.
        written = f.write(data)
        if written != len(data) or not f.flush() or f.size() != len(data):
            raise OSError(t("Неполная запись файла {}. Оригинал не заменён.", path))
    except BaseException:
        f.cancelWriting()
        raise
    if not f.commit():
        raise OSError(f.errorString())


def read_text(data, preferred=None):
    bom = b""
    if preferred and preferred not in ENCODINGS:
        raise ValueError(t("Неизвестная кодировка"))
    choices = (preferred,) if preferred else ("utf-8", "cp1251", "cp1252", "latin-1")
    for name, mark in BOMS.items():
        if data.startswith(mark):
            bom = mark
            choices = (name,)
            break
    for encoding in choices:
        try:
            text = data[len(bom) :].decode(encoding)
            break
        except UnicodeDecodeError:
            if encoding == choices[-1]:
                raise
    if "\x00" in text:
        raise ValueError(t("Обнаружены нулевые байты. Файл не открыт как текст."))
    pairs = text.count("\r\n")
    counts = {"\r\n": pairs, "\n": text.count("\n") - pairs, "\r": text.count("\r") - pairs}
    newline = max(counts, key=counts.get) if any(counts.values()) else "\n"
    return text.replace("\r\n", "\n").replace("\r", "\n"), encoding, bom, newline


def raw_text(edit):
    # В отличие от toPlainText() сохраняет неразрывные пробелы.
    return edit.document().toRawText().replace("\u2029", "\n")


def encoded_text(tab, encoding, bom):
    text = physical_text(tab, raw_text(tab["text_edit"]))
    return bom + text.encode(encoding)


def same_path(a, b):
    a, b = Path(a), Path(b)
    try:
        return a.samefile(b)
    except OSError:
        return a.resolve() == b.resolve()


def track_original(tab, data):
    import re

    original = data[len(tab["bom"]) :].decode(tab["encoding"])
    tab["base"] = original.replace("\r\n", "\n").replace("\r", "\n")
    tab.pop("normalize", None)
    tab.pop("format_dirty", None)
    tab["mixed"] = original if re.search(r"[\r\n]", original.replace(tab["newline"], "")) else None
    if tab["newline"] in ("\n", "\r") and "\r\n" in original:
        tab["mixed"] = original


def physical_text(tab, text):
    """Reuse physical endings on matched lines. A new line uses the configured default."""
    import re, difflib

    default = tab["newline"]
    if not tab.get("mixed") or tab.get("normalize"):
        return text.replace("\n", default)
    endings = re.findall(r"\r\n|\r|\n", tab["mixed"])
    old = tab["base"].split("\n")
    new = text.split("\n")
    result = [default] * (len(new) - 1)
    for op, a, b, c, d in difflib.SequenceMatcher(None, old, new).get_opcodes():
        if op == "equal" or op == "replace" and b - a == d - c:
            for k in range(min(b - a, len(endings) - a, len(result) - c)):
                result[c + k] = endings[a + k]
    return "".join(x + y for x, y in zip(new, result)) + new[-1]
