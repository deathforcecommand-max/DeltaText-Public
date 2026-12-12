import unittest
from deltatext.runtime import Interpreter
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError


class PrintedHistoryTests(unittest.TestCase):
    def run_code(self,source,**options):
        output=[];engine=Interpreter(output_fn=output.append,**options).run(source)
        return output,engine

    def test_exact_text_and_negated_skipped_print(self):
        source='print "Discount ready". if "Discount ready" was printed. print "yes". end if. if false. print "skipped". end if. if "skipped" was not printed. print "no". end if.'
        self.assertEqual(self.run_code(source)[0],['Discount ready','yes','no'])

    def test_actual_formatted_values_and_internal_newlines(self):
        source='print "Health",100. print "a\\nb". print "Health 100" was printed, "Health" was not printed, "a\\nb" was printed.'
        self.assertEqual(self.run_code(source)[0],['Health 100','a\nb','true true true'])

    def test_comparisons_boolean_short_circuit_and_else_if(self):
        source='print "ready". if false. else if "ready" was printed and 2==2. print true. end if. if false and missing was printed. end if.'
        self.assertEqual(self.run_code(source)[0],['ready','true'])

    def test_text_is_not_a_boolean_without_historical_operator(self):
        with self.assertRaises(DeltaTextError):self.run_code('if "printed text". end if.')
        with self.assertRaises(DeltaTextError) as caught:self.run_code('if 100 was printed. end if.')
        self.assertEqual(caught.exception.code,'DT2403')

    def test_function_output_counts_but_input_prompts_do_not(self):
        source='function say(). print "from function". end function. call say(). ask "prompt only",store in answer. print "from function" was printed,"prompt only" was printed.'
        self.assertEqual(self.run_code(source,input_fn=lambda prompt:'ok')[0],['from function','true false'])

    def test_output_history_limit_is_an_error_not_a_false_result(self):
        engine=Interpreter(output_fn=lambda value:None);engine.history.MAX_OUTPUTS=1
        engine.run('print "a". print "b".')
        with self.assertRaises(DeltaTextError) as caught:engine.run('if "b" was printed. end if.')
        self.assertEqual(caught.exception.code,'DT4001')

    def test_contextual_words_and_unsupported_future_actions(self):
        self.assertEqual(self.run_code('let was="data". print was. print was was printed.')[0],['data','true'])
        for action in ('clicked','moved','answered'):
            with self.assertRaises(DeltaTextError) as caught:compile_source(f'if hero was {action}. end if.')
            self.assertEqual(caught.exception.code,'DT2402')

    def test_session_reuse_persists_but_fresh_interpreters_do_not(self):
        out,engine=self.run_code('print "old".')
        engine.run('print "old" was printed.')
        self.assertEqual(out,['old','true'])
        self.assertEqual(self.run_code('print "old" was printed.')[0],['false'])


class ChangedHistoryTests(unittest.TestCase):
    run_code=PrintedHistoryTests.run_code

    def test_initial_creation_identical_assignment_and_real_change(self):
        source='let Health=100. print Health was changed. set Health=100. print Health was not changed. set Health=75. print Health was changed,Health was changed.'
        self.assertEqual(self.run_code(source)[0],['false','true','true true'])

    def test_failed_assignments_do_not_change_history(self):
        source='plet fixed=1. try. set fixed=2. catch problem. end try. print fixed was changed.'
        self.assertEqual(self.run_code(source)[0],['false'])

    def test_local_binding_identity_and_global_history_are_separate(self):
        source='global let Health=100. global set Health=75. if true. local let Health=50. print Health was changed. local set Health=25. print Health was changed. end if. print Health was changed.'
        self.assertEqual(self.run_code(source)[0],['false','true','true'])

    def test_repeated_function_locals_start_with_fresh_history(self):
        source='function f(). local let x=1. print x was changed. local set x=2. print x was changed. end function. call f(). call f().'
        self.assertEqual(self.run_code(source)[0],['false','true','false','true'])

    def test_table_property_creation_and_updates_and_deletion(self):
        source='let hero=table(). set hero.health=100. print hero.health was changed. set hero.health=100. print hero.health was changed. set hero.health=75. call remove(hero,"health"). print hero.health was changed.'
        self.assertEqual(self.run_code(source)[0],['false','false','true'])

    def test_list_alias_and_table_alias_mutations(self):
        source='let items=[1]. let alias=items. call push(items,2). print alias was changed. let hero=table(). set hero.health=100. let other=hero. print other was changed. set hero.health=50. print other was changed.'
        self.assertEqual(self.run_code(source)[0],['true','false','true'])

    def test_unknown_and_expired_bindings_and_invalid_targets_are_clear_errors(self):
        for source,code in (('print missing was changed.','DT2404'),
                            ('if true. local let hidden=1. end if. print hidden was changed.','DT2303'),
                            ('let t=table(). print t.missing was changed.','DT2404'),
                            ('let items=[1]. print items[0] was changed.','DT2404')):
            with self.subTest(source=source),self.assertRaises(DeltaTextError) as caught:self.run_code(source)
            self.assertEqual(caught.exception.code,code)

    def test_history_reference_never_runs_a_target_function(self):
        engine=Interpreter(output_fn=lambda text:None)
        engine.run('let count=0. function target(). set count=count+1. return table(). end function.')
        with self.assertRaises(DeltaTextError):engine.run('print target().health was changed.')
        self.assertEqual(engine.scope.lookup('count').value,0)


class CalledHistoryTests(unittest.TestCase):
    run_code=PrintedHistoryTests.run_code

    def test_successful_call_and_negation_do_not_execute_target(self):
        source='let count=0. function heal(). set count=count+1. end function. print heal was not called. call heal(). print heal was called,heal was called,count.'
        self.assertEqual(self.run_code(source)[0],['true','true true 1'])

    def test_failed_and_skipped_calls_are_not_counted(self):
        source='function bad(). print "before failure". return 1/0. end function. function skipped(). end function. try. call bad(). catch problem. end try. if false. call skipped(). end if. print bad was called,skipped was called,"before failure" was printed.'
        self.assertEqual(self.run_code(source)[0],['before failure','false false true'])

    def test_any_completed_recursive_invocation_qualifies(self):
        source='function recurse(n). if n==0. return 0. end if. return recurse(n-1). end function. call recurse(4). print recurse was called.'
        self.assertEqual(self.run_code(source)[0],['true'])

    def test_aliases_follow_function_identity(self):
        source='function heal(). end function. let alias=heal. call alias(). print heal was called,alias was called.'
        self.assertEqual(self.run_code(source)[0],['true true'])

    def test_imported_functions_and_module_boundaries(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            Path(directory,'helper.dt').write_text('global let x=1. function heal(). global set x=2. end function.')
            source='let x=100. import "helper.dt" as h. print h.heal was called. call h.heal(). print h.heal was called,h.x was changed,x was changed.'
            self.assertEqual(self.run_code(source,base_directory=directory)[0],['false','true true false'])

    def test_builtin_completion_is_checked_after_return_validation(self):
        source='import math. print math.sqrt was called. try. call math.sqrt(-1). catch problem. end try. print math.sqrt was called. print math.sqrt(9). print math.sqrt was called.'
        self.assertEqual(self.run_code(source)[0],['false','false','3','true'])

    def test_unknown_nonfunctions_and_call_syntax_are_errors_without_side_effects(self):
        for source in ('print missing was called.','let x=1. print x was called.'):
            with self.assertRaises(DeltaTextError) as caught:self.run_code(source)
            self.assertEqual(caught.exception.code,'DT2404')
        engine=Interpreter(output_fn=lambda text:None)
        engine.run('let count=0. function heal(). set count=count+1. end function.')
        with self.assertRaises(DeltaTextError):engine.run('print heal() was called.')
        self.assertEqual(engine.scope.lookup('count').value,0)


class CreatedHistoryTests(unittest.TestCase):
    run_code=PrintedHistoryTests.run_code

    def test_unknown_valid_name_is_false_then_successful_creation_is_true(self):
        source='print soldier was created. create table named soldier. print soldier was created,missing was not created.'
        self.assertEqual(self.run_code(source)[0],['false','true true'])

    def test_skipped_and_failed_creations_do_not_count(self):
        source='if false. let skipped=1. end if. try. let failed=1/0. catch problem. end try. print skipped was created,failed was created.'
        self.assertEqual(self.run_code(source)[0],['false false'])

    def test_local_binding_creation_does_not_leak_to_outer_name(self):
        source='if true. local let hidden=1. print hidden was created. end if. print hidden was created.'
        self.assertEqual(self.run_code(source)[0],['true','false'])

    def test_table_property_creation_survives_removal_and_tracks_owner_identity(self):
        source='let first=table(). let second=table(). set first.health=100. call remove(first,"health"). print first.health was created,second.health was created.'
        self.assertEqual(self.run_code(source)[0],['true false'])

    def test_unknown_parent_and_missing_nested_property_are_false(self):
        source='print soldier.health was not created. let t=table(). print t.missing.child was created.'
        self.assertEqual(self.run_code(source)[0],['true','false'])

    def test_functions_lists_and_module_exports_can_be_created_bindings(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            Path(directory,'helper.dt').write_text('local let secret=2. function f(). end function.')
            source='let items=[1]. function heal(). end function. import "helper.dt" as h. import math. print items was created,heal was created,h.secret was created,h.missing was created,math.sqrt was created.'
            self.assertEqual(self.run_code(source,base_directory=directory)[0],['true true true false true'])

    def test_creation_query_does_not_emit_false_undefined_warning(self):
        from deltatext.diagnostics import analyze
        self.assertEqual(analyze('if missing was not created. print "not yet". end if.'),[])

    def test_invalid_targets_and_module_keys_are_diagnostics_not_host_crashes(self):
        for source in ('print "soldier" was created.','let number=1. print number.child was created.',
                       'import math. print math[[]] was created.','import math. print math[[]].'):
            with self.subTest(source=source),self.assertRaises(DeltaTextError):self.run_code(source)
