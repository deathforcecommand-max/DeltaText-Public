import tempfile
import unittest
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until
from deltatext_studio.editor import CodeEditor
from deltatext_studio.intelligence import completions, symbols_before, signature_hint, hover_description, SNIPPETS
from deltatext_studio.execution import ProgramRunner
from deltatext_studio.syntax import spans
from deltatext.diagnostics import analyze
from deltatext.compiler import compile_source


class ExpansionEditorTests(unittest.TestCase):
    def test_local_parameters_and_globals_have_correct_visibility(self):
        source='let global_value=1. function add(a,b). let local_value=2. print '
        self.assertTrue({'global_value','add','a','b','local_value'} <= symbols_before(source,len(source)).keys())
        source += 'a. end function. print '
        self.assertEqual(set(symbols_before(source,len(source))),{'global_value','add'})

    def test_library_and_table_members_replacement_and_hover(self):
        for source, wanted in [('import math as m. print m.sq','sqrt'),
                               ('import game2d. call game2d.','window'),
                               ('create table named soldier. set soldier.health=100. print soldier.he','health')]:
            entries,prefix,start=completions(source,len(source))
            self.assertIn(wanted,[entry.label for entry in entries])
            self.assertEqual(source[start:],prefix)
        source='import math. print math.sqrt(4).'
        self.assertIn('square root',hover_description('sqrt',source,source.index('sqrt')))

    def test_user_module_help_reads_declarations_without_execution(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'helpers.dt').write_text('write "bad" to file "never.txt". function damage(health,amount). return health-amount. end function.')
            source='import "helpers.dt" as h. print h.da'
            entries,_,_=completions(source,len(source),folder)
            self.assertIn('damage',[entry.label for entry in entries])
            source='import "helpers.dt" as h. print h.damage('
            self.assertIn('health, amount',signature_hint(source,len(source),folder))
            self.assertFalse(Path(folder,'never.txt').exists())

    def test_function_signature_and_new_snippets_compile(self):
        source='function add(a,b). return a+b. end function. print add('
        self.assertIn('add(a,b)',signature_hint(source,len(source)))
        for name,(code,_,_) in SNIPPETS.items():
            if name=='with open file': continue  # parsed below; never opened
            compile_source(code)
        compile_source(SNIPPETS['with open file'][0])

    def test_block_endings_pairs_and_signature_in_editor(self):
        editor=CodeEditor(); editor.options['auto_keywords']=False; editor.options['auto_blocks']=True
        self.addCleanup(editor.deleteLater)
        for header,ending in [('function f(a).','end function.'),('for each x in [1].','end for.'),
                              ('with open "data.txt" for reading as file.','end with.'),('try.','end try.')]:
            editor.setPlainText(header); editor.moveCursor(QTextCursor.MoveOperation.End)
            QTest.keyClick(editor,Qt.Key.Key_Return)
            result=editor.toPlainText()
            self.assertTrue(result.endswith(ending),result)
            if header=='try.': self.assertIn('catch problem.',result)
            compile_source(result)
        editor.setPlainText(''); QTest.keyClicks(editor,'[')
        self.assertEqual(editor.toPlainText(),'[]')
        QTest.keyClicks(editor,']'); self.assertEqual(editor.textCursor().position(),2)
        editor.setPlainText('function f(a). return a. end function. print f'); editor.moveCursor(QTextCursor.MoveOperation.End)
        hints=[]; editor.editing_hint.connect(hints.append); QTest.keyClicks(editor,'(')
        self.assertIn('f(a)',hints[-1])

    def test_new_ast_analysis_reports_real_mistakes_without_false_positives(self):
        source='import math. function f(n). return math.sqrt(n). end function. create table named hero. set hero.health=100. for each item in [1]. call f(item). end for. with open "x" for reading as file. read from file, store in data. end with. try. print 1/0. catch problem. print problem.message. end try.'
        diagnostics=analyze(source)
        self.assertEqual([item['code'] for item in diagnostics],['DT2003'])
        self.assertEqual(analyze('function f(n). return missing+n. end function.')[0]['code'],'DT2001')
        self.assertEqual(analyze('function f().')[0]['code'],'DT1003')
        self.assertTrue(analyze('function f().',live=False)[0]['fixes'])
        self.assertEqual(analyze('let x=[1,2.')[0]['code'],'DT1015')
        source='import game2d. call game2d.text("Hello",1,2). end function.'
        tokens=[(source[a:b],kind) for a,b,kind in spans(source)]
        self.assertNotIn(('text','ending'),tokens)
        self.assertIn(('function','ending'),tokens)


class ExpansionWorkerTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.runner=ProgramRunner(); self.addCleanup(self.runner.shutdown)
        self.events=[]; self.runner.event_received.connect(self.events.append)

    def start(self,source,mode='run',**kwargs):
        self.runner.start({'source':source,'filename':'expanded.dt','directory':self.folder.name,'mode':mode,'max_steps':1_000_000,**kwargs})

    def test_expression_input_inside_function_keeps_ui_responsive(self):
        self.start('function askone(). return integer(input("Number?")). end function. print askone()+1.')
        wait_until(lambda:any(event['kind']=='input' for event in self.events))
        ticks=[]
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0,lambda:ticks.append(True)); APP.processEvents()
        self.assertTrue(ticks)
        self.runner.send_input('41'); wait_until(lambda:not self.runner.active)
        self.assertIn({'kind':'output','text':'42'},self.events)

    def test_function_debug_snapshot_includes_parameters_and_stack(self):
        self.start('function twice(n).\nlet result=n*2.\nreturn result.\nend function.\nprint twice(4).','debug',breakpoints=[2])
        wait_until(lambda:any(event['kind']=='paused' for event in self.events))
        self.runner.debug_command('resume')
        wait_until(lambda:sum(event['kind']=='paused' for event in self.events)>=2)
        snapshot=[event for event in self.events if event['kind']=='paused'][-1]
        self.assertEqual(snapshot['stack'][-1]['scope'],'twice')
        self.assertTrue(any(item['name']=='n' and item['value']=='4' and item['scope']=='twice' for item in snapshot['variables']))
        self.runner.debug_command('resume'); wait_until(lambda:not self.runner.active)
        self.assertIn({'kind':'output','text':'8'},self.events)

    def test_game_worker_can_be_stopped_while_studio_processes_events(self):
        self.start('import game2d. call game2d.window("Worker stop test",64,64). call game2d.run().')
        wait_until(lambda:self.runner.active)
        # Allow the worker to create and run its independent window.
        QTest.qWait(500); APP.processEvents()
        self.assertFalse(any(event['kind']=='error' for event in self.events),self.events)
        self.runner.stop(); wait_until(lambda:not self.runner.active)
        self.assertTrue(any(event.get('text')=='Program stopped.' for event in self.events))

    def test_module_error_reports_its_own_source_and_location(self):
        Path(self.folder.name,'broken.dt').write_text('function broken().\nprint 1/0.\nend function.')
        self.start('import "broken.dt". call broken.broken().')
        wait_until(lambda:not self.runner.active)
        event=next(item for item in self.events if item['kind']=='error')
        self.assertTrue(event['filename'].endswith('broken.dt'))
        self.assertEqual(event['diagnostic']['line'],2)
        self.assertEqual(event['diagnostic']['excerpt'],'print 1/0.')

    def test_module_error_navigation_preserves_main_editor(self):
        from deltatext_studio.window import StudioWindow
        path=Path(self.folder.name,'broken.dt')
        path.write_text('function broken().\nprint 1/0.\nend function.')
        window=StudioWindow(settings_path=Path(self.folder.name,'prefs.json'))
        window.preferences['live_check']=False; window.apply_preferences(); window.set_project(Path(self.folder.name).resolve())
        try:
            editor=window.current_editor(); source='import "broken.dt". call broken.broken().'
            editor.setPlainText(source); window.run_current()
            wait_until(lambda:not window.runner.active)
            self.assertEqual(window.problems.items[0]['line'],2)
            self.assertIsNone(editor.error_line)
            window.go_to_error()
            self.assertEqual(editor.toPlainText(),source)
            self.assertIn('print 1/0.',window.current_editor().toPlainText())
            self.assertEqual(window.current_editor().textCursor().blockNumber(),1)
        finally:
            window.runner.shutdown(); window.live_checker.shutdown()
            for item in window.documents:item.document().setModified(False)
            window.close(); window.deleteLater(); APP.processEvents()
