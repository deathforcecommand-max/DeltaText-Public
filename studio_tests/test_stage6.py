import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QMessageBox

from deltatext_studio.documents import MAX_SOURCE_BYTES, DocumentError, SourceDocument
from deltatext_studio.execution import ProgramRunner
from deltatext_studio.syntax import DeltaHighlighter
from deltatext_studio.themes import default_theme
from deltatext_studio.window import StudioWindow
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class DesktopReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()

    def test_output_burst_is_drained_before_completion(self):
        runner = ProgramRunner()
        self.addCleanup(runner.shutdown)
        events = []
        runner.event_received.connect(events.append)
        runner.start({"source": "repeat 1200 times. print text line end text. end repeat.",
                      "directory": self.folder.name})
        wait_until(lambda: not runner.active)
        self.assertEqual(sum(event["kind"] == "output" for event in events), 1200)
        self.assertEqual(sum(event["kind"] == "done" for event in events), 1)
        self.assertFalse(any(event["kind"] == "error" for event in events))

    def test_highlight_refresh_does_not_repeat_for_unchanged_source(self):
        from PySide6.QtGui import QTextDocument
        document = QTextDocument("print 1.")
        highlighter = DeltaHighlighter(document, default_theme())
        with patch.object(highlighter, "rehighlight") as redraw:
            highlighter.refresh()
            highlighter.refresh()
        redraw.assert_not_called()

    def test_unicode_paragraph_separators_round_trip(self):
        source = "print text first\u2028second\u2029last end text.\r\n"
        path = self.root / "unicode.dt"
        path.write_bytes(source.encode("utf-8"))
        document = SourceDocument.load(path)
        from deltatext_studio.editor import CodeEditor
        editor = CodeEditor()
        editor.setPlainText(document.display_text)
        document.save(editor.toPlainText())
        self.assertEqual(path.read_bytes(), source.encode("utf-8"))
        document.save(editor.toPlainText().replace("last", "final"))
        self.assertEqual(path.read_bytes(), source.replace("last", "final").encode("utf-8"))
        editor.deleteLater()

    def test_oversized_source_is_rejected_without_changes(self):
        path = self.root / "large.dt"
        path.write_bytes(b"x" * (MAX_SOURCE_BYTES + 1))
        with self.assertRaises(DocumentError):
            SourceDocument.load(path)
        self.assertEqual(path.stat().st_size, MAX_SOURCE_BYTES + 1)

    def test_save_as_cannot_overwrite_another_open_tab(self):
        path = self.root / "keep.dt"
        path.write_text("print 1.")
        window = StudioWindow(settings_path=self.root / "settings.json")
        window.open_file(path)
        other = window.new_document()
        other.setPlainText("print 2.")
        with patch.object(QMessageBox, "warning"):
            self.assertFalse(window.save_editor(other, save_as=True, path=path))
        self.assertEqual(path.read_text(), "print 1.")
        for editor in window.documents:
            editor.document().setModified(False)
        window.close()
        window.deleteLater()

    def test_protection_handles_hard_link_alias(self):
        source = self.root / "source.dt"
        source.write_text("print 1.")
        alias = self.root / "alias.dt"
        try:
            os.link(source, alias)
        except OSError:
            self.skipTest("This filesystem does not allow hard links.")
        from deltatext_studio.worker import ProtectedFiles
        from deltatext.stdlib.files import FileProblem
        with self.assertRaises(FileProblem):
            ProtectedFiles(self.root, [str(source)]).perform("write", "alias.dt", "bad")
        self.assertEqual(source.read_text(), "print 1.")

    def test_empty_stdin_and_invalid_protocol_exit_without_hanging(self):
        import subprocess
        import sys
        from deltatext_studio.execution import ROOT
        for value in ("", "invalid\n", "[]\n"):
            result = subprocess.run([sys.executable, str(ROOT / "studio_launcher.py"), "--worker"],
                                    input=value, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)

    def test_window_run_uses_unsaved_text_without_overwriting_source(self):
        path = self.root / "main.dt"
        path.write_text("print text original end text.")
        window = StudioWindow(settings_path=self.root / "settings.json")
        editor = window.open_file(path)
        editor.setPlainText("print text unsaved end text.")
        window.run_current()
        wait_until(lambda: not window.runner.active)
        self.assertIn("unsaved", window.console.toPlainText())
        self.assertEqual(path.read_text(), "print text original end text.")
        editor.document().setModified(False)
        window.close()
        window.deleteLater()

    def test_missing_worker_reports_start_error_and_releases_run_state(self):
        events = []
        runner = ProgramRunner(command=[str(self.root / "missing.exe")])
        runner.event_received.connect(events.append)
        runner.start({"source": "print 1.", "directory": self.folder.name})
        wait_until(lambda: not runner.active)
        self.assertTrue(any(event["kind"] == "error" for event in events))

    def test_nonbreaking_space_and_null_literal_data_survives_editor(self):
        source = "print text A\u00a0B\0C end text.\r\n"
        path = self.root / "literal.dt"
        path.write_bytes(source.encode("utf-8"))
        document = SourceDocument.load(path)
        from deltatext_studio.editor import CodeEditor
        editor = CodeEditor()
        editor.setPlainText(document.display_text)
        document.save(editor.toPlainText())
        self.assertEqual(path.read_bytes(), source.encode("utf-8"))
        editor.deleteLater()

    def test_atomic_save_cancels_on_short_write(self):
        from unittest.mock import MagicMock
        path = self.root / "keep.dt"
        path.write_bytes(b"print 1.")
        document = SourceDocument.load(path)
        file = MagicMock()
        file.open.return_value = True
        file.write.return_value = 1
        with patch("deltatext_studio.documents.QSaveFile", return_value=file):
            with self.assertRaises(DocumentError):
                document.save("print 2.")
        file.cancelWriting.assert_called_once()
        self.assertEqual(path.read_bytes(), b"print 1.")
