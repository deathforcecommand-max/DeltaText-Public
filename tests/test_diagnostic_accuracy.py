import unittest
from deltatext.compiler import compile_source
from deltatext.diagnostics import analyze, apply_fix, from_error
from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class DiagnosticAccuracyTests(unittest.TestCase):
    def test_missing_period_location_matches_parser_and_panel(self):
        for instruction in ('let Health = 100', 'print("Hi")', 'print text first\nsecond end text'):
            source = instruction + ' print 2. #! comment'
            with self.subTest(source=source), self.assertRaises(DeltaTextError) as caught:
                compile_source(source)
            error = caught.exception
            expected = (instruction.count('\n')+1, len(instruction.rsplit('\n',1)[-1])+1)
            self.assertEqual((error.line,error.column), expected)
            item = from_error(error,source)
            self.assertEqual((item.line,item.column), expected)

    def test_ordering_operator_mix_has_two_examples_and_no_guessed_fix(self):
        for direction in ('less','greater'):
            for symbol in ('=', '==', '!='):
                source = f'let Health = 100.\nif Health is {direction} than {symbol} 100.\nend if.'
                item = analyze(source)[0]
                self.assertEqual(item['code'],'DT1008')
                self.assertEqual((item['line'],item['column']), (2,source.split('\n')[1].index(symbol)+1))
                self.assertIn('combined',item['explanation'].lower())
                self.assertEqual(len(item['examples']),2)
                self.assertIn(f'is {direction} than 100',item['examples'][0]['code'])
                self.assertIn(f'is {direction} than or equal to 100',item['examples'][1]['code'])
                self.assertEqual(item['fixes'],[])

    def test_redundant_equality_has_safe_compiling_repair(self):
        for spelling in ('is =','is not =','equals =','== ==','is equal to'):
            source = f'let Health = 100. if Health {spelling} 100. end if.'
            with self.subTest(spelling=spelling):
                item = analyze(source)[0]
                self.assertEqual(item['code'],'DT1008')
                self.assertTrue(item['fixes'])
                compile_source(apply_fix(source,item['fixes'][0]))

    def test_conflicting_comparisons_are_not_auto_repaired(self):
        for spelling in ('= !=','is !=','!= =='):
            item = analyze(f'if Health {spelling} 100. end if.')[0]
            self.assertEqual(item['code'],'DT1008')
            self.assertEqual(item['fixes'],[])
            self.assertGreaterEqual(len(item['examples']),2)

    def test_specific_missing_values_names_separators_and_commas(self):
        for source, code in [('set n = .','DT1010'), ('print().','DT1010'),
                             ('let 42 = 1.','DT1011'), ('let n == 1.','DT1012'),
                             ('let n 1.','DT1012'), ('repeat 2. end repeat.','DT1013'),
                             ('read "x", store in n.','DT1013'),
                             ('ask "Name?" store in name.','DT1014')]:
            with self.subTest(source=source):
                self.assertEqual(analyze(source)[0]['code'],code)

    def test_unique_separator_repairs_compile_without_executing(self):
        for source in ('let n == 1.', 'let n 1.', 'ask "Name?" store in name.'):
            item = analyze(source)[0]
            self.assertTrue(item['fixes'],source)
            compile_source(apply_fix(source,item['fixes'][0]))

    def test_unclosed_parenthesis_marks_opener_and_repairs_at_boundary(self):
        for source in ('print("Hi".', 'let n = (2 plus 3.'):
            item = analyze(source)[0]
            self.assertEqual(item['code'],'DT1004')
            self.assertEqual(item['column'],source.index('(')+1)
            compile_source(apply_fix(source,item['fixes'][0]))

    def test_new_symbolic_operators_are_now_supported(self):
        for source, expected in [('if n <= 100. end if.','is less than or equal to'),
                                 ('if n > 100. end if.','is greater than'),
                                 ('print 2 + 3.','plus')]:
            self.assertEqual(analyze('let n = 50. '+source),[])
            compile_source(source)

    def test_unknown_escape_marks_backslash_after_multiline_text(self):
        source = 'print("first\nsecond\\q").'
        item = analyze(source)[0]
        self.assertEqual((item['code'],item['line'],item['column']),('DT1007',2,7))

    def test_numeric_limit_is_not_misclassified_as_invalid_character(self):
        self.assertEqual(analyze('print '+ '9'*257+'.')[0]['code'],'DT4001')
        self.assertEqual(DeltaTextError('This decimal operation could not be completed.').code,'DT4001')

    def test_runtime_path_and_value_errors_mark_actual_argument(self):
        for source, expected in [('read file 42, store in n.',11),
                                 ('write 42 to file "x".',7), ('ask 42, store in n.',5),
                                 ('repeat 2.5 times. end repeat.',8)]:
            with self.subTest(source=source), self.assertRaises(DeltaTextError) as caught:
                Interpreter(output_fn=lambda value:None).run(source)
            self.assertEqual(caught.exception.column,expected)
            self.assertEqual(caught.exception.code,'DT2004')

    def test_first_error_only_and_no_fixes_while_other_errors_remain(self):
        source='let n = 1\nif n is less than = 100. end if.'
        items=analyze(source)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]['code'],'DT1008')
        self.assertEqual(items[0]['line'],2)
        self.assertEqual(items[0]['fixes'],[])

    def test_mismatched_nested_ending_identifies_wrong_kind_and_repairs(self):
        source='repeat 2 times.\nif true.\nprint 1.\nend while.\nend repeat.'
        item=analyze(source)[0]
        self.assertEqual((item['code'],item['line'],item['column']),('DT1003',4,5))
        self.assertIn('opened on line 2',item['explanation'])
        repaired=apply_fix(source,item['fixes'][0])
        self.assertIn('end if.',repaired)
        compile_source(repaired)

    def test_missing_instruction_words_have_compile_checked_repairs(self):
        for source in ('read "data.txt", store in contents.', 'repeat 2. end repeat.',
                       'ask "Name?", store name.'):
            item=analyze(source)[0]
            self.assertEqual(item['code'],'DT1013')
            self.assertTrue(item['fixes'])
            compile_source(apply_fix(source,item['fixes'][0]))

    def test_false_divisor_is_a_type_problem_not_zero(self):
        self.assertNotIn('DT2003',[item['code'] for item in analyze('print 1 divide false.')])
        with self.assertRaises(DeltaTextError) as caught:
            Interpreter().run('print 1 divide false.')
        self.assertEqual(caught.exception.code,'DT2004')

    def test_specific_file_recommendations_and_input_category(self):
        for message,title in [('A file path cannot be empty or contain a null character.','Invalid file path'),
                              ('Could not find the file or parent folder.','File or parent folder not found'),
                              ('Permission was denied for this file.','File access denied'),
                              ('The file already exists.','File already exists')]:
            item=from_error(DeltaTextError(message),'read file "x", store in n.')
            self.assertEqual(item.code,'DT3001')
            self.assertEqual(item.title,title)
            self.assertEqual(item.fixes,[])
        self.assertEqual(DeltaTextError('No input was available for this question.').code,'DT2005')

    def test_filename_words_do_not_change_error_category(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            source='read file "permanent end if already exists.txt", store in data.'
            with self.assertRaises(DeltaTextError) as caught:
                Interpreter(base_directory=folder).run(source)
            error=caught.exception
            self.assertEqual(error.code,'DT3001')
            self.assertEqual(from_error(error,source).title,'File or parent folder not found')

    def test_malformed_diagnostics_never_crash_and_every_offered_fix_parses(self):
        import random
        generator=random.Random(211)
        words=['let','Health','if','is','not','less','greater','than','equal','or','to','=',
               '==','!=','<=','+','2','0','false','print','(',')',',','.',
               'end','repeat','times','file','read','store','in','"hello"','#! comment\n']
        for index in range(400):
            source=' '.join(generator.choices(words,k=generator.randrange(1,28)))
            with self.subTest(index=index,source=source):
                for item in analyze(source):
                    for fix in item.get('fixes') or []:
                        compile_source(apply_fix(source,fix))
