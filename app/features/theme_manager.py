"""Палитра для всего окна и всех вкладок."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

_KEYS = "paper panel ink subtle border accent row selection".split()
THEMES = {key: dict(zip(_KEYS, palette.split())) for key, palette in {
    "light": "#ffffff #f1f5f8 #183143 #5b7083 #dbe3eb #006c68 #f1f8f7 #a5e1db",
    "dark": "#16212e #101924 #e4edf6 #879cb5 #2a3b4c #6bd6c5 #203243 #275a68",
    "blue": "#f5f9ff #e4edfb #192e50 #526789 #cbd9ed #245ac1 #e7f0ff #b1ccff",
    "monokai": "#272822 #1e1f1b #f8f8f2 #a0a291 #434537 #a6e22e #36372d #545842",
}.items()}


def theme_palette(p):
    """Переопределяем также неактивные и скрытые элементы диалогов Qt."""
    palette = QPalette()
    r, g = QPalette.ColorRole, QPalette.ColorGroup
    roles = {
        r.Window: "panel", r.WindowText: "ink", r.Text: "ink", r.Base: "paper",
        r.AlternateBase: "row", r.Button: "paper", r.ButtonText: "ink",
        r.ToolTipBase: "paper", r.ToolTipText: "ink", r.PlaceholderText: "subtle",
        r.Highlight: "accent", r.HighlightedText: "paper", r.BrightText: "ink",
        r.Light: "paper", r.Midlight: "row", r.Mid: "subtle", r.Dark: "subtle",
        r.Shadow: "ink", r.Link: "accent", r.LinkVisited: "accent",
    }
    if hasattr(r, "Accent"):
        roles[r.Accent] = "accent"
    for role, key in roles.items():
        palette.setColor(g.All, role, QColor(p[key]))
    for role in (r.Text, r.WindowText, r.ButtonText):
        palette.setColor(g.Disabled, role, QColor(p["subtle"]))
    return palette


class ThemeManager:
    def __init__(self, editor):
        self.editor = editor

    def change_theme(self, name):
        if name in THEMES or name == "system":
            self.editor.theme = name
            self.apply_theme()

    def get_theme_colors(self):
        name = self.editor.theme
        if name == "system":
            dark = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
            name = "dark" if dark else "light"
        return THEMES[name]

    def apply_theme(self):
        w = self.editor
        p = self.get_theme_colors()
        # Удаляем предыдущую таблицу перед сменой палитры. Qt при снятии
        # старых правил восстанавливает прежние роли цветов главного окна.
        if w.styleSheet():
            w.setStyleSheet("")
        palette = theme_palette(p)
        QApplication.instance().setPalette(palette)
        w.setPalette(palette)
        w.setStyleSheet("""
        QMainWindow, QMenuBar, QMenu, QToolBar, QTabBar, QStatusBar, QWidget#search {{
            background: {panel}; color: {ink};
        }}
        QLabel, QCheckBox {{ color: {ink}; }}
        QMenuBar, QMenu, QWidget#search QLabel, QPushButton, QCheckBox, QWidget#search QLineEdit, QTabBar {{ font-size: 13px; }}
        QMenuBar {{ padding: 3px 8px; }}
        QMenuBar::item {{ padding: 5px 9px; border-radius: 4px; }}
        QMenuBar::item:selected, QMenu::item:selected, QToolButton:hover, QPushButton:hover {{
            background: {selection}; color: {ink};
        }}
        QMenu {{ border: 1px solid {border}; border-radius: 9px; padding: 5px; }}
        QMenu::item {{ padding: 5px 26px; border-radius: 5px; }}
        QMenu::separator {{ height: 1px; background: {border}; margin: 4px; }}
        QToolBar {{ padding: 6px 10px; spacing: 3px; border: none; background: {paper};
                   border-top: 1px solid {border}; border-bottom: 1px solid {border}; }}
        QToolBar::separator {{ background: {border}; width: 1px; margin: 6px 7px; }}
        QToolButton {{ border: none; border-radius: 7px; padding: 6px; }}
        QToolButton:pressed {{ background: {border}; }}
        QLabel#brand {{ color: {accent}; padding: 0 9px 0 5px; font-weight: bold; font-size: 16px; }}
        QTabWidget::pane {{ border: 0; border-top: 1px solid {border}; background: {paper}; }}
        QTabBar::tab {{ padding: 8px 14px; margin: 5px 1px 0 2px; color: {subtle};
                         border-top-left-radius: 8px; border-top-right-radius: 8px;
                         border-bottom: 2px solid transparent; min-width: 74px; }}
        QTabBar::tab:selected {{ background: {paper}; border-bottom: 2px solid {accent}; color: {accent}; }}
        QTabBar::tab:!selected:hover {{ background: {row}; }}
        QPlainTextEdit, QLineEdit {{ background: {paper}; color: {ink}; selection-background-color: {selection};
                                    selection-color: {ink}; border: none; }}
        QLineEdit, QPushButton {{ border-radius: 5px; padding: 6px 10px; border: 1px solid {border}; }}
        QLineEdit:focus {{ border-color: {accent}; }}
        QPushButton {{ background: {paper}; color: {ink}; }}
        QPushButton#primary {{ background: {accent}; color: {paper}; border-color: {accent}; }}
        QWidget#search, QStatusBar {{ border-top: 1px solid {border}; }}
        QStatusBar::item {{ border: none; }}
        QStatusBar QLabel {{ padding: 6px 14px; font-size: 12px; }}
        QLabel#auto {{ color: {accent}; }}
        QDockWidget {{ color: {ink}; border: none; }}
        QDockWidget::title {{ background: {panel}; color: {accent}; padding: 8px; }}
        QDockWidget QTextBrowser, QTreeView, QTableView {{ background: {paper}; color: {ink};
            border: 1px solid {border}; selection-background-color: {selection}; selection-color: {ink}; }}
        QDockWidget QTreeView::item {{ min-height: 24px; padding: 0 3px; }}
        QDockWidget QTreeView::item:hover {{ background: {row}; }}
        QDockWidget QTextBrowser {{ padding: 12px; }}
        QHeaderView::section {{ background: {panel}; color: {ink}; padding: 5px; border: 1px solid {border}; }}
        QSplitter::handle {{ background: {border}; width: 3px; height: 3px; }}
        QDialog, QMessageBox, QInputDialog, QFontDialog {{ background: {panel}; color: {ink}; }}
        QCheckBox::indicator:unchecked {{ background: {paper}; border: 1px solid {subtle};
                                        width: 12px; height: 12px; border-radius: 2px; }}
        QCheckBox::indicator:unchecked:hover {{ border-color: {accent}; }}
        QDialog QLabel {{ color: {ink}; background: transparent; }}
        QLabel#dialogHeading {{ color: {accent}; font-size: 21px; font-weight: bold; }}
        QDialog QGroupBox {{ color: {ink}; background: {panel}; border: 1px solid {border};
                              border-radius: 6px; margin-top: 10px; padding: 11px 9px 8px; }}
        QDialog QGroupBox::title {{ subcontrol-origin: margin; left: 9px; padding: 0 4px;
                                      color: {ink}; background: {panel}; }}
        QDialog QAbstractItemView, QDialog QComboBox,
        QDialog QTextBrowser, QDialog QTextEdit {{
            color: {ink}; background: {paper}; alternate-background-color: {row};
            selection-background-color: {accent}; selection-color: {paper};
            border: 1px solid {border}; border-radius: 5px;
        }}
        QDialog QAbstractItemView::item {{ padding: 3px 4px; }}
        QDialog QAbstractItemView::item:hover {{ background: {selection}; color: {ink}; }}
        QDialog QAbstractItemView::item:selected {{ background: {accent}; color: {paper}; }}
        QDialog QLineEdit, QDialog QComboBox {{
            padding: 5px; min-height: 18px; color: {ink}; background: {paper};
            selection-background-color: {accent}; selection-color: {paper};
        }}
        QDialog QAbstractSpinBox QLineEdit {{ border: 0; padding: 0; min-height: 0; }}
        QDialog QComboBox:focus, QDialog QAbstractItemView:focus,
        QDialog QLineEdit:focus, QPushButton:focus {{ border-color: {accent}; }}
        QDialog QPushButton {{ min-width: 62px; }}
        QDialog QTabWidget::pane {{ border: 1px solid {border}; border-radius: 7px; background: {paper}; }}
        QToolButton#tabClose {{ background: transparent; color: {subtle}; padding: 0px;
                               font-size: 17px; border-radius: 5px; }}
        QToolButton#tabClose:hover {{ background: {selection}; color: {ink}; }}
        QDialog QTabBar::tab {{ min-width: 0px; padding: 9px 12px; }}
        QScrollBar:vertical {{ width: 13px; background: {paper}; }}
        QScrollBar::handle:vertical {{ background: {border}; margin: 2px 3px; min-height: 24px; border-radius: 3px; }}
        QScrollBar::handle:vertical:hover {{ background: {subtle}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QDialog QPushButton:disabled {{ color: {subtle}; }}
        QToolTip {{ background: {paper}; color: {ink}; border: 1px solid {border}; padding: 4px; }}
        """.format(**p))
        for edit in w.tab_data:
            edit.colors = p
            if getattr(edit, "syntax", None):
                edit.syntax.rehighlight()
            edit.highlight()
        w.menu_manager.themes[w.theme].setChecked(True)
        w.toolbar_manager.refresh_icons(p)
        if w.space.second is not None:
            w.space.second.colors = p
            w.space.second.highlight()
