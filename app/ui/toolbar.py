from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QLabel, QWidget, QSizePolicy
from app.v5.editions import NAMES
from app.utils.constants import APP_TITLE
from app.utils.icon_manager import icon


class ToolbarManager:
    def __init__(self, editor):
        self.editor = editor

    def create_toolbar(self):
        bar = self.editor.addToolBar("Инструменты")
        self.toolbar = bar
        bar.setObjectName("MainToolbar")
        bar.setMovable(False)
        bar.setIconSize(QSize(20, 20))
        brand = QLabel(APP_TITLE + "  ·  " + NAMES[self.editor.tier])
        brand.setObjectName("brand")
        bar.addWidget(brand)
        for group in (
            "new open save save_all",
            "undo redo",
            "cut copy paste",
            "find replace",
            "minus plus",
            "print",
        ):
            bar.addSeparator()
            for key in group.split():
                bar.addAction(self.editor.menu_manager.actions[key])
        stretch = QWidget()
        stretch.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        bar.addWidget(stretch)
        bar.addAction(self.editor.menu_manager.actions["tab"])
        bar.addSeparator()
        bar.addAction(self.editor.menu_manager.actions["settings"])

    def refresh_icons(self, colors):
        for key, action in self.editor.menu_manager.actions.items():
            action.setIcon(icon(key, colors["accent" if key in ("save", "tab") else "ink"]))
