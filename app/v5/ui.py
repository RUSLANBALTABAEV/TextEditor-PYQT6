import json
import platform
import sys
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import PYQT_VERSION_STR, qVersion
from PyQt6.QtGui import QAction, QKeySequence, QTextOption
from PyQt6.QtWidgets import (
    QDialogButtonBox,
    QFileDialog,
    QKeySequenceEdit,
    QLabel,
    QMenu,
    QMessageBox,
)

from app.core.storage import BOMS, encoded_text, fingerprint, raw_text, read_text
from app.features.large import LIMIT
from app.i18n import CATALOG, t
from app.utils.constants import APP_TITLE, ENCODINGS
from app.v5.common import Picker, ask, button, dialog, guard, row, show_text
from app.v5.editions import NAMES, TARGET, activate
from app.v5.journal import rollback
from app.v5.merge import merge

GUIDE = {
    "ru": (
        "Откройте файл через Ctrl+O. В F4 введите «шрифт», выберите команду или измените её сочетание клавиш.",
        "Снимки • В меню «Файл» откройте центр восстановления. Открытие копии не меняет файл на диске. Для отката замены закройте затронутые документы.",
        "Standard • Добавьте папки и сохраните проект. Ctrl+D выбирает следующее совпадение. Esc снимает дополнительные курсоры. В поиске по папкам разделяйте пути знаком |.",
        "Full • Через «Анализ» откройте CSV, журнал или локальную историю Git. Сравнение меняет текст вкладки только после подтверждения.",
    ),
    "en": (
        "Open with Ctrl+O. Press F4, search for “font”, run a command or change its shortcut.",
        "Recovery • Open the recovery center under File. Restoring a copy leaves the original intact. Close affected files before rolling back a replacement.",
        "Standard • Add folders and save a project. Ctrl+D selects the next occurrence. Esc clears extra cursors. Separate search roots with |.",
        "Full • Use Analysis to browse CSV, logs or local Git history. Confirm a diff to apply changes to the tab.",
    ),
    "uz": (
        "Ctrl+O orqali faylni oching. F4 ni bosing, “shrift” buyrug‘ini izlang yoki tugmalarni sozlang.",
        "Tiklash • Fayl menyusida tiklash markazini oching. Nusxani ochish asl faylni o‘zgartirmaydi. Almashtirishni bekor qilishdan avval fayllarni yoping.",
        "Standard • Jildlarni qo‘shing va loyihani saqlang. Ctrl+D keyingi moslikni tanlaydi. Esc qo‘shimcha kursorlarni olib tashlaydi. Jildlarni | bilan ajrating.",
        "Full • Tahlil menyusida CSV, jurnal yoki Git tarixini ko‘ring. O‘zgarishlarni qo‘llash uchun tasdiqlang.",
    ),
}


class Tools:
    def __init__(self, w):
        self.w = w
        self.projects = None
        self.analysis = None
        self.m = w.menu_manager
        menus = w.menuBar().actions()
        self.help = menus[-1].menu()
        file = menus[0].menu()
        fmt = menus[2].menu()
        self.add(file, "Центр восстановления", self.recover, "Ctrl+Alt+R")
        self.add(fmt, "Скрытые символы", self.hidden, "Ctrl+Shift+8")
        self.add(fmt, "Кодировка и переносы", self.encoding)
        w.statusbar_manager.encoding.mousePressEvent = guard(w, self.encoding)
        w.statusbar_manager.encoding.setToolTip(t("Кодировка и переносы"))
        self.add(self.help, "Редакция и активация", self.activation)
        self.add(self.help, "Диагностика", self.diagnostics)
        self.add(self.help, "Палитра команд", self.palette, "F4")
        self.add(self.help, "Руководство", self.guide, "Shift+F1")
        if w.tier != "open":
            from app.v5.code import Analysis
            from app.v5.edit import register
            from app.v5.projects import Projects

            self.projects = Projects(self, self.menu("Проект"))
            register(self, menus[1].menu())
            self.analysis = Analysis(self, self.menu("Документ"))
        if w.tier == "full":
            from app.v5.full import register

            register(self, self.menu("Анализ"))
        self.commands = {}
        self.defaults = {}
        for a, key, _ in self.m.labels:
            if isinstance(a, QAction) and not a.menu():
                self.commands[key] = a
                self.defaults[key] = a.shortcuts()
                custom = w.settings.value("bindings/" + key)
                if isinstance(custom, str) and custom:
                    a.setShortcut(QKeySequence(custom))
        self.m.translate()

    def translate(self):
        self.w.statusbar_manager.encoding.setToolTip(t("Кодировка и переносы"))
        if self.analysis:
            self.analysis.dock.setWindowTitle(t("Структура документа"))
            self.analysis.search.setPlaceholderText(t("Поиск…"))
            from PyQt6.QtWidgets import QPushButton

            self.analysis.dock.widget().findChild(QPushButton).setText(t("Свернуть блок"))

    def menu(self, label):
        g = QMenu(t(label), self.w)
        self.m.labels.append((g, label, None))
        self.w.menuBar().insertMenu(self.help.menuAction(), g)
        return g

    def add(self, menu, label, callback, key=None):
        a = QAction(t(label), self.w)
        if key:
            a.setShortcut(QKeySequence(key))
        a.triggered.connect(guard(self.w, callback))
        menu.addAction(a)
        self.m.labels.append((a, label, key))
        return a

    def ready(self):
        if self.projects:
            self.projects.restore()

    def shutdown(self):
        if self.projects:
            self.projects.shutdown()
        if self.analysis:
            self.analysis.job.cancel()

    def detaching(self, edit):
        if self.projects:
            self.projects.detach(edit)

    def startup(self):
        w = self.w
        if w.safe:
            return
        if self.records(True):
            self.recover()
        elif TARGET != "open" and w.tier == "open":
            self.activation()
        elif not w.settings.value("welcome5", False, type=bool):
            w.settings.setValue("welcome5", True)
            if ask(
                w,
                APP_TITLE
                + " · "
                + NAMES[w.tier]
                + "\n\n"
                + GUIDE[w.language][0]
                + "\n\n"
                + t("Открыть руководство?"),
            ):
                self.guide()

    def guide(self):
        records = [(x, x) for x in GUIDE[self.w.language]]
        records.extend(
            (a.text() + "    " + a.shortcut().toString(), key) for key, a in self.commands.items()
        )
        key = Picker(self.w, "Руководство", records).pick()
        if key in self.commands:
            self.commands[key].trigger()
        elif key:
            show_text(self.w, "Руководство", key)

    def diagnostics(self):
        w = self.w
        show_text(
            w,
            "Диагностика",
            f"{APP_TITLE} · {NAMES[w.tier]}\n{platform.system()} {platform.release()} {platform.machine()}\nPython {platform.python_version()}\nQt {qVersion()} · PyQt {PYQT_VERSION_STR}\nEXE {bool(getattr(sys, 'frozen', False))} · {TARGET}\nSafe {w.safe}\n{w.language} · {w.theme}",
        )

    def activation(self):
        w = self.w
        d, v = dialog(w, "Редакция и активация", 525, 270)
        v.addWidget(QLabel(f"{APP_TITLE}  ·  {NAMES[w.tier]}"))
        if TARGET != "open":
            v.addWidget(QLabel(t("Сборка") + " · " + NAMES[TARGET]))
        for item in GUIDE[w.language][2:]:
            label = QLabel(item)
            label.setWordWrap(True)
            v.addWidget(label)

        def install():
            path, _ = QFileDialog.getOpenFileName(d, t("Активация"), "", "TextEditor (*.lic)")
            if path:
                activate(w.config_dir, path)
                QMessageBox.information(d, APP_TITLE, t("Перезапустите программу."))
                d.accept()

        if TARGET != "open":
            v.addWidget(button(d, "Активация", install))
        v.addWidget(button(d, "Закрыть", d.accept))
        d.exec()
        d.deleteLater()

    def key(self, label, seq):
        if seq.isEmpty() or seq.toString() == "Esc":
            raise ValueError(t("Недопустимое сочетание"))
        for other, a in self.commands.items():
            if other != label and any(x.matches(seq).value or seq.matches(x).value for x in a.shortcuts()):
                raise ValueError(t("Уже используется") + " · " + a.text())
        self.commands[label].setShortcut(seq)
        self.w.settings.setValue("bindings/" + label, seq.toString())
        self.commands[label].setToolTip(self.commands[label].text() + "  (" + seq.toString() + ")")

    def palette(self):
        w = self.w
        d = Picker(w, "Палитра команд")

        def update():
            d.set_items(
                [
                    (
                        a.text()
                        + "   "
                        + a.shortcut().toString()
                        + "   ·   "
                        + " / ".join(dict.fromkeys([key, *CATALOG.get(key, {}).values()])),
                        key,
                    )
                    for key, a in self.commands.items()
                    if a.isEnabled()
                ]
            )

        def change():
            label = d.selected()
            if not label:
                return
            sub, v = dialog(d, label, 400, 140)
            entry = QKeySequenceEdit(self.commands[label].shortcut())
            v.addWidget(entry)
            ok = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            v.addWidget(ok)
            ok.accepted.connect(sub.accept)
            ok.rejected.connect(sub.reject)
            if sub.exec():
                self.key(label, entry.keySequence())
                update()
            sub.deleteLater()

        def reset():
            if ask(d, t("Сбросить сочетания?")):
                w.settings.remove("bindings")
                for k, a in self.commands.items():
                    a.setShortcuts(self.defaults[k])
                self.m.translate()
                update()

        row(d.box, button(d, "Изменить сочетание", change), button(d, "Сбросить сочетания", reset))
        update()
        cmd = d.pick()
        if cmd:
            self.commands[cmd].trigger()

    def hidden(self):
        doc = self.w.get_current_text_edit().document()
        opts = doc.defaultTextOption()
        f = QTextOption.Flag
        opts.setFlags(opts.flags() ^ (f.ShowTabsAndSpaces | f.ShowLineAndParagraphSeparators))
        doc.setDefaultTextOption(opts)

    def encoding(self):
        w = self.w
        tab = w.get_current_tab_data()
        items = []
        for enc, label in ENCODINGS.items():
            if not enc.startswith(("utf-16", "utf-32")):
                items.append((label, (enc, b"")))
            if enc in BOMS:
                items.append((label + " BOM", (enc, BOMS[enc])))
        text = raw_text(tab["text_edit"])
        for eol, label in [("\n", "LF"), ("\r\n", "CRLF"), ("\r", "CR")]:
            items.append((t("Нормализовать") + " · " + label + "    " + str(text.count("\n")), (None, eol)))
        picked = Picker(w, "Кодировка и переносы", items).pick()
        if not picked:
            return
        enc, value = picked
        changes = dict(encoding=enc, bom=value) if enc else dict(newline=value, normalize=True)
        before = encoded_text(tab, tab["encoding"], tab["bom"]) if not enc else None
        data = encoded_text({**tab, **changes}, enc or tab["encoding"], value if enc else tab["bom"])
        if not ask(
            w,
            (f"{len(before)} → " if before is not None else "")
            + f"{len(data)} B\n{data[:32].hex(' ')}\n"
            + t("Применить")
            + "?",
        ):
            return
        tab.update(changes, format_dirty=True)
        tab["text_edit"].document().setModified(True)
        w.refresh_tab(tab)

    def records(self, start=False):
        w = self.w
        items = []

        def add(path, label, kind, obj):
            stamp = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            items.append((stamp + "  ·  " + label, (kind, obj)))

        for p in w.recovery.pending():
            try:
                o = json.loads(p.read_text("utf8"))
                add(p, t("Восстановить") + "  ·  " + str(o.get("path") or o.get("name")), "snapshot", p)
            except (ValueError, AttributeError, RecursionError, OSError):
                add(p, t("Ошибка") + " " + p.name, "snapshot", p)
        for p in w.draft_dir.glob("*.txt"):
            if p not in [tab.get("draft") for tab in w.tab_data.values()] and not p.is_symlink():
                add(p, t("Черновики") + "  ·  " + p.name, "draft", p)
        for p in (w.config_dir / "journals").glob("*/operation.json"):
            try:
                obj = json.loads(p.read_text("utf8"))
                state = obj["state"]
                entries = obj["entries"]
                if state != "restored" and (not start or state != "complete") and entries:
                    add(
                        p,
                        t("Откат замены") + f"  ·  {state}  ·  {len(entries)}  ·  {entries[0][0]}",
                        "rollback",
                        p,
                    )
            except (ValueError, KeyError, TypeError, IndexError, RecursionError, OSError):
                continue
        for tab in w.tab_data.values():
            path = tab["file_path"] or tab.get("recovered_path")
            if path:
                p = Path(path)
                if (
                    (not start or tab.get("conflict"))
                    and p.is_file()
                    and p.stat().st_size <= LIMIT
                    and fingerprint(p.read_bytes()) != tab["digest"]
                ):
                    add(p, t("Сравнить") + "  ·  " + path, "merge", tab)
                elif not p.exists() and not start:
                    items.append((t("Сохранить копию") + " · " + path, ("copy", tab)))
        return sorted(items, key=lambda x: x[0], reverse=True)

    def recover(self):
        w = self.w
        items = self.records()
        if not items:
            return w.statusBar().showMessage(t("Нет аварийных копий"), 5000)
        picked = Picker(w, "Центр восстановления", items).pick()
        if not picked:
            return
        kind, obj = picked
        if kind == "snapshot":
            w.recovery.restore(obj)
        elif kind == "draft":
            w.new_tab(content=obj.read_text("utf8"))
            w.get_current_text_edit().document().setModified(True)
        elif kind == "rollback":
            paths = [e[0] for e in json.loads(obj.read_text("utf8"))["entries"]]
            if ask(w, t("Откат замены") + "?\n" + "\n".join(paths[:15]) + f"\nΣ {len(paths)}"):
                conflicts = rollback(obj, w.file_manager.opened)
                if not conflicts:
                    w.statusBar().showMessage(t("Откат замены") + " · OK", 5000)
                    return
                chosen = Picker(w, "Конфликты", [(s, s) for s in conflicts]).pick()
                if chosen:
                    target = Path(chosen)
                    if not target.is_file() or target.stat().st_size > LIMIT:
                        raise ValueError(chosen)
                    old = (obj.parent / f"{paths.index(chosen)}.bak").read_bytes()
                    w.new_tab(content=read_text(old)[0])
                    tab = w.get_current_tab_data()
                    tab["text_edit"].document().setModified(True)
                    tab["recovered_path"] = chosen
                    merge(w, tab)
        elif kind == "copy":
            w.file_manager.save_as_file(obj)
        else:
            merge(w, obj)
