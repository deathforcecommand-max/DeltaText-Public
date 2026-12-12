import unittest
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until
from deltatext_studio.editor import CodeEditor
from deltatext_studio.intelligence import completions, symbols_before, open_blocks, signature_hint
from deltatext_studio.execution import ProgramRunner
from deltatext.compiler import compile_source
from deltatext.diagnostics import analyze


class OptionalTerminatorStudioTests(unittest.TestCase):
    def test_periodless_context_members_symbols_scopes_and_signatures(self):
        source='import math as m\nlet health=100\nfunction add(a,b)\nlet local_value=1\nreturn a+b\nend function\nprint m.sq'
        self.assertIn('sqrt',[item.label for item in completions(source,len(source))[0]])
        names=symbols_before(source,len(source));self.assertIn('health',names);self.assertNotIn('local_value',names)
        source=source[:source.index('print m')]+ 'print add('
        self.assertIn('add(a,b)',signature_hint(source,len(source)))
        self.assertEqual(open_blocks('if true\nrepeat 2 times\n'),['if','repeat'])

    def test_block_completion_matches_both_styles_and_is_undoable(self):
        editor=CodeEditor();editor.options['auto_keywords']=False;editor.options['auto_blocks']=True
        try:
            for kind,header in [('if','if true'),('while','while false'),('repeat','repeat 2 times'),
                                 ('function','function f(a)'),('for','for each x in [1,2]'),('try','try'),
                                 ('with','with open "x" for reading as file')]:
                for period in ('','.'):
                    original=header+period
                    editor.setPlainText(original);editor.moveCursor(QTextCursor.MoveOperation.End)
                    QTest.keyClick(editor,Qt.Key.Key_Return)
                    self.assertTrue(editor.toPlainText().endswith('end '+kind+period),editor.toPlainText())
                    compile_source(editor.toPlainText())
                    editor.undo();self.assertEqual(editor.toPlainText(),original)
            editor.setPlainText('if 1 is');editor.moveCursor(QTextCursor.MoveOperation.End)
            QTest.keyClick(editor,Qt.Key.Key_Return)
            self.assertNotIn('end if',editor.toPlainText())
        finally:editor.deleteLater();APP.processEvents()

    def test_no_false_period_errors_and_safe_same_line_repair(self):
        self.assertEqual(analyze('let health=100\nprint health'),[])
        issue=analyze('let health=100 print health')[0]
        self.assertEqual(issue['code'],'DT1002');self.assertIn('same line',issue['explanation'])
        self.assertTrue(issue['fixes'])
        self.assertEqual(analyze('if true, store in answer')[0]['code'],'DT1016')

    def test_tolerant_completion_does_not_crash_on_unfinished_source(self):
        for source in ('print "oops','print text unfinished','let x=[1,','write "Hi" to fi','print "bad\\q"','if true\nlet x='):
            completions(source,len(source));symbols_before(source,len(source));open_blocks(source)

    def test_debugger_keeps_original_line_numbers_for_periodless_code(self):
        with tempfile.TemporaryDirectory() as folder:
            events=[];runner=ProgramRunner();runner.event_received.connect(events.append)
            try:
                runner.start({'mode':'debug','source':'let x=1\nprint x','filename':'optional.dt','directory':folder})
                wait_until(lambda:any(item['kind']=='paused' for item in events))
                self.assertEqual([item for item in events if item['kind']=='paused'][-1]['line'],1)
                runner.debug_command('step');wait_until(lambda:sum(item['kind']=='paused' for item in events)>=2)
                self.assertEqual([item for item in events if item['kind']=='paused'][-1]['line'],2)
                runner.debug_command('resume');wait_until(lambda:not runner.active)
                self.assertIn({'kind':'output','text':'1'},events)
            finally:runner.shutdown()
