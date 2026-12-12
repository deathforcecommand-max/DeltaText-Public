import tempfile
import unittest
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from deltatext_studio.intelligence import completions,symbols_before,open_blocks
from deltatext_studio.syntax import spans
from deltatext_studio.editor import CodeEditor
from deltatext_studio.execution import ProgramRunner
from deltatext_studio.window import StudioWindow
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class ScopeEditorTests(unittest.TestCase):
    def test_all_new_commands_have_useful_completion_descriptions(self):
        for prefix,expected in (('glo','global'),('loc','local'),('the','then'),('che','check')):
            entries,_,_=completions(prefix,len(prefix))
            match=next(item for item in entries if item.label==expected)
            self.assertGreater(len(match.description),30)
            self.assertNotIn('DeltaText keyword',match.description)

    def test_history_action_completion_only_advertises_implemented_actions(self):
        for source in ('if Health was ','then if Health was not '):
            entries,_,_=completions(source,len(source))
            labels={item.label for item in entries}
            self.assertTrue({'printed','changed','called','created'}<=labels)
            self.assertFalse(labels&{'clicked','moved','answered','destroyed'})

    def test_scope_prefix_completion_and_global_mutable_destination_filter(self):
        source='global plet fixed=1. global let Health=100. if true. local plet Health=50. global set '
        entries,_,_=completions(source,len(source));labels={item.label for item in entries}
        self.assertIn('Health',labels);self.assertNotIn('fixed',labels)
        for source in ('global ','local '):
            entries,_,_=completions(source,len(source))
            self.assertEqual({item.label for item in entries},{'let','set','plet','pset','make'})

    def test_local_names_leave_completion_scope_and_shadowed_globals_return(self):
        source='global plet Health=100. if true. local let Health=50. local let damage=25.'
        active=symbols_before(source,len(source))
        self.assertEqual(active['Health'].category,'variable');self.assertIn('damage',active)
        source+=' end if. '
        finished=symbols_before(source,len(source))
        self.assertEqual(finished['Health'].category,'permanent');self.assertNotIn('damage',finished)

    def test_plain_variables_keep_legacy_visibility_after_blocks(self):
        source='if true. let oldstyle=1. end if. '
        self.assertIn('oldstyle',symbols_before(source,len(source)))

    def test_nested_then_endings_and_check_never_offers_end_check(self):
        source='if true. end if. then if previous is true. if true. end if.\nend then '
        entries,prefix,_=completions(source,len(source))
        self.assertEqual(prefix,'end then ');self.assertIn('end then if',{item.label for item in entries})
        self.assertEqual(open_blocks('check if true,store in result.\n'),[])
        self.assertEqual(open_blocks('then do.\nif true.\nend if.\n'),['then do'])

    def test_then_do_auto_closing_is_one_undoable_edit(self):
        editor=CodeEditor();self.addCleanup(editor.deleteLater)
        editor.options['auto_blocks']=True
        editor.setPlainText('if true.\nend if.\nthen do.')
        editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClick(editor,Qt.Key.Key_Return)
        self.assertTrue(editor.toPlainText().endswith('then do.\n    \nend then do.'))
        editor.undo();self.assertTrue(editor.toPlainText().endswith('then do.'))

    def test_new_syntax_uses_existing_dfu_color_categories(self):
        source='global let Health=100. then if Health was not changed then. end then if. check if true,store in result.'
        tokens=[(source[a:b],kind) for a,b,kind in spans(source)]
        for expected in (('global','permanent'),('was','operator'),('changed','operator'),('check','control')):
            self.assertIn(expected,tokens)
        ending='end then if.'
        self.assertTrue(all(kind=='ending' for a,b,kind in spans(ending)))


class ScopeDebuggerTests(unittest.TestCase):
    def test_debugger_separates_shadowed_bindings_and_reports_history(self):
        with tempfile.TemporaryDirectory() as directory:
            events=[];runner=ProgramRunner();runner.event_received.connect(events.append)
            try:
                source='global let Health=100.\nwhen true.\nlocal let Health=50.\nlocal set Health=25.\nprint Health.\nend when.\nthen do.\ncheck if Health was changed,store in changed.\nprint changed.\nend then do.'
                runner.start({'mode':'debug','source':source,'filename':'scope-debug.dt','directory':directory,'breakpoints':[4,9]})
                wait_until(lambda:any(event['kind']=='paused' for event in events));runner.debug_command('resume')
                wait_until(lambda:any(event['kind']=='paused' and event['line']==4 for event in events))
                paused=next(event for event in events if event['kind']=='paused' and event['line']==4)
                values=[item for item in paused['variables'] if item['name']=='Health']
                self.assertEqual([item['value'] for item in values],['50','100'])
                self.assertEqual(values[0]['scope'],'local block')
                self.assertFalse(paused['history'][0]['changed'])
                runner.debug_command('resume')
                wait_until(lambda:any(event['kind']=='paused' and event['line']==9 for event in events))
                later=next(event for event in events if event['kind']=='paused' and event['line']==9)
                self.assertIs(later['previous_condition'],True)
                runner.debug_command('resume');wait_until(lambda:not runner.active)
                self.assertEqual([event['text'] for event in events if event['kind']=='output'],['25','false'])
            finally:runner.shutdown()

    def test_inspector_shows_readonly_scope_and_history_tooltip(self):
        with tempfile.TemporaryDirectory() as directory:
            window=StudioWindow(Path(directory)/'preferences.json')
            try:
                window.run_text='';window.run_filename='test.dt'
                window.program_event({'kind':'paused','line':1,'column':1,'reason':'step','filename':'test.dt','stack':[],
                    'variables':[{'name':'Health','type':'integer','value':'50','permanent':False,'scope':'local block'}],
                    'history':[{'created':True,'changed':True,'called':None}],'previous_condition':True})
                row=window.variables.topLevelItem(0)
                self.assertEqual(row.text(3),'local block');self.assertIn('changed: true',row.toolTip(0))
                self.assertIn('Previous ordinary condition: true',window.debug_status.text())
            finally:
                for editor in window.documents:editor.document().setModified(False)
                window.close();window.deleteLater();APP.processEvents()
