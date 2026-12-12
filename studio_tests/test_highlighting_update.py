import time
import unittest
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from studio_tests.test_stage1 import APP
from deltatext_studio.syntax import spans,DeltaHighlighter
from deltatext_studio.themes import default_theme
from deltatext_studio.editor import CodeEditor
from deltatext_studio.intelligence import completions
from deltatext.catalog import SYNTAX_METADATA,resolve_libraries,documentation_for


class HighlightingUpdateTests(unittest.TestCase):
    def tokens(self,source):return [(source[a:b],category) for a,b,category in spans(source)]

    def test_all_scope_aliases_purple_independent_of_assignment(self):
        for scope in ('global','local'):
            for alias in ('let','set','plet','pset'):
                tokens=self.tokens(f'{scope} {alias} Health=100')
                self.assertEqual(tokens[0],(scope,'permanent'))
                self.assertEqual(tokens[1][1],'permanent' if alias.startswith('p') else 'mutable')

    def test_all_historical_forms_and_incomplete_was(self):
        for action in ('printed','changed','called','created'):
            for negation in ('','not '):
                tokens=dict(self.tokens(f'if Health was {negation}{action}'))
                self.assertEqual(tokens['was'],'operator');self.assertEqual(tokens[action],'operator')
        self.assertEqual(dict(self.tokens('if Health was'))['was'],'operator')

    def test_standalone_was_screenshot_regression(self):
        for source in ('was','WAS','  was','was not','was\n'):
            self.assertIn((source.strip().split()[0],'operator'),self.tokens(source))
        for source in ('let was=1','print was','hero.was'):
            self.assertIn(('was','variable'),self.tokens(source))

    def test_typing_standalone_was_repaints_actual_editor_orange(self):
        editor=CodeEditor();self.addCleanup(editor.deleteLater)
        editor.highlighter=DeltaHighlighter(editor.document(),default_theme())
        QTest.keyClicks(editor,'was');QTest.qWait(250);APP.processEvents()
        ranges=editor.document().firstBlock().layout().formats()
        self.assertTrue(any(item.start==0 and item.length==3 and
            item.format.foreground().color().name()==default_theme().colors['operator'].lower() for item in ranges))

    def test_then_check_previous_booleans_and_endings(self):
        tokens=self.tokens('check if previous is true,store in result. then do. end then do.')
        for expected in (('check','control'),('previous','operator'),('true','permanent'),('store','command'),('in','command'),('then','control')):
            self.assertIn(expected,tokens)
        self.assertTrue(all(kind=='ending' for _,kind in self.tokens('end then if.')))

    def test_strings_comments_and_partial_names(self):
        tokens=self.tokens('print "was global local"\n#! was global local\nlet globalHealth=1')
        self.assertIn(('was global local','literal'),tokens)
        self.assertIn(('#! was global local','comment'),tokens)
        self.assertIn(('globalHealth','variable'),tokens)

    def test_text_blocks_and_member_names(self):
        tokens=self.tokens('print text global was local end text. print hero.global,hero.was,1.25.')
        self.assertIn((' global was local ','literal'),tokens)
        self.assertIn(('global','variable'),tokens);self.assertIn(('was','variable'),tokens)
        self.assertIn(('1.25','number'),tokens)

    def test_no_planned_syntax_advertised(self):
        for word in ('otherwise','increase','decrease','clicked','moved'):
            self.assertNotIn(word,SYNTAX_METADATA)
            self.assertEqual(self.tokens(word),[(word,'variable')])

    def test_shared_completion_styles(self):
        for prefix,word in (('glo','global'),('loc','local'),('tru','true'),('pre','previous'),('the','then')):
            entries,_,_=completions(prefix,len(prefix))
            match=next(item for item in entries if item.label==word)
            self.assertEqual(match.category,SYNTAX_METADATA[word].style)

    def test_every_environment_retains_core_guides_and_dependencies(self):
        for environment in ('general','math','game2d','audio'):
            self.assertIn('core',resolve_libraries(environment))
            self.assertIn('Scopes and history',documentation_for(environment))

    def test_large_editor_refresh_and_live_change(self):
        editor=CodeEditor();self.addCleanup(editor.deleteLater)
        editor.highlighter=DeltaHighlighter(editor.document(),default_theme())
        source=('global let Health=100\nif Health was changed\nlocal let damage=1\nend if\n')*4000
        started=time.perf_counter();editor.setPlainText(source);editor.highlighter.refresh()
        self.assertLess(time.perf_counter()-started,5)
        self.assertLessEqual(sum(len(items) for items in editor.highlighter.by_block.values()),100000)
        editor.setPlainText('if Health was');editor.highlighter.refresh()
        self.assertTrue(editor.highlighter.by_block)
