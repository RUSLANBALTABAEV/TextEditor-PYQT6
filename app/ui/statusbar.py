from PyQt6.QtWidgets import QLabel
from app.utils.constants import ENCODINGS
from app.i18n import t


class StatusBarManager:
    def __init__(self, editor):
        self.editor = editor
        bar = editor.statusBar()
        bar.setSizeGripEnabled(False)
        self.location = QLabel()
        self.counts = QLabel()
        self.auto = QLabel()
        self.auto.setObjectName("auto")
        self.encoding = QLabel()
        bar.addWidget(self.location)
        bar.addWidget(self.counts, 1)
        bar.addPermanentWidget(self.auto)
        bar.addPermanentWidget(self.encoding)

    def fit(self, width):
        self.counts.setVisible(width >= 720)
        self.auto.setVisible(width >= 495)
        self.encoding.setVisible(width >= 335)

    def update_status(self):
        tab = self.editor.get_current_tab_data()
        if not tab:
            return
        edit = tab["text_edit"]
        cursor = edit.textCursor()
        self.location.setText(f"{t('Стр.')} {cursor.blockNumber()+1}    {t('Столб.')} {cursor.positionInBlock()+1}")
        stats = tab["counts"]
        self.counts.setText(f"{t('Строк')}  {edit.blockCount()}     {t('Слов')}  {stats[0]}     "
                            f"{t('Символов')}  {stats[1]}" if stats else "")
        label = ENCODINGS[tab["encoding"]] + (" BOM" if tab["bom"] else "")
        eol = {"\n": "LF", "\r\n": "CRLF", "\r": "CR"}[tab["newline"]]
        self.encoding.setText(f"{label}   ·   {eol}")
        self.auto.setText(f"{t('Автосохранение')}  {self.editor.auto_save_interval//60000} {t('мин')}"
                          if self.editor.auto_save_enabled else t("Автосохранение выкл."))
