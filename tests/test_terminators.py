import json
import tempfile
import unittest
from pathlib import Path
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter
from deltatext.cli import repl
from deltatext.lexer import Lexer


class TerminatorTests(unittest.TestCase):
    def run_source(self,source,**options):
        output=[]
        engine=Interpreter(output_fn=output.append,**options).run(source)
        return output,engine

    def test_all_legacy_examples_keep_identical_trees(self):
        root=Path(__file__).resolve().parents[1]
        for path in (root/'examples').rglob('*.dt'):
            if path.name=='optional-terminators.dt':continue  # New-style fixture, not part of the legacy corpus.
            if path.parent.name=='make':continue  # New period-free MAKE fixtures are tested separately.
            source=path.read_text(encoding='utf-8')
            self.assertEqual(compile_source(source),compile_source(source,legacy=True),str(path))

    def test_periodless_mixed_and_same_line(self):
        for source in ('let x=100\nprint x','let x=100.\nprint x','let x=100\nprint x.', 'let x=100. print x.'):
            self.assertEqual(self.run_source(source)[0],['100'])
        with self.assertRaises(DeltaTextError):compile_source('let x=100 print x')

    def test_decimals_properties_indices_and_literal_dots(self):
        output,_=self.run_source('create table named soldier\nset soldier.health=12.50\nset soldier.items=[1,2]\nprint soldier.health+0.1, soldier.items[0], "a.b."\nprint text a.\nb. end text')
        self.assertEqual(output,['12.6 1 a.b.','a.\nb.'])

    def test_required_continuations_and_comments(self):
        source='let value =\n (1 + #! keep adding\n 2)\nlet items = [\nvalue,\n4\n]\nprint length\n(items)\n, value\n'
        self.assertEqual(self.run_source(source)[0],['2 3'])
        self.assertEqual(self.run_source('print text line\nend text #! comment\nprint 2')[0],['line','2'])

    def test_nested_loops_functions_and_bare_return(self):
        source='function f(n)\nfor each x in range(n)\nif x == 2\nreturn x\nend if\nend for\nreturn\nend function\nprint f(4), f(0)'
        self.assertEqual(self.run_source(source)[0],['2 null'])

    def test_old_multiline_ambiguities_keep_their_old_meaning(self):
        source='function f(). return\n42. end function. print f().'
        self.assertEqual(self.run_source(source)[0],['42'])
        source='if false. print 1. else\nif true. print 2. end if.'
        self.assertEqual(self.run_source(source)[0],['2'])

    def test_ambiguous_split_else_if_explains_both_choices_without_guess(self):
        from deltatext.diagnostics import analyze
        issue=analyze('if false\nprint 1\nelse\nif true\nprint 2\nend if')[0]
        self.assertEqual(issue['code'],'DT1003')
        self.assertIn('else if on one line',issue['suggestion'])
        self.assertEqual(issue['fixes'],[])
        source='if false\nprint 1\nelse\nif true\nprint 2\nend if\nend if'
        self.assertEqual(self.run_source(source)[0],['2'])

    def test_windows_crlf_blank_lines_and_limits(self):
        self.assertEqual(self.run_source('let x=1\r\n\r\n#! skip\r\nprint x')[0],['1'])
        with self.assertRaises(DeltaTextError) as caught:self.run_source('while true\nend while',max_steps=10)
        self.assertEqual(caught.exception.code,'DT4001')
        tokens=Lexer('\n'*10000+'print 1').tokenize()
        self.assertEqual(len(tokens),3)

    def test_invalid_incomplete_and_side_effect_free_parsing(self):
        for source in ('let x =','if true','function f()','print(1','let x=[1,2','print "oops','print text oops'):
            with self.subTest(source=source),self.assertRaises(DeltaTextError) as caught:compile_source(source)
            self.assertTrue(caught.exception.incomplete)
        output=[]
        with self.assertRaises(DeltaTextError):Interpreter(output_fn=output.append).run('print 1\nlet x=+')
        self.assertEqual(output,[])

    def test_modules_and_managed_files_use_optional_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'helpers.dt').write_text('function twice(n)\nreturn n*2\nend function')
            source='import "helpers.dt" as h\nwith open "data.txt" for writing as file\nwrite string(h.twice(4)) to file\nend with\nread file "data.txt", store in answer\nprint answer'
            self.assertEqual(self.run_source(source,base_directory=folder)[0],['8'])

    def test_console_auto_legacy_input_and_blocks(self):
        lines=iter(['let x=1','print x',':mode legacy','let y=2','plus 3.','print y.',':mode auto','if true','print input("Name?")','end if','Marcus',':quit'])
        output=[];errors=[];prompts=[]
        def read(prompt):prompts.append(prompt);return next(lines)
        self.assertEqual(repl(input_fn=read,output_fn=output.append,error_fn=errors.append),0)
        self.assertEqual(errors,[])
        self.assertTrue({'1','5','Marcus'} <= set(output))
        self.assertIn('... ',prompts)
