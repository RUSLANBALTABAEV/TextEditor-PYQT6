from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QCheckBox,
    QTreeWidget,
    QTreeWidgetItem,
    QFileDialog,
    QLabel,
    QMessageBox,
    QAbstractItemView,
)
from PyQt6.QtCore import Qt
from app.i18n import t
from app.features.patterns import folder_search, apply_files
from app.features.coding import u16
from app.core.storage import raw_text, same_path
from app.features.autosave import AutoSaveManager
from app.ui.jobs import Job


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
        root = Path(self.folder.text())
        options = (self.query.text(), self.regexp.isChecked(), self.case.isChecked(), self.words.isChecked())
        if not root.is_dir() or not options[0] or not self.folder.text():
            self.status.setText(t("Выберите папку и укажите запрос."))
            return
        new = self.new.text() if self.change.isChecked() else None
        mask = self.mask.text()
        self.status.setText(t("Поиск…"))
        self.job.start(
            lambda stop: folder_search(root, mask, options, new, stop), self.show_result, self.status.setText
        )

    def show_result(self, result):
        self.plans, skipped = result
        self.table.setUpdatesEnabled(False)
        for plan in self.plans:
            for line, pos, before, after in plan.rows:
                item = QTreeWidgetItem(
                    [str(plan.path.relative_to(self.folder.text())), str(line), before, after or ""]
                )
                item.setData(0, Qt.ItemDataRole.UserRole, (str(plan.path), pos))
                self.table.addTopLevelItem(item)
        self.table.setUpdatesEnabled(True)
        self.status.setText(
            f"{t('Совпадений')}  {self.table.topLevelItemCount()}    {t('Пропущено')}  {skipped}"
        )
        self.commit.setEnabled(bool(self.plans) and self.change.isChecked())

    def open_hit(self, item, column):
        path, pos = item.data(0, Qt.ItemDataRole.UserRole)
        if self.w.file_manager.open_file(path):
            edit = self.w.get_current_text_edit()
            self.w.set_position(edit, u16(raw_text(edit)[:pos]))
            self.accept()

    def apply(self):
        b = QMessageBox.StandardButton
        if (
            not self.plans
            or QMessageBox.question(
                self,
                t("Заменить все"),
                t("Записать изменения на диск? Файлов — {}", len(self.plans)),
                b.Yes | b.No,
                b.No,
            )
            != b.Yes
        ):
            return
        # No interaction with editor documents from a worker thread.
        opened = [t["file_path"] for t in self.w.tab_data.values() if t["file_path"]]
        folder = self.w.backup_dir
        plans = list(self.plans)

        def task(stop):
            def backup(path, data):
                AutoSaveManager.backup_to(folder, path, data)

            return apply_files(plans, backup, lambda p: any(same_path(o, p) for o in opened))

        def finish(message):
            self.writing = False
            self.setEnabled(True)
            self.reset()
            self.status.setText(message)

        self.writing = True
        self.setEnabled(False)
        self.status.setText(t("Сохранение") + "…")
        self.job.start(task, lambda n: finish(f"{t('Сохранено')}  {n}"), finish)
