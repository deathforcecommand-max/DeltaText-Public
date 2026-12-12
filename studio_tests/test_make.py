import os,unittest,tempfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from deltatext_studio.intelligence import completions,symbols_before
from deltatext_studio.editor import CodeEditor
from deltatext_studio.syntax import DeltaHighlighter
from deltatext_studio.themes import default_theme
from deltatext.catalog import resolve_libraries,syntax_style
from deltatext.diagnostics import analyze
from deltatext_studio.academy_worker import evaluate
from deltatext_studio.academy_lessons import BY_ID


class StudioMakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_same_rendered_color_as_create(self):
        editor=CodeEditor();theme=default_theme();editor.highlighter=DeltaHighlighter(editor.document(),theme)
        editor.setPlainText('make table named soldier\ncreate table named other');editor.highlighter.refresh()
        colors=[]
        for index in (0,1):
            formats=editor.document().findBlockByNumber(index).layout().formats()
            colors.append(next(x.format.foreground().color().name() for x in formats if x.start==0))
        self.assertEqual(colors[0],colors[1]);self.assertEqual(syntax_style('make'),syntax_style('create'));editor.deleteLater()
    def test_environment_specific_make_choices_and_symbols(self):
        def choices(env,extra=()):
            entries,_,_=completions('make ',5,enabled_libraries=resolve_libraries(env,extra));return {x.label for x in entries}
        self.assertEqual(choices('core'),{'table','file'})
        self.assertIn('button',choices('gui'));self.assertNotIn('animation',choices('game2d'))
        self.assertIn('animation',choices('game2d',('animation',)));self.assertIn('sound',choices('audio'))
        self.assertNotIn('folder',choices('general'))
        self.assertIn('soldier',symbols_before('make table named soldier\nprint ',31))
    def test_make_constructor_does_not_create_false_undefined_diagnostics(self):
        issues=analyze('import gui\nmake window named win using gui.window("main","Test",100,100)\nprint win.text',live=False)
        self.assertFalse([x for x in issues if x['severity']=='error'],issues)
    def test_academy_actual_solution_and_alternative(self):
        lesson=BY_ID['make'];self.assertEqual(len(lesson.hints),4)
        self.assertTrue(evaluate({'lesson':'make','source':lesson.solution})['success'])
        alt='create table named soldier\nset soldier.health=50+50\ncreate file "soldiers.txt"\nprint soldier.health'
        self.assertTrue(evaluate({'lesson':'make','source':alt})['success'])
        self.assertFalse(evaluate({'lesson':'make','source':'print 100'})['success'])
