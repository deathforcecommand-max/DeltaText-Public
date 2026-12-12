import unittest
from deltatext.runtime import Interpreter
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError
from deltatext.diagnostics import analyze,apply_fix
from deltatext.cli import repl

class WhenTests(unittest.TestCase):
    def run_code(self,source):
        output=[];Interpreter(output_fn=output.append).run(source);return output

    def test_when_optional_then_and_periods(self):
        self.assertEqual(self.run_code('when true then\nprint "yes"\nend when'),['yes'])
        self.assertEqual(self.run_code('when false. print "no". else. print "else". end when.'),['else'])

    def test_else_when_else_if_and_nested_mixed_blocks(self):
        source='when false. else when false then. else if true. if true. when true. print "nested". end when. end if. end when.'
        self.assertEqual(self.run_code(source),['nested'])
        self.assertEqual(self.run_code('if false. else when true. print "yes". end if.'),['yes'])

    def test_saved_result_local_scope_and_was(self):
        source='let x=1. set x=2. when x was changed then. local let x=5. print x. when false. end when. end when. then do. print x. end then do.'
        self.assertEqual(self.run_code(source),['5','2'])

    def test_contextual_when_names_and_members_remain_legal(self):
        self.assertEqual(self.run_code('let when=3. let t=table(). set t.when=when. print t.when.'),['3'])

    def test_missing_or_wrong_ending_has_valid_preview(self):
        for source in ('when true. print 1.','when true. print 1. end if.'):
            issue=analyze(source)[0];self.assertEqual(issue['code'],'DT1003')
            self.assertTrue(issue['fixes']);compile_source(apply_fix(source,issue['fixes'][0]))

    def test_strict_boolean_depth_limits_and_diagnostics(self):
        with self.assertRaises(DeltaTextError):self.run_code('when 1. end when.')
        with self.assertRaises(DeltaTextError):compile_source('when true. '*65+'end when. '*65)
        issue=analyze('when true,store in result. end when.')[0]
        self.assertEqual(issue['code'],'DT1016');compile_source(apply_fix('when true,store in result. end when.',issue['fixes'][0]))

    def test_console_when_then_and_previous(self):
        lines=iter(['when true','print "yes"','end when','then do','print "again"','end then do',':quit'])
        output=[];errors=[]
        self.assertEqual(repl(input_fn=lambda prompt:next(lines),output_fn=output.append,error_fn=errors.append),0)
        self.assertEqual(errors,[]);self.assertEqual(output[-2:],['yes','again'])
