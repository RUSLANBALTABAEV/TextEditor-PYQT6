from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from app.core.storage import raw_text, same_path
from app.features.autosave import AutoSaveManager
from app.features.coding import u16
from app.i18n import t
from app.ui.jobs import Job
from app.v5.common import show_text
from app.v5.journal import choose, commit
from app.v5.search import controls, search


class FolderSearch(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.setWindowTitle(t("Поиск в папке…"))
        self.resize(890, 540)
        self.writing = False
        self.plans = []
        self.job = Job(self)
        self.finished.connect(self.job.cancel)
        layout = QVBoxLayout(self)
        root = w.space.root or (
            Path(w.get_current_tab_data()["file_path"]).parent
            if w.get_current_tab_data()["file_path"]
            else Path.home()
        )
        self.folder = QLineEdit(str(root))
        self.mask = QLineEdit("*.txt;*.md;*.log;*.json;*.py;*.csv;*.html;*.ini")
        self.query = QLineEdit(w.search_replace_widget.find_input.text())
        self.query.setPlaceholderText(t("Текст для поиска"))
        self.change = QCheckBox(t("Заменить"))
        self.new = QLineEdit()
        self.new.setPlaceholderText(t("Новый текст"))
        self.new.setEnabled(False)
        self.change.toggled.connect(self.new.setEnabled)
        self.regexp = QCheckBox("Regex")
        self.case = QCheckBox(t("Учитывать регистр"))
        self.words = QCheckBox(t("Целые слова"))
        pick = QPushButton("…")
        pick.clicked.connect(self.pick)
        self.go = QPushButton(t("Найти"))
        self.go.setDefault(True)
        self.go.clicked.connect(self.run)
        self.commit = QPushButton(t("Применить"))
        self.commit.setObjectName("primary")
        self.commit.setEnabled(False)
        self.commit.clicked.connect(self.apply)
        cancel = QPushButton(t("Отмена"))
        cancel.clicked.connect(self.reset)
        for widgets in (
            (self.folder, pick, self.mask),
            (self.query, self.change, self.new),
            (self.regexp, self.case, self.words, self.go, cancel, self.commit),
        ):
            row = QHBoxLayout()
            for widget in widgets:
                row.addWidget(widget)
                if isinstance(widget, QLineEdit):
                    widget.textChanged.connect(self.reset)
                elif isinstance(widget, QCheckBox):
                    widget.toggled.connect(self.reset)
            layout.addLayout(row)
        self.advanced = w.tier != "open"
        if self.advanced:
            controls(self, layout)
            self.folder.setToolTip(t("Папки через ") + " |")
        self.table = QTreeWidget()
        self.table.setHeaderLabels([t("Файл"), t("Строка"), t("До"), t("После")])
        self.table.setRootIsDecorated(False)
        self.table.setColumnWidth(0, 235)
        self.table.setColumnWidth(1, 65)
        self.table.setColumnWidth(2, 275)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.itemDoubleClicked.connect(self.open_hit)
        layout.addWidget(self.table)
        self.status = QLabel(t("Двойной щелчок открывает совпадение."))
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.log = []
        actions = QHBoxLayout()
        detail = QPushButton(t("Диагностика"))
        detail.clicked.connect(lambda: show_text(self, t("Диагностика"), "\n".join(self.log)))
        actions.addWidget(detail)
        if self.advanced:
            file_button = QPushButton(t("Файл") + "   ☑ / ☐")
            file_button.clicked.connect(self.check_file)
            self.table.itemChanged.connect(self.recount)
            actions.addWidget(file_button)
        layout.addLayout(actions)
        self.abort = QPushButton(t("Отмена"))
        self.abort.hide()
        layout.addWidget(self.abort)
        self.abort.clicked.connect(lambda: self.job.stop.set())

    def check_file(self):
        item = self.table.currentItem()
        if not item:
            return
        data = item.data(0, Qt.ItemDataRole.UserRole)
        state = (
            Qt.CheckState.Unchecked
            if item.checkState(0) == Qt.CheckState.Checked
            else Qt.CheckState.Checked
        )
        self.table.blockSignals(True)
        for i in range(self.table.topLevelItemCount()):
            other = self.table.topLevelItem(i)
            if other.data(0, Qt.ItemDataRole.UserRole)[0] == data[0]:
                other.setCheckState(0, state)
        self.table.blockSignals(False)
        self.recount()

    def recount(self):
        if not self.change.isChecked():
            return
        count = sum(
            self.table.topLevelItem(i).checkState(0) == Qt.CheckState.Checked
            for i in range(self.table.topLevelItemCount())
        )
        self.status.setText(t("Совпадений") + f"  {count} / {self.table.topLevelItemCount()}")
        self.commit.setEnabled(count > 0)

    def reject(self):
        if not self.writing:
            super().reject()

    def pick(self):
        name = QFileDialog.getExistingDirectory(self, t("Папка"), self.folder.text())
        if name:
            self.folder.setText(name)

    def reset(self):
        self.job.cancel()
        self.commit.setEnabled(False)
        self.table.clear()
        self.plans = []
        self.status.clear()

    def run(self):
        self.reset()
        roots = [Path(x.strip()).resolve() for x in self.folder.text().split("|") if x.strip()]
        options = (
            self.query.text(),
            self.regexp.isChecked(),
            self.case.isChecked(),
            self.words.isChecked(),
        )
        if not roots or any(not r.is_dir() for r in roots) or not options[0] or not self.folder.text():
            self.status.setText(t("Выберите папку и укажите запрос."))
            return
        new = self.new.text() if self.change.isChecked() else None
        mask = self.mask.text()
        self.status.setText(t("Поиск…"))
        excludes, ignore = (self.exclude.text(), self.ignore.isChecked()) if self.advanced else ("", False)
        log = self.log = []
        self.job.start(
            lambda stop: search(roots, mask, options, new, stop, excludes, ignore, log),
            self.show_result,
            self.status.setText,
        )

    def show_result(self, result):
        self.plans, skipped = result
        self.table.blockSignals(True)
        self.table.setUpdatesEnabled(False)
        for plan in self.plans:
            for line, pos, before, after in plan.rows:
                item = QTreeWidgetItem(
                    [
                        str(plan.path)
                        if "|" in self.folder.text()
                        else str(plan.path.relative_to(Path(self.folder.text().strip()).resolve())),
                        str(line),
                        before,
                        after or "",
                    ]
                )
                item.setData(0, Qt.ItemDataRole.UserRole, (str(plan.path), pos))
                if self.advanced and after is not None:
                    item.setCheckState(0, Qt.CheckState.Checked)
                self.table.addTopLevelItem(item)
        self.table.blockSignals(False)
        self.table.setUpdatesEnabled(True)
        self.status.setText(
            f"{t('Совпадений')}  {self.table.topLevelItemCount()}    {t('Пропущено')}  {skipped}"
        )
        self.commit.setEnabled(bool(self.plans) and self.change.isChecked())

    def open_hit(self, item, column):
        if self.writing:
            return
        path, pos = item.data(0, Qt.ItemDataRole.UserRole)
        if self.w.file_manager.open_file(path):
            edit = self.w.get_current_text_edit()
            self.w.set_position(edit, u16(raw_text(edit)[:pos]))
            self.accept()

    def apply(self):
        selection = []
        n = 0
        for plan in self.plans:
            rows = [
                j
                for j in range(len(plan.rows))
                if not self.advanced
                or self.table.topLevelItem(n + j).checkState(0) == Qt.CheckState.Checked
            ]
            n += len(plan.rows)
            if rows:
                selection.append((plan, rows))
        b = QMessageBox.StandardButton
        if (
            not selection
            or QMessageBox.question(
                self,
                t("Заменить все"),
                t("Записать изменения на диск? Файлов — {}", len(selection)),
                b.Yes | b.No,
                b.No,
            )
            != b.Yes
        ):
            return
        # No interaction with editor documents from a worker thread.
        opened = [t["file_path"] for t in self.w.tab_data.values() if t["file_path"]]
        folder = self.w.backup_dir
        history = self.w.config_dir / "journals"

        def task(stop):
            def backup(path, data):
                AutoSaveManager.backup_to(folder, path, data)

            plans = [choose(p, i) for p, i in selection]
            return commit(history, plans, backup, lambda p: any(same_path(o, p) for o in opened), stop=stop)

        def finish(message):
            self.writing = False
            self.abort.hide()
            for widget in self.busy_widgets:
                widget.setEnabled(True)
            self.reset()
            self.status.setText(message)

        self.writing = True
        self.busy_widgets = [
            x
            for cls in (QCheckBox, QLineEdit, QPushButton, QTreeWidget)
            for x in self.findChildren(cls)
            if x != self.abort and x.isEnabled()
        ]
        for widget in self.busy_widgets:
            widget.setEnabled(False)
        self.abort.show()
        self.status.setText(t("Сохранение") + "…")
        self.job.start(task, lambda n: finish(f"{t('Сохранено')}  {n}"), finish)
