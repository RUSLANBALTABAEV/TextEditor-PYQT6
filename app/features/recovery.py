"""Separate snapshots of dirty tabs. Never apply to the original file on disk."""

import json
from pathlib import Path
import re
import uuid
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QMessageBox
from app.core.storage import atomic_write, raw_text
from app.i18n import t


class Recovery:
    def __init__(self, w):
        self.w = w
        self.folder = w.config_dir / "recovery"
        self.timer = QTimer(w)
        self.timer.timeout.connect(self.checkpoint)

    def sync(self):
        if self.w.recovery_enabled:
            self.timer.start(10_000)
        else:
            self.timer.stop()
            for tab in self.w.tab_data.values():
                self.forget(tab)

    def forget(self, tab):
        path = tab.get("snapshot")
        if not path:
            return
        try:
            path.unlink(missing_ok=True)
            tab.pop("snapshot", None)
            tab.pop("snapshot_revision", None)
        except OSError as exc:
            self.w.statusBar().showMessage(f"{t('Не удалось удалить копию')} — {exc}")

    def checkpoint(self):
        if self.w.closing or not self.w.recovery_enabled:
            return
        for tab in self.w.tab_data.values():
            edit = tab["text_edit"]
            if not tab["modified"]:
                self.forget(tab)
                continue
            revision = edit.document().revision()
            if tab.get("snapshot_revision") == revision:
                continue
            try:
                self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                path = tab.get("snapshot") or self.folder / (uuid.uuid4().hex + ".json")
                data = {
                    "path": tab["file_path"],
                    "base": tab.get("base"),
                    "encoding": tab["encoding"],
                    "mixed": tab.get("mixed"),
                    "bom": tab["bom"].hex(),
                    "name": tab["name"],
                    "text": raw_text(edit),
                    "position": edit.textCursor().position(),
                    "eol": tab["newline"],
                }
                atomic_write(path, json.dumps(data, ensure_ascii=False).encode("utf-8"))
                tab.update(snapshot=path, snapshot_revision=revision)
            except (OSError, ValueError, RuntimeError) as exc:
                self.w.statusBar().showMessage(f"{t('Ошибка создания аварийной копии')} — {exc}")

    def pending(self):
        live = {tab.get("snapshot") for tab in self.w.tab_data.values()}
        return sorted(
            p
            for p in self.folder.glob("*.json")
            if p not in live
            and re.fullmatch("[0-9a-f]{32}[.]json", p.name)
            and not p.is_symlink()
            and p.is_file()
        )

    def restore(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("text"), str):
            raise ValueError(t("Неправильный формат копии"))
        newline = data.get("eol")
        self.w.new_tab(content=data["text"], newline=newline if newline in ("\n", "\r\n", "\r") else "\n")
        tab = self.w.get_current_tab_data()
        edit = tab["text_edit"]
        if isinstance(data.get("name"), str):
            tab["name"] = f"{t('Восстановлено')} · {data['name'][:128]}"
            tab.pop("untitled", None)
        from app.utils.constants import ENCODINGS
        from app.core.storage import BOMS

        enc = data.get("encoding")
        if isinstance(enc, str) and enc in ENCODINGS:
            tab["encoding"] = enc
            if enc in BOMS and data.get("bom") == BOMS[enc].hex():
                tab["bom"] = BOMS[enc]
        if isinstance(data.get("mixed"), str) and isinstance(data.get("base"), str):
            tab.update(mixed=data["mixed"], base=data["base"])
        tab["snapshot"] = path
        if isinstance(data.get("path"), str):
            tab["recovered_path"] = data["path"]
            if isinstance(data.get("base"), str):
                tab["base"] = data["base"]
        self.w.set_position(edit, data.get("position"))
        edit.document().setModified(True)

    def offer(self, startup=False):
        try:
            files = self.pending()
        except OSError as exc:
            QMessageBox.warning(self.w, t("Ошибка восстановления"), str(exc))
            return
        if not files:
            if not startup:
                self.w.statusBar().showMessage(t("Нет аварийных копий"), 4000)
            return
        b = QMessageBox.StandardButton
        if (
            QMessageBox.question(
                self.w,
                t("Восстановление"),
                t("Открыть найденные копии в новых вкладках? Количество — {}", len(files)),
                b.Yes | b.No,
                b.Yes,
            )
            == b.Yes
        ):
            for path in files:
                try:
                    self.restore(path)
                except (OSError, ValueError, RuntimeError, RecursionError) as exc:
                    QMessageBox.warning(self.w, t("Ошибка восстановления"), str(exc))
