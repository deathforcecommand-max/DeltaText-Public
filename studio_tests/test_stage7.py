import os
import unittest
from unittest.mock import patch

from PySide6.QtGui import QTextDocument

from build_studio import ROOT, build_environment
from deltatext_studio.syntax import DeltaHighlighter, utf16_length
from deltatext_studio.themes import default_theme
from studio_tests.test_stage1 import APP


class PackagingRegressionTests(unittest.TestCase):
    def test_builder_does_not_inherit_unrelated_dll_search_paths(self):
        with patch.dict(os.environ, {"PATH": "C:/unrelated/poppler/bin", "PYTHONPATH": "C:/unrelated/python"}):
            environment = build_environment()
        self.assertNotIn("poppler", environment["PATH"])
        self.assertNotIn("PYTHONPATH", environment)
        self.assertTrue(environment["PYINSTALLER_CONFIG_DIR"].startswith(str(ROOT)))

    def test_highlighter_handles_long_lines_and_astral_offsets(self):
        source = "print text 😀 end text, " + ", ".join(["42"] * 5000) + "."
        document = QTextDocument(source)
        highlighter = DeltaHighlighter(document, default_theme())
        numbers = [(start, count) for start, count, category in highlighter.by_block[0] if category == "number"]
        self.assertEqual(len(numbers), 5000)
        self.assertEqual(numbers[0][0], utf16_length(source[:source.index("42")]))
        self.assertEqual(numbers[-1][0], utf16_length(source[:source.rindex("42")]))
