import unittest
from deltatext.diagnostics import analyze, apply_fix
from deltatext.compiler import compile_source


class DiagnosticTests(unittest.TestCase):
    def test_typo_and_period_fixes_are_valid(self):
        for source, code in [('pritn("Hello").','DT1001'), ('let health = 100 print health.','DT1002'),
                             ('if true. print("Hi").','DT1003'), ('print("Hi".','DT1004'),
                             ('print("Hello world!).','DT1005')]:
            with self.subTest(source=source):
                issue = analyze(source)[0]
                self.assertEqual(issue['code'], code)
                self.assertTrue(issue['fixes'])
                compile_source(apply_fix(source, issue['fixes'][0]))

    def test_incomplete_code_is_warning_in_live_checks(self):
        self.assertEqual(analyze('print("Hello')[0]['severity'], 'warning')
        self.assertEqual(analyze('print("Hello', live=False)[0]['severity'], 'error')

    def test_static_warnings_are_path_dependent(self):
        issues = analyze('if false. set score = 1. print missing. end if. print score.')
        self.assertTrue(all(issue['severity']=='warning' for issue in issues))
        self.assertEqual(len(issues), 2)
        self.assertEqual(analyze('if true. set x = 1. else. let x = 2. end if. print x.'), [])

    def test_constants_and_zero_divisor_are_warnings_without_execution(self):
        issues = analyze('plet fixed = 1. set fixed = 2. print 1 divide 0.')
        self.assertEqual({issue['code'] for issue in issues}, {'DT2002','DT2003'})

    def test_period_fix_precedes_comment_and_preserves_text(self):
        for source in ('print "a.b" #! note', 'print text hi end text #! comment'):
            self.assertEqual(analyze(source), [])

    def test_analysis_never_reads_or_writes_files(self):
        self.assertEqual(analyze('write "x" to file "never-created.txt". read file "missing.txt", store in data.'), [])

    def test_no_guessed_fixes_for_undefined_values_or_multiple_errors(self):
        self.assertEqual(analyze('print unknown.')[0]['fixes'], [])
        self.assertEqual(analyze('pritn(unknown). broken.')[0]['fixes'], [])

    def test_unicode_literal_separators_do_not_shift_repair_offsets(self):
        source = 'print("first\u2028second").\npritn("Hi").'
        issue = analyze(source)[0]
        self.assertEqual(issue['line'], 2)
        self.assertTrue(issue['fixes'])
        self.assertEqual(apply_fix(source, issue['fixes'][0]), source.replace('pritn', 'print'))

    def test_missing_period_points_to_previous_instruction_even_with_second_error(self):
        source = 'let Health = 100\nif Health is not = 100.\nprint("Get a medkit").\nend if.'
        issue = analyze(source)[0]
        self.assertEqual((issue['code'], issue['line']), ('DT1008', 2))
        self.assertIn('is not =',issue['excerpt'])

    def test_period_location_uses_literal_end_and_precedes_comments(self):
        for instruction in ('print("Hi")', 'print text First\nSecond end text', 'let n = 1.25'):
            source = instruction + ' print 2. #! comment'
            issue = analyze(source)[0]
            self.assertEqual(issue['line'], instruction.count('\n') + 1)
            self.assertEqual(issue['column'], len(instruction.rsplit('\n', 1)[-1]) + 1)
            self.assertEqual(apply_fix(source, issue['fixes'][0]), instruction + '. print 2. #! comment')
            self.assertTrue(issue['example'].endswith('. #! comment'))

    def test_medkit_condition_uses_existing_inequality_syntax(self):
        from deltatext.runtime import Interpreter
        for operator in ('is not', '!='):
            for health, expected in ((100, []), (50, ['Get a medkit'])):
                output = []
                source = f'let Health = {health}.\nif Health {operator} 100.\nprint("Get a medkit").\nend if.'
                Interpreter(output_fn=output.append).run(source)
                self.assertEqual(output, expected)
