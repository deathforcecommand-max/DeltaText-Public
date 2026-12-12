import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_CONFIG = tempfile.TemporaryDirectory()
os.environ.setdefault("DELTATEXT_STUDIO_SETTINGS", os.path.join(_CONFIG.name, "preferences.json"))

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from deltatext_studio.editor import CodeEditor
from deltatext_studio.window import StudioWindow


APP = QApplication.instance() or QApplication([])


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.editor = CodeEditor()

    def tearDown(self):
        self.editor.deleteLater()
        APP.processEvents()

    def test_edit_undo_redo(self):
        QTest.keyClicks(self.editor, "print 1.")
        self.assertEqual(self.editor.toPlainText(), "print 1.")
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), "")
        self.editor.redo()
        self.assertEqual(self.editor.toPlainText(), "print 1.")

    def test_line_numbers_and_navigation(self):
        self.editor.setPlainText("print 1.\nprint 2.\nprint 3.")
        self.assertEqual(self.editor.blockCount(), 3)
        self.editor.go_to_line(3, 4)
        self.assertEqual(self.editor.textCursor().blockNumber(), 2)
        self.assertEqual(self.editor.textCursor().positionInBlock(), 3)

    def test_auto_indent_and_dedent(self):
        QTest.keyClicks(self.editor, "if true.")
        QTest.keyClick(self.editor, Qt.Key.Key_Return)
        self.assertEqual(self.editor.toPlainText(), "if true.\n    ")
        QTest.keyClick(self.editor, Qt.Key.Key_Backtab)
        self.assertEqual(self.editor.toPlainText(), "if true.\n")

    def test_selection_indentation_is_one_undo_step(self):
        self.editor.setPlainText("a\nb")
        self.editor.selectAll()
        self.editor.indent_selection()
        self.assertEqual(self.editor.toPlainText(), "    a\n    b")
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), "a\nb")

    def test_window_layout_and_multiple_editors(self):
        window = StudioWindow()
        window.show()
        APP.processEvents()
        self.assertEqual(window.tabs.count(), 1)
        window.new_action.trigger()
        self.assertEqual(window.tabs.count(), 2)
        self.assertIsNotNone(window.current_editor())
        window.close()
        window.deleteLater()
