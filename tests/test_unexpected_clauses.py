import unittest
from deltatext.compiler import compile_source
from deltatext.diagnostics import analyze, apply_fix
from deltatext.errors import DeltaTextError


class UnexpectedClauseTests(unittest.TestCase):
    def test_reported_example_has_exact_range_and_header_preview(self):
        source='if answer is text no end text, store in answer.'
        item=analyze(source)[0]
        self.assertEqual(item['code'],'DT1016')
        self.assertEqual(source[item['column']-1:item['end_column']-1],', store in answer')
        self.assertEqual(item['example'],'if answer is text no end text.')
        self.assertEqual(apply_fix(source,item['fixes'][0]),item['example'])
        self.assertIn('still needs',item['examples'][0]['explanation'])
        self.assertIn('does not use store in',item['explanation'])

    def test_clear_clauses_in_complete_instructions_compile_after_removal(self):
        for source in ('if true, store in x. end if.', 'while false, store in x. end while.',
                       'repeat 2 times, store in x. end repeat.', 'let x=1, store in x.',
                       'pset x to 1, store in x.', 'ask "Name?", store in x, store in x.',
                       'read file "x", store in x, store in x.'):
            with self.subTest(source=source):
                item=analyze(source)[0]
                self.assertEqual(item['code'],'DT1016')
                self.assertEqual(len(item['fixes']),1)
                compile_source(apply_fix(source,item['fixes'][0]))

    def test_ambiguous_intentions_have_explanation_but_no_removal(self):
        for source in ('let x=1, store in y.', 'print "Hi", store in name.',
                       'print("Hi", store in name).','ask "Name?", store in x, store in y.',
                       'let x=1 banana.', 'write "Hi" to file "x", store in result.'):
            with self.subTest(source=source):
                item=analyze(source)[0]
                self.assertEqual(item['code'],'DT1016')
                self.assertEqual(item['fixes'],[])

    def test_real_missing_periods_keep_their_correct_location(self):
        for instruction in ('let x=1', 'print "Hi"', 'if true', 'ask "Name?", store in x'):
            source=instruction+' print 2. #! comment'
            item=analyze(source)[0]
            self.assertEqual((item['code'],item['line'],item['column']),('DT1002',1,len(instruction)+1))

    def test_literals_comments_crlf_and_multiline_ranges(self):
        source='#! comment\r\nif answer is text yes, store in fake.\nno end text,\r\n store in answer.\r\nend if.'
        item=analyze(source)[0]
        self.assertEqual((item['line'],item['end_line']), (3,4))
        fixed=apply_fix(source,item['fixes'][0]);compile_source(fixed)
        self.assertIn('yes, store in fake.',fixed)
        compile_source('ask "store in x.", store in answer. print "store in answer.".')

    def test_other_errors_do_not_get_speculative_repairs_or_cascades(self):
        source='if true, store in x. print missing plus . end if.'
        items=analyze(source)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]['fixes'],[])
        source='if true, store in x'
        self.assertEqual(analyze(source)[0]['code'],'DT1016')

    def test_parser_checks_everything_before_side_effects(self):
        from deltatext.runtime import Interpreter
        output=[]
        with self.assertRaises(DeltaTextError):
            Interpreter(output_fn=output.append).run('print "must not run". if true, store in x. end if.')
        self.assertEqual(output,[])

    def test_valid_destinations_and_comma_expressions_are_unchanged(self):
        for source in ('ask "Name?", store in answer.', 'read file "x", store in answer.',
                       'print "Hi", 1, 2.', 'let x=input("Name?").',
                       'if true. print 1,2. end if.', 'let x=[1,2]. set x[0]=3.'):
            compile_source(source)

    def test_removal_preserves_comments_and_else_if_context(self):
        source='if true #! keep this explanation\n, store in x. end if.'
        item=analyze(source)[0]
        fixed=apply_fix(source,item['fixes'][0]);compile_source(fixed)
        self.assertIn('#! keep this explanation\n',fixed)
        source='if true, store #! a note inside the clause\n in x. end if.'
        self.assertEqual(analyze(source)[0]['fixes'],[])
        source='if false. let y=1. else if true, store in x. end if.'
        item=analyze(source)[0];compile_source(apply_fix(source,item['fixes'][0]))
