import json

from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QInputDialog, QLineEdit, QPushButton

from app.features.patterns import folder_search
from app.i18n import t


def controls(d, layout):
    row = QHBoxLayout()
    d.exclude = QLineEdit()
    d.exclude.setPlaceholderText(t("Исключения") + " · *.bak;cache")
    d.exclude.textChanged.connect(d.reset)
    d.ignore = QCheckBox(".gitignore *")
    d.ignore.setToolTip(t("Маски из корня без отрицаний"))
    d.ignore.toggled.connect(d.reset)
    row.addWidget(d.exclude)
    row.addWidget(d.ignore)

    def preset(save):
        project = d.w.tools5.projects.current
        key = "queries/" + project.encode().hex() if project else "queries/global"
        try:
            items = json.loads(d.w.settings.value(key, "{}"))
            if not isinstance(items, dict):
                items = {}
        except (TypeError, ValueError):
            items = {}
        name, ok = QInputDialog.getItem(d, t("Запросы"), t("Имя"), list(items), 0, save)
        if not ok or not name:
            return
        edits = [d.mask, d.exclude, d.query, d.new]
        checks = [d.regexp, d.case, d.words, d.change, d.ignore]
        if save:
            items[name] = [x.text() for x in edits] + [x.isChecked() for x in checks]
            d.w.settings.setValue(key, json.dumps(items))
        else:
            v = items.get(name)
            if type(v) == list and len(v) == 9:
                for x, y in zip(edits, v):
                    x.setText(str(y))
                for x, y in zip(checks, v[4:]):
                    x.setChecked(y is True)

    for label, flag in (("Сохранить запрос", True), ("Запросы", False)):
        b = QPushButton(t(label))
        b.clicked.connect(lambda _, flag=flag: preset(flag))
        row.addWidget(b)
    b = QPushButton(t("Папки проекта"))
    b.clicked.connect(lambda: d.folder.setText("|".join(d.w.tools5.projects.dirs())))
    row.addWidget(b)
    layout.addLayout(row)


def search(roots, mask, options, new, stop, excludes, ignore, log=None):
    plans = {}
    skipped = count = total = 0
    for root in roots:
        group, n = folder_search(root, mask, options, new, stop, excludes, ignore, log)
        if stop.is_set():
            return [], 0
        skipped += n
        for plan in group:
            if plan.path in plans:
                continue
            plans[plan.path] = plan
            count += len(plan.rows)
            total += len(plan.output or b"")
            if count > 10000 or total > 64 * 1024**2:
                raise ValueError("10 000 / 64 MiB")
    return list(plans.values()), skipped
