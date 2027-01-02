"""Один таймер, снимки прежней версии и отдельные аварийные черновики."""
from app.i18n import t
import time
import uuid
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app.core.storage import atomic_write, raw_text, read_text, fingerprint


class AutoSaveManager:
    def __init__(self, editor):
        self.editor = editor
        self.autosave_timer = QTimer(editor)
        self.autosave_timer.timeout.connect(self.autosave)
        self.busy = False

    def sync(self):
        w = self.editor
        w.menu_manager.autosave_action.setChecked(w.auto_save_enabled)
        if w.auto_save_enabled:
            self.autosave_timer.start(w.auto_save_interval)
        else:
            self.autosave_timer.stop()
        w.update_status()

    def toggle_autosave(self):
        self.editor.auto_save_enabled = not self.editor.auto_save_enabled
        self.sync()

    def set_autosave_interval(self, minutes):
        self.editor.auto_save_interval = max(1, min(1440, int(minutes))) * 60_000
        self.sync()

    def backup(self, path, original):
        self.backup_to(self.editor.backup_dir,path,original)

    @staticmethod
    def backup_to(folder,path,original):
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        key = fingerprint(str(path).encode("utf-8")).hex()[:16]
        name = f"{key}_{int(time.time() * 1000)}_{uuid.uuid4().hex[:12]}_{path.name[:45]}.bak"
        atomic_write(folder / name, original)
        # Только созданные программой версии одного документа.
        older = sorted((p for p in folder.glob(f"{key}_*.bak") if p.name != name),
                       key=lambda p: (p.stat().st_mtime_ns, p.name))
        for old in older[:-19]:
            old.unlink()

    def remove_draft(self, tab):
        if tab.get("draft"):
            try:
                tab["draft"].unlink(missing_ok=True)
                tab["draft"] = None
            except OSError as exc:
                self.editor.statusBar().showMessage(f"{t('Не удалось убрать черновик')} — {exc}")

    def recover(self, backup=False):
        folder = self.editor.backup_dir if backup else self.editor.draft_dir
        selected, _ = QFileDialog.getOpenFileName(
            self.editor, t("Открыть копию как новый документ"), str(folder),
            t("Резервные копии") + " (*.bak)" if backup else t("Черновики") + " (*.txt)")
        if not selected:
            return
        try:
            data = Path(selected).read_bytes()
            text, enc, bom, newline = read_text(data)
            self.editor.new_tab(content=text, encoding=enc, bom=bom, newline=newline)
            self.editor.get_current_text_edit().document().setModified(True)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self.editor, t("Не удалось прочитать копию"), str(exc))

    def autosave(self):
        w = self.editor
        if not w.auto_save_enabled or self.busy or w.closing or QApplication.activeModalWidget():
            return
        self.busy = True
        errors = []
        try:
            for tab in list(w.tab_data.values()):
                if not tab["modified"]:
                    continue
                try:
                    if tab["file_path"]:
                        w.file_manager.write_document(tab, Path(tab["file_path"]), auto=True)
                    else:
                        w.draft_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                        draft = tab.get("draft") or (w.draft_dir / f"{uuid.uuid4().hex}.txt")
                        atomic_write(draft, raw_text(tab["text_edit"]).encode("utf-8"))
                        tab["draft"] = draft
                except (OSError, ValueError, RuntimeError) as exc:
                    errors.append(f"{tab['name']} — {exc}")
            if errors:
                w.statusBar().showMessage(t("Ошибка автосохранения") + " • " + " | ".join(errors))
        finally:
            self.busy = False
