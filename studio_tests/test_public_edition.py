import tempfile,unittest
from pathlib import Path
from PySide6.QtGui import QAction
from deltatext_studio.window import StudioWindow
from studio_tests.test_stage1 import APP

class PublicEditionTests(unittest.TestCase):
    def test_source_contains_no_model_package_or_panel(self):
        root=Path(__file__).resolve().parents[1]
        self.assertFalse((root/'deltatext_ai').exists())
        self.assertFalse((root/'deltatext_studio/ai_panel.py').exists())
    def test_editor_has_no_model_controls(self):
        with tempfile.TemporaryDirectory() as folder:
            window=StudioWindow(Path(folder)/'settings.json')
            try:
                self.assertEqual([window.bottom_tabs.tabText(i) for i in range(window.bottom_tabs.count())],['Output','Problems','Debugger'])
                self.assertFalse(hasattr(window,'ai_panel'))
                self.assertFalse(any(action.text()=='DeltaText AI' for action in window.findChildren(QAction)))
            finally:
                for editor in window.documents:editor.document().setModified(False)
                window.close();window.deleteLater();APP.processEvents()
