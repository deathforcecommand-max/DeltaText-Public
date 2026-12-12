import unittest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from studio_tests.test_stage1 import APP
from deltatext_studio.editor import CodeEditor
from deltatext_studio.syntax import spans
from deltatext_studio.intelligence import completions,open_blocks,symbols_before

class WhenStudioTests(unittest.TestCase):
    def test_colors_and_completion(self):
        self.assertEqual(spans('when')[0][2],'control')
        for source in ('print "when"','#! when'):
            self.assertFalse(any(category=='control' for a,b,category in spans(source)))
        entries,_,_=completions('whe',3)
        self.assertTrue(any(item.label=='when' and item.category=='control' for item in entries))
        entries,_,_=completions('print whe',9)
        self.assertIn('when',{item.label for item in entries})

    def test_nested_endings_and_local_visibility(self):
        source='when true. if true. end if.\n'
        self.assertEqual(open_blocks(source),['when'])
        entries,_,_=completions(source+'end ',len(source)+4)
        self.assertIn('end when',{item.label for item in entries})
        source='when true. local let hidden=1. else. local let other=2. end when. '
        self.assertNotIn('hidden',symbols_before(source,len(source)))
        self.assertNotIn('other',symbols_before(source,len(source)))

    def test_auto_closing_when_and_one_undo(self):
        editor=CodeEditor();self.addCleanup(editor.deleteLater);editor.options['auto_blocks']=True
        editor.setPlainText('when true then.');editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClick(editor,Qt.Key.Key_Return)
        self.assertTrue(editor.toPlainText().endswith('end when.'))
        editor.undo();self.assertEqual(editor.toPlainText(),'when true then.')
