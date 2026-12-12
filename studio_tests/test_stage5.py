import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest

from deltatext_studio.dialogs import FindDialog, GuideDialog
from deltatext_studio.editor import COMPLETIONS, CodeEditor
from deltatext_studio.window import StudioWindow
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class ProductivityTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.window = StudioWindow(settings_path=Path(self.folder.name).resolve() / "settings.json")
        self.window.set_project(self.folder.name)
        self.editor = self.window.current_editor()

    def tearDown(self):
        self.window.runner.shutdown()
        for editor in self.window.documents:
            editor.document().setModified(False)
        self.window.close()
        self.window.deleteLater()
        APP.processEvents()

    def test_find_replace_all_is_case_aware_and_undoable(self):
        self.editor.setPlainText("health Health healthbar health")
        dialog = FindDialog(self.window)
        dialog.search.setText("health")
        dialog.replacement.setText("stamina")
        dialog.whole_words.setChecked(True)
        self.assertEqual(dialog.replace_all(), 3)
        self.assertEqual(self.editor.toPlainText(), "stamina stamina healthbar stamina")
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), "health Health healthbar health")
        dialog.case_sensitive.setChecked(True)
        self.assertEqual(dialog.replace_all(), 2)

    def test_find_wrap_and_single_replace(self):
        self.editor.setPlainText("a b a")
        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.editor.setTextCursor(cursor)
        dialog = FindDialog(self.window)
        dialog.search.setText("a")
        dialog.replacement.setText("z")
        self.assertTrue(dialog.find())
        dialog.replace_one()
        self.assertEqual(self.editor.toPlainText(), "z b a")

    def test_completion_uses_supported_keywords_and_ignores_literals(self):
        self.assertNotIn("call", COMPLETIONS)
        self.assertIn("plet", COMPLETIONS)
        self.editor.setPlainText("pr")
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.editor.insert_completion("print")
        self.assertEqual(self.editor.toPlainText(), "print")
        for source in ("print text if set", "#! set print"):
            self.editor.setPlainText(source)
            self.editor.moveCursor(QTextCursor.MoveOperation.End)
            self.assertFalse(self.editor.code_context())

    def test_auto_indent_does_not_insert_padding_inside_text(self):
        self.editor.setPlainText("print text first\nif true.")
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClick(self.editor, Qt.Key.Key_Return)
        self.assertTrue(self.editor.toPlainText().endswith("if true.\n"))

    def test_font_size_and_settings_apply_and_persist(self):
        self.window.preferences.update(font_size=20, tab_width=2, word_wrap=True)
        self.window.apply_preferences()
        self.window.persist_preferences()
        self.assertEqual(self.editor.font().pointSize(), 20)
        loaded, _, _ = self.window.settings_store.load()
        self.assertEqual(loaded["font_size"], 20)
        self.assertEqual(self.editor.tab_width, 2)

    def test_error_navigation_preserves_newer_edits(self):
        self.editor.setPlainText("print 1.\nprint 1 divide 0.")
        self.window.run_current()
        wait_until(lambda: not self.window.runner.active)
        self.assertTrue(self.window.error_button.isEnabled())
        self.window.go_to_error()
        self.assertEqual(self.editor.textCursor().blockNumber(), 1)
        self.editor.insertPlainText("#! changed\n")
        changed = self.editor.toPlainText()
        self.window.go_to_error()
        self.assertIsNot(self.window.current_editor(), self.editor)
        self.assertEqual(self.editor.toPlainText(), changed)
        self.assertEqual(self.window.current_editor().toPlainText(), "print 1.\nprint 1 divide 0.")

    def test_guides_and_built_in_examples_are_real_content(self):
        for name in ("Beginner's guide", "Keyword reference", "Language specification"):
            dialog = GuideDialog(name)
            self.assertNotIn("Guide unavailable", dialog.browser.toPlainText())
            self.assertGreater(len(dialog.browser.toPlainText()), 1000)
            dialog.deleteLater()
        from deltatext_studio.dialogs import ROOT
        self.window.open_example(ROOT / "examples" / "hello.dt")
        example_editor = self.window.current_editor()
        self.assertIsNone(self.window.documents[example_editor].path)
        self.assertIn("Hello World", example_editor.toPlainText())

    def test_unicode_navigation_uses_character_columns(self):
        self.editor.setPlainText("print text 😀 hello end text.")
        self.editor.go_to_line(1, 14)
        self.assertIn("Col 14", self.window.position_label.text())
