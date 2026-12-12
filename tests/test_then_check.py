import unittest
from deltatext.runtime import Interpreter
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError


class ThenIfTests(unittest.TestCase):
    def run_code(self,source,**options):
        output=[];engine=Interpreter(output_fn=output.append,**options).run(source)
        return output,engine

    def test_true_false_and_multiple_continuations_preserve_ordinary_result(self):
        source='if true. end if. then if previous is true. print "yes". end then if. then if previous is false. print "no". end then if. then if previous is true. print "still yes". end then if.'
        self.assertEqual(self.run_code(source)[0],['yes','still yes'])

    def test_else_is_fallback_not_a_successful_condition_and_else_if_can_succeed(self):
        for middle,expected in (('false','false'),('true','true')):
            source=f'if false. else if {middle}. else. end if. then if previous is {expected}. print "matched". end then if.'
            self.assertEqual(self.run_code(source)[0],['matched'])

    def test_nested_conditions_do_not_overwrite_parent_result(self):
        source='if true. if false. end if. then if previous is false. print "inner false". end then if. end if. then if previous is true. print "outer true". end then if.'
        self.assertEqual(self.run_code(source)[0],['inner false','outer true'])

    def test_nested_conditions_in_then_do_not_change_saved_outer_condition(self):
        source='if true. end if. then if previous is true. if false. end if. end then if. then if previous is true. print "preserved". end then if.'
        self.assertEqual(self.run_code(source)[0],['preserved'])

    def test_missing_previous_and_unrelated_function_scope_are_clear_errors(self):
        for source in ('then if previous is true. end then if.',
                       'if true. end if. function f(). then if previous is true. end then if. end function. call f().'):
            with self.assertRaises(DeltaTextError) as caught:self.run_code(source)
            self.assertEqual(caught.exception.code,'DT2401')

    def test_then_can_use_was_without_any_previous_ordinary_condition(self):
        source='let Health=100. set Health=75. then if Health was changed. local let medicine="ready". print medicine. end then if.'
        out,engine=self.run_code(source);self.assertEqual(out,['ready']);self.assertIsNone(engine.scope.lookup('medicine'))

    def test_optional_trailing_then_and_periodless_headers(self):
        source='let n=0\nwhile n<1 then\nset n=n+1\nend while\nif n==1 then\nprint "ordinary"\nelse if false then\nend if\nthen if previous is true then\nprint "continued"\nend then if'
        self.assertEqual(self.run_code(source)[0],['ordinary','continued'])

    def test_then_statement_after_newline_is_not_consumed_as_optional_suffix(self):
        source='if true\nif false\nend if\nthen if previous is false\nprint "nested"\nend then if\nend if'
        self.assertEqual(self.run_code(source)[0],['nested'])

    def test_legacy_contextual_names_are_preserved(self):
        source='let previous=false. let then=1. if previous is false. print then. end if. then if previous is true. print "condition result". end then if.'
        self.assertEqual(self.run_code(source)[0],['1','condition result'])

    def test_missing_and_wrong_endings_have_safe_previews(self):
        from deltatext.diagnostics import analyze,apply_fix
        for source in ('then if true. print 1.','then if true. print 1. end if.'):
            issue=analyze(source)[0]
            self.assertEqual(issue['code'],'DT1003');self.assertTrue(issue['fixes'])
            compile_source(apply_fix(source,issue['fixes'][0]))

    def test_new_scope_blocks_preserve_parser_depth_limit_and_strict_booleans(self):
        with self.assertRaises(DeltaTextError):compile_source('then if true. '*65+'end then if. '*65)
        with self.assertRaises(DeltaTextError):self.run_code('then if "yes". end then if.')


class ThenDoTests(unittest.TestCase):
    run_code=ThenIfTests.run_code

    def test_successful_previous_condition_runs_multiple_actions(self):
        source='if true. end if. then do. print "medic". print "dispatch". end then do.'
        self.assertEqual(self.run_code(source)[0],['medic','dispatch'])

    def test_false_result_skips_body_and_consecutive_then_preserve_result(self):
        source='if false. else. end if. then do. print "skip". end then do. then if previous is false. print "still false". end then if.'
        self.assertEqual(self.run_code(source)[0],['still false'])

    def test_missing_previous_is_clear_diagnostic(self):
        with self.assertRaises(DeltaTextError) as caught:self.run_code('then do. print 1. end then do.')
        self.assertEqual(caught.exception.code,'DT2401')

    def test_local_scope_and_nested_conditions_do_not_overwrite_outer_result(self):
        source='if true. end if. then do. local let medicine=2. if false. end if. print medicine. end then do. then do. print "again". end then do.'
        out,engine=self.run_code(source);self.assertEqual(out,['2','again']);self.assertIsNone(engine.scope.lookup('medicine'))

    def test_then_do_is_equivalent_to_positive_previous_then_if(self):
        for result in ('true','false'):
            first=f'if {result}. end if. then do. print 42. end then do.'
            second=f'if {result}. end if. then if previous is true. print 42. end then if.'
            self.assertEqual(self.run_code(first)[0],self.run_code(second)[0])

    def test_periodless_syntax_and_legacy_variable_names(self):
        source='let do=42\nif true\nend if\nthen do\nprint do\nend then do'
        self.assertEqual(self.run_code(source)[0],['42'])

    def test_missing_then_do_ending_has_safe_preview(self):
        from deltatext.diagnostics import analyze,apply_fix
        issue=analyze('if true. end if. then do. print 1.')[0]
        self.assertEqual(issue['code'],'DT1003');self.assertIn('end then do',issue['suggestion'])
        compile_source(apply_fix('if true. end if. then do. print 1.',issue['fixes'][0]))


class CheckTests(unittest.TestCase):
    run_code=ThenIfTests.run_code

    def test_true_false_and_existing_boolean_operators(self):
        source='let Health=25. check if Health<50 and not false,store in injured. print injured. check if Health==100 or false,store in injured. print injured.'
        self.assertEqual(self.run_code(source)[0],['true','false'])

    def test_condition_runs_once(self):
        source='let count=0. function once(). set count=count+1. return true. end function. check if once(),store in result. print result,count.'
        self.assertEqual(self.run_code(source)[0],['true 1'])

    def test_was_conditions_and_all_scoped_destinations(self):
        source='global let Health=100. global let result=false. global set Health=75. check if Health was changed,store in result. print result. if true. local let result=false. check if Health was changed,store in result. print result. end if. print result.'
        self.assertEqual(self.run_code(source)[0],['true','true','true'])

    def test_permanent_destination_is_checked_before_condition_side_effects(self):
        engine=Interpreter(output_fn=lambda text:None)
        engine.run('let count=0. plet result=false. function sideeffect(). set count=count+1. return true. end function.')
        with self.assertRaises(DeltaTextError):engine.run('check if sideeffect(),store in result.')
        self.assertEqual(engine.scope.lookup('count').value,0)

    def test_check_does_not_replace_previous_ordinary_result(self):
        source='if true. end if. check if false,store in result. then do. print "still true". end then do. check if previous is true,store in result. print result.'
        self.assertEqual(self.run_code(source)[0],['still true','true'])

    def test_check_supports_all_implemented_history_forms(self):
        source='let x=1. set x=2. function f(). end function. call f(). print "ready". check if "ready" was printed and x was changed and f was called and x was created,store in allgood. print allgood.'
        self.assertEqual(self.run_code(source)[0],['ready','true'])

    def test_missing_keywords_comma_and_unnecessary_end_have_valid_repairs(self):
        from deltatext.diagnostics import analyze,apply_fix
        for source in ('check true,store in result.','check if true store in result.','check if true,store in result. end check.'):
            issue=analyze(source)[0]
            self.assertEqual(issue['code'],'DT2406');self.assertTrue(issue['fixes'])
            compile_source(apply_fix(source,issue['fixes'][0]))

    def test_property_and_index_destinations_are_not_mistaken_for_missing_period(self):
        for destination in ('hero.health','items[0]'):
            with self.assertRaises(DeltaTextError) as caught:compile_source(f'check if true,store in {destination}.')
            self.assertEqual(caught.exception.code,'DT2406')

    def test_strict_boolean_result_and_missing_destination(self):
        with self.assertRaises(DeltaTextError):self.run_code('check if 1,store in result.')
        with self.assertRaises(DeltaTextError) as caught:compile_source('check if true.')
        self.assertEqual(caught.exception.code,'DT2406')

    def test_optional_then_periods_multiline_condition_and_contextual_name(self):
        source='let check=42\ncheck if (\n1<2\nand true\n) then,store in result\nprint check,result'
        self.assertEqual(self.run_code(source)[0],['42 true'])
