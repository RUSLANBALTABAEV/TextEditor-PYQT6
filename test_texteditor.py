# -*- coding: utf-8 -*-
"""Проверки TextEditor 3.4 на временных файлах.

Поместите этот файл рядом с main.py и каталогом app. В окружении проекта
выполните python -m pip install -r requirements.txt и python test_texteditor.py.
Ожидания описывают желаемое поведение. FAIL и ERROR указывают на расхождения.
Проверки не запускают сборку и не требуют pytest.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.qt_checks import prepare_qt_checks

prepare_qt_checks()
from PyQt6.QtCore import PYQT_VERSION_STR, QSettings, Qt, qVersion
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app.texteditor import TextEditorApp

Button = QMessageBox.StandardButton


class EditorChecks(unittest.TestCase):
    """Каждая проверка получает собственную сессию, настройки и документы."""

    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication(["TextEditorChecks"])
        cls.qt.setQuitOnLastWindowClosed(False)
        print(f"Python {sys.version.split()[0]}, PyQt {PYQT_VERSION_STR}, Qt {qVersion()}",
              flush=True)

    def override(self, mocker):
        value = mocker.start()
        self.addCleanup(mocker.stop)
        return value

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="editor-check-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.override(patch.object(Path, "home", return_value=self.root))
        self.override(patch("app.texteditor.QSettings", side_effect=lambda *args:
                            QSettings(str(self.root / "window.ini"), QSettings.Format.IniFormat)))
        self.ask = self.override(patch.object(QMessageBox, "question", return_value=Button.Cancel))
        self.error = self.override(patch.object(QMessageBox, "critical", return_value=Button.Ok))
        self.override(patch.object(QMessageBox, "information", return_value=Button.Ok))
        self.choose = self.override(patch.object(QFileDialog, "getSaveFileName", return_value=("", "")))
        self.w = self.window()
        self.tabs = self.w.tab_widget
        self.files = self.w.file_manager
        self.search = self.w.search_replace_widget

    def window(self):
        window = TextEditorApp()
        def dispose():
            window.autosave_manager.autosave_timer.stop()
            window.autosave_timer.stop()
            window.settings.sync()
            window.hide()
            window.deleteLater()
            from PyQt6.QtCore import QCoreApplication, QEvent
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.addCleanup(dispose)
        return window

    def open_sample(self, name="a.txt", content="Текст", encoding="utf-8"):
        target = self.root / name
        target.write_bytes(content.encode(encoding))
        self.files.open_file(str(target))
        self.assertFalse(self.error.called, "Ошибка открытия тестового документа")
        return target

    def try_exit(self):
        event = QCloseEvent()
        self.w.closeEvent(event)
        return event.isAccepted()

    def test_01_start(self):
        """01. Окно открывается с одной пустой вкладкой"""
        self.w.show()
        self.qt.processEvents()
        self.assertTrue(self.w.isVisible())
        self.assertEqual(self.tabs.count(), 1)
        self.assertEqual(self.tabs.currentWidget().toPlainText(), "")

    def test_02_utf8(self):
        """02. Сохранение текста UTF-8 с кириллицей и эмодзи"""
        path = self.open_sample()
        self.tabs.currentWidget().setPlainText("Ташкент 📝")
        self.files.save_file()
        self.assertEqual(path.read_bytes(), "Ташкент 📝".encode())
        self.assertFalse(self.w.get_current_tab_data()["modified"])

    def test_03_save_as(self):
        """03. Сохранение нового файла и смена имени вкладки"""
        path = self.root / "новый.txt"
        self.choose.return_value = (str(path), "")
        self.tabs.currentWidget().setPlainText("черновик")
        self.files.save_as_file()
        self.assertEqual(path.read_text(encoding="utf-8"), "черновик")
        self.assertEqual(self.tabs.tabText(0), path.name)

    def test_04_cancel_question(self):
        """04. Отмена в первом вопросе о сохранении оставляет вкладку"""
        self.w.new_tab()
        self.tabs.currentWidget().setPlainText("черновик")
        self.w.close_tab(1)
        self.assertEqual(self.tabs.count(), 2)

    def test_05_background(self):
        """05. Кнопка «Да» сохраняет именно закрываемую фоновую вкладку"""
        a = self.open_sample("a.txt", "A")
        b = self.open_sample("b.txt", "B")
        self.tabs.setCurrentIndex(1)
        self.tabs.currentWidget().setPlainText("A2")
        self.tabs.setCurrentIndex(2)
        self.tabs.currentWidget().setPlainText("B2")
        self.ask.return_value = Button.Yes
        self.w.close_tab(1)
        self.assertEqual((a.read_text(), b.read_text()), ("A2", "B"))

    def test_06_index(self):
        """06. После закрытия средней вкладки должно работать сохранение соседней"""
        self.w.new_tab()
        path = self.open_sample("b.txt", "B")
        self.w.close_tab(1)
        self.tabs.currentWidget().setPlainText("B2")
        self.files.save_file()
        self.assertEqual(path.read_text(), "B2")

    def test_07_cancel_save_as(self):
        """07. Отмена выбора имени файла должна прерывать закрытие вкладки"""
        self.w.new_tab()
        self.tabs.currentWidget().setPlainText("черновик")
        self.ask.return_value = Button.Yes
        self.w.close_tab(1)
        self.assertEqual(self.tabs.count(), 2)

    def test_08_failed_write(self):
        """08. При ошибке записи окно должно оставаться открытым"""
        path = self.open_sample()
        self.tabs.currentWidget().setPlainText("не записано")
        # Имитируем недоступный путь только внутри временного каталога.
        path.unlink()
        path.mkdir()
        self.ask.return_value = Button.Yes
        accepted = self.try_exit()
        self.assertTrue(self.error.called)
        self.assertFalse(accepted)

    def test_09_empty(self):
        """09. Удаление всего текста из существующего файла требует подтверждения"""
        self.open_sample()
        self.tabs.currentWidget().clear()
        self.w.close_tab(1)
        self.assertTrue(self.ask.called)

    def test_10_loading(self):
        """10. Открытие документа не должно помечать предыдущую вкладку изменённой"""
        self.open_sample()
        self.assertFalse(self.w.get_tab_data(0)["modified"])

    def test_11_discard(self):
        """11. Отвергнутые при выходе правки не должны возвращаться"""
        self.open_sample("a.txt", "A")
        self.tabs.currentWidget().setPlainText("REJECTED")
        self.ask.return_value = Button.No
        self.assertTrue(self.try_exit())
        restored = self.window().tab_widget
        texts = [restored.widget(i).toPlainText() for i in range(restored.count())]
        self.assertNotIn("REJECTED", texts)

    def test_12_disk_changes(self):
        """12. Возобновление сессии не должно подменять актуальную версию файла"""
        path = self.open_sample("a.txt", "A")
        self.w.session_manager.save_session()
        path.write_text("NEW", encoding="utf-8")
        restored = self.window()
        restored.file_manager.save_file()
        self.assertEqual(path.read_text(), "NEW")

    def test_13_autosave_after_restart(self):
        """13. При восстановлении включённого автосохранения таймер должен работать"""
        self.w.autosave_manager.toggle_autosave()
        self.assertTrue(self.w.autosave_manager.autosave_timer.isActive())
        self.w.session_manager.save_session()
        restored = self.window()
        self.assertTrue(restored.auto_save_enabled)
        self.assertTrue(restored.autosave_manager.autosave_timer.isActive())

    def test_14_cp1251(self):
        """14. Обычное сохранение сохраняет исходную кодировку Windows-1251"""
        path = self.open_sample(content="Привет", encoding="cp1251")
        self.assertEqual(self.tabs.currentWidget().toPlainText(), "Привет")
        self.files.save_file()
        self.assertEqual(path.read_bytes(), "Привет".encode("cp1251"))

    def test_15_backup(self):
        """15. Резервная копия должна позволять вернуть прежнюю версию файла"""
        path = self.open_sample(content="OLD")
        self.tabs.currentWidget().setPlainText("NEW")
        self.w.auto_save_enabled = True
        self.w.autosave_manager.autosave()
        self.assertEqual(path.read_text(), "NEW")
        copies = [p.read_bytes() for p in self.w.backup_dir.glob("*.bak")]
        self.assertIn(b"OLD", copies)

    def test_16_forward(self):
        """16. Поиск вперёд выделяет вхождение"""
        self.tabs.currentWidget().setPlainText("дом сад")
        self.search.find_input.setText("сад")
        self.search.find_next()
        self.assertEqual(self.tabs.currentWidget().textCursor().selectedText(), "сад")

    def test_17_backward(self):
        """17. Поиск назад выделяет вхождение"""
        self.tabs.currentWidget().insertPlainText("дом сад")
        self.search.find_input.setText("дом")
        self.search.find_previous()
        self.assertEqual(self.tabs.currentWidget().textCursor().selectedText(), "дом")

    def test_18_whole_words(self):
        """18. Замена всех целых слов без учёта регистра"""
        edit = self.tabs.currentWidget()
        edit.setPlainText("Кот кот котёнок")
        self.search.whole_words.setChecked(True)
        self.search.case_sensitive.setChecked(False)
        self.search.find_input.setText("кот")
        self.search.replace_input.setText("пёс")
        self.search.replace_all()
        self.assertEqual(edit.toPlainText(), "пёс пёс котёнок")

    def test_19_undo(self):
        """19. Одно действие «Отменить» должно отменять массовую замену"""
        edit = self.tabs.currentWidget()
        edit.insertPlainText("abc abc")
        self.search.find_input.setText("abc")
        self.search.replace_input.setText("xyz")
        self.search.replace_all()
        self.assertEqual(edit.toPlainText(), "xyz xyz")
        self.w.editor_commands.undo()
        self.assertEqual(edit.toPlainText(), "abc abc")

    def test_20_wrap(self):
        """20. Переключатель переноса строк меняет режим без исключения"""
        edit = self.tabs.currentWidget()
        previous = (edit.lineWrapMode(), edit.wordWrapMode())
        self.w.editor_commands.toggle_word_wrap()
        self.assertNotEqual((edit.lineWrapMode(), edit.wordWrapMode()), previous)

    def test_21_autosave(self):
        """21. Включение автосохранения и запись именованного документа"""
        path = self.open_sample(content="OLD")
        self.tabs.currentWidget().setPlainText("NEW")
        self.w.autosave_manager.toggle_autosave()
        self.assertTrue(self.w.autosave_manager.autosave_timer.isActive())
        self.w.autosave_manager.autosave()
        self.assertEqual(path.read_text(), "NEW")

    def test_22_undo_redo(self):
        """22. Отмена и повтор обычного ввода"""
        edit = self.tabs.currentWidget()
        edit.insertPlainText("текст")
        self.w.editor_commands.undo()
        self.assertEqual(edit.toPlainText(), "")
        self.w.editor_commands.redo()
        self.assertEqual(edit.toPlainText(), "текст")


    def test_23_ctrl_s(self):
        """23. Ctrl+S записывает изменённый текст при фокусе в редакторе"""
        path = self.open_sample(content="OLD")
        self.w.show()
        self.w.activateWindow()
        edit = self.tabs.currentWidget()
        edit.setPlainText("NEW")
        edit.setFocus()
        self.qt.processEvents()
        if not self.w.isActiveWindow():
            QTest.qWaitForWindowActive(self.w, 2500)
        self.assertTrue(self.w.isActiveWindow() and edit.hasFocus(), "Нет фокуса")
        QTest.keyClick(edit, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        self.qt.processEvents()
        self.assertEqual(path.read_text(), "NEW")

    def test_24_two_backups(self):
        """24. Разные файлы с одинаковым именем требуют отдельных копий"""
        for name in ("first", "second"):
            (self.root / name).mkdir()
            self.open_sample(name + "/file.txt", name)
            self.tabs.currentWidget().setPlainText(name + "-edited")
        self.w.auto_save_enabled = True
        with patch("app.features.autosave.time.time", return_value=1800000000):
            self.w.autosave_manager.autosave()
        copies = list(self.w.backup_dir.rglob("*.bak"))
        self.assertGreaterEqual(len(copies), 2)

    def test_25_restore_theme(self):
        """25. После перезапуска выбранная тема применяется к окну"""
        self.w.theme_manager.change_theme("dark")
        self.w.session_manager.save_session()
        restored = self.window()
        self.assertEqual(restored.theme, "dark")
        self.assertEqual(restored.styleSheet(), self.w.styleSheet())

if __name__ == "__main__":
    unittest.main(verbosity=2)
