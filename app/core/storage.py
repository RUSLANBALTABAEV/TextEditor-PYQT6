"""Общие операции с байтами. Для текстовых файлов учитываем BOM и концы строк."""
from app.i18n import t
import codecs
import hashlib
from pathlib import Path

from PyQt6.QtCore import QIODevice, QSaveFile

from app.utils.constants import ENCODINGS

BOMS = {
    "utf-32-le": codecs.BOM_UTF32_LE, "utf-32-be": codecs.BOM_UTF32_BE,
    "utf-8": codecs.BOM_UTF8, "utf-16-le": codecs.BOM_UTF16_LE,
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
            text = data[len(bom):].decode(encoding)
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
    text = raw_text(tab["text_edit"]).replace("\n", tab["newline"])
    return bom + text.encode(encoding)


def same_path(a, b):
    a, b = Path(a), Path(b)
    try:
        return a.samefile(b)
    except OSError:
        return a.resolve() == b.resolve()
