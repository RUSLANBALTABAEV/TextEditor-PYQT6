"""Линейные значки панели. Отрисовка учитывает цвет активной темы."""
from PyQt6.QtGui import QIcon, QPixmap, QPainter
from PyQt6.QtCore import Qt
from PyQt6.QtSvg import QSvgRenderer

PATHS = {
    "reopen": "M4 11a8 8 0 1 1 1 6 M4 5v6h6 M12 8v5l4 2",
    "save_all": "M3 7v14h14 M7 3h11l3 3v11H7Z M11 3v5h6V3 M11 17v-5h6v5",
    "settings": "M10 3h4l1 3 3-1 2 3-2 3 3 2-2 4-3-1-2 2v3h-4v-3l-2-2-3 1-2-4 3-2-2-3 2-3 3 1Z M12 9a3 3 0 1 0 .01 0",
    "new": "M5 3h9l5 5v13H5Z M14 3v6h5 M8 14h8 M12 10v8",
    "open": "M3 17V5h7l2 3h8v3 M3 19l3-8h16l-3 8Z",
    "save": "M4 3h13l4 4v14H4Z M8 3v6h8V3 M8 21v-8h9v8",
    "undo": "M9 5 3 11l6 6 M4 11h10q6 0 6 7",
    "redo": "M15 5l6 6-6 6 M20 11H10q-6 0-6 7",
    "cut": "M5 3l15 17 M5 21 20 4 M4 2a3 3 0 1 0 .01 0 M4 16a3 3 0 1 0 .01 0",
    "copy": "M8 8h12v13H8Z M4 16V3h11",
    "paste": "M8 5H4v16h16V5h-4 M8 3h8v4H8Z M8 12h8 M8 16h5",
    "find": "M10 3a7 7 0 1 0 .01 0 M15 15l6 6",
    "replace": "M3 7h17l-4-4 M21 17H4l4 4 M20 7l-4 4 M4 17l4-4",
    "plus": "M4 12h16 M12 4v16",
    "minus": "M4 12h16",
    "print": "M6 8V3h12v5 M6 17H2V8h20v9h-4 M6 14h12v7H6Z M17 11h1",
    "tab": "M3 4h18v16H3Z M3 8h18 M9 14h6 M12 11v6",
    "close": "M6 6l12 12 M6 18 18 6",
}


def icon(key, color):
    path = PATHS[key]
    text = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.8" '
            'stroke-linejoin="round" stroke-linecap="round"/></svg>')
    renderer = QSvgRenderer(text.encode())
    bitmap = QPixmap(48, 48)
    bitmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(bitmap)
    renderer.render(painter)
    painter.end()
    bitmap.setDevicePixelRatio(2)
    return QIcon(bitmap)
