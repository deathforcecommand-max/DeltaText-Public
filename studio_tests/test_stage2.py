import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QMessageBox

from deltatext_studio.documents import DocumentError, ExternalChange, SourceDocument
from deltatext_studio.window import StudioWindow
from studio_tests.test_stage1 import APP


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name).resolve() / "program.dt"

    def test_load_save_preserves_bom_and_mixed_literal_newlines(self):
        data = b"\xef\xbb\xbfprint text first\r\nsecond\nthird end text.\r\n"
        self.path.write_bytes(data)
        document = SourceDocument.load(self.path)
        document.save(document.display_text)
        self.assertEqual(self.path.read_bytes(), data)
        document.save(document.display_text.replace("third", "last"))
        self.assertEqual(self.path.read_bytes(), data.replace(b"third", b"last"))

    def test_inserting_lines_retains_unchanged_literal_separators(self):
        self.path.write_bytes(b"print 1.\r\nprint text a\nb end text.\r\n")
        document = SourceDocument.load(self.path)
        source = document.source_for("#! added\n" + document.display_text)
        self.assertTrue(source.endswith("print text a\nb end text.\r\n"))

    def test_external_changes_are_not_overwritten(self):
        self.path.write_text("print 1.", encoding="utf-8")
        document = SourceDocument.load(self.path)
        self.path.write_text("print 2.", encoding="utf-8")
        with self.assertRaises(ExternalChange):
            document.save("print 3.")
        self.assertEqual(self.path.read_text(), "print 2.")

    def test_invalid_utf8_and_save_failure_leave_files_safe(self):
        self.path.write_bytes(b"\xff")
        with self.assertRaises(DocumentError):
            SourceDocument.load(self.path)
        document = SourceDocument()
        with self.assertRaises(DocumentError):
            document.save("print 1.", self.path.parent / "missing" / "program.dt")
        self.assertEqual(self.path.read_bytes(), b"\xff")

    def test_new_save_and_explicit_overwrite(self):
        document = SourceDocument()
        document.save("print 1.", self.path)
        self.path.write_text("print 2.")
        document.save("print 3.", force=True)
        self.assertEqual(self.path.read_text(), "print 3.")

    def test_tabs_open_once_save_and_cancel_close(self):
        self.path.write_text("print 1.")
        window = StudioWindow()
        editor = window.open_file(self.path)
        self.assertIs(window.open_file(self.path), editor)
        editor.insertPlainText("#! note\n")
        self.assertIn("●", window.tabs.tabText(window.tabs.currentIndex()))
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel):
            window.close_tab(window.tabs.currentIndex())
        self.assertIn(editor, window.documents)
        self.assertTrue(window.save_editor(editor))
        self.assertFalse(editor.document().isModified())
        window.close()
        window.deleteLater()
        APP.processEvents()
