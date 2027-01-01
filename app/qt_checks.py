"""Настройка только тестовых процессов. Вызывается до создания QApplication."""
import os
import sys


def prepare_qt_checks():
    # Qt 6.7 под Windows в режиме offscreen ищет шрифты в Qt6/lib/fonts,
    # а плагин windows получает их у самой операционной системы.
    os.environ["QT_QPA_PLATFORM"] = "windows" if sys.platform == "win32" else "offscreen"
