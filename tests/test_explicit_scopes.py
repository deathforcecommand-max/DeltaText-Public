import tempfile
import unittest
from pathlib import Path
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext.compiler import compile_source


class GlobalScopeTests(unittest.TestCase):
    def run_code(self,source,**options):
        output=[]; engine=Interpreter(output_fn=output.append,**options).run(source)
        return output,engine

    def test_mutable_aliases_and_optional_periods(self):
        for create in ('let','set'):
            for update in ('let','set'):
                source=f'global {create} Health=100\nglobal {update} Health=75\nprint Health'
                self.assertEqual(self.run_code(source)[0],['75'])

    def test_permanent_aliases_respect_all_updates(self):
        for create in ('plet','pset'):
            for update in ('let','set','plet','pset'):
                engine=Interpreter()
                engine.run(f'global {create} Health=100.')
                with self.assertRaisesRegex(DeltaTextError,'permanent'):engine.run(f'global {update} Health=75.')
                self.assertEqual(engine.scope.lookup('Health').value,100)

    def test_permanent_declaration_requires_new_root_name(self):
        with self.assertRaisesRegex(DeltaTextError,'already exists'):self.run_code('let x=1. global plet x=2.')

    def test_function_parameter_does_not_hide_global_assignment_target(self):
        source='global let Health=100. function heal(Health). global set Health=75. print Health. end function. call heal(10). print Health.'
        self.assertEqual(self.run_code(source)[0],['10','75'])

    def test_global_permanent_checked_before_input(self):
        calls=[]
        with self.assertRaises(DeltaTextError):self.run_code('global plet x=1. function f(x). global set x=input(). end function. call f(2).',input_fn=lambda p:calls.append(p))
        self.assertEqual(calls,[])

    def test_module_global_is_not_callers_global(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory,'helper.dt').write_text('global let x=10. function f(). global set x=20. return x. end function.')
            out,_=self.run_code('global let x=100. import "helper.dt" as h. print h.f(),x,h.x.',base_directory=directory)
            self.assertEqual(out,['20 100 20'])

    def test_global_property_target_uses_root_but_keys_and_values_use_local_lookup(self):
        source='global let hero=table(). function change(hero,key). global set hero[key]=hero. end function. call change(50,"health"). print hero.health.'
        self.assertEqual(self.run_code(source)[0],['50'])

    def test_unknown_global_property_base_has_specific_error(self):
        with self.assertRaises(DeltaTextError) as caught:self.run_code('global set missing.health=10.')
        self.assertEqual(caught.exception.code,'DT2302')

    def test_missing_assignment_keyword_is_specific(self):
        with self.assertRaises(DeltaTextError) as caught:compile_source('global Health=100.')
        self.assertEqual(caught.exception.code,'DT2301')

    def test_new_word_can_still_name_existing_variables_and_properties(self):
        self.assertEqual(self.run_code('let global=2. let hero=table(). set hero.global=3. print global,hero.global.')[0],['2 3'])

    def test_instances_are_isolated_and_same_instance_stays_persistent(self):
        first=Interpreter();first.run('global let x=1.')
        first.run('global set x=2.')
        self.assertEqual(first.scope.lookup('x').value,2)
        self.assertIsNone(Interpreter().scope.lookup('x'))


class LocalScopeTests(unittest.TestCase):
    run_code=GlobalScopeTests.run_code
    def test_conditional_local_and_global_example(self):
        source='global let Health=100. if Health is 100. local let damage=25. global set Health=Health-damage. print damage. end if. print Health.'
        out,engine=self.run_code(source)
        self.assertEqual(out,['25','75']); self.assertIsNone(engine.scope.lookup('damage'))

    def test_local_shadows_and_restores_global_in_each_branch(self):
        for condition in ('true','false'):
            source=f'global let x=100. if {condition}. local let x=50. print x. else. local set x=25. print x. end if. print x.'
            self.assertEqual(self.run_code(source)[0],[('50' if condition=='true' else '25'),'100'])

    def test_nested_explicit_locals_shadow_parent_and_plain_set_updates_parent_local(self):
        source='let x=100. if true. local let x=50. if true. set x=40. end if. if true. local let x=20. print x. end if. print x. end if. print x.'
        self.assertEqual(self.run_code(source)[0],['20','40','100'])

    def test_plain_declarations_still_leak_from_blocks_as_before(self):
        source='if true. let x=1. end if. repeat 2 times. set y=2. end repeat. print x,y.'
        self.assertEqual(self.run_code(source)[0],['1 2'])

    def test_each_loop_iteration_gets_fresh_explicit_locals(self):
        source='repeat 3 times. local plet n=1. print n. end repeat. while false. local let skipped=1. end while. for each x in [1,2]. local pset item=x. print item. end for.'
        out,engine=self.run_code(source)
        self.assertEqual(out,['1','1','1','1','2'])
        for name in ('n','skipped','item'):self.assertIsNone(engine.scope.lookup(name))
        self.assertEqual(engine.scope.lookup('x').value,2)

    def test_function_local_shadows_permanent_global_and_does_not_escape(self):
        source='global plet x=100. function f(). local let x=20. set x=30. return x. end function. print f(),x.'
        self.assertEqual(self.run_code(source)[0],['30 100'])

    def test_local_permanent_aliases_cannot_be_changed(self):
        for declaration in ('plet','pset'):
            for update in ('let','set','plet','pset'):
                with self.assertRaisesRegex(DeltaTextError,'permanent'):
                    self.run_code(f'if true. local {declaration} x=1. local {update} x=2. end if.')

    def test_expired_local_read_has_specific_diagnostic(self):
        with self.assertRaises(DeltaTextError) as caught:self.run_code('if true. local let damage=25. end if. print damage.')
        self.assertEqual(caught.exception.code,'DT2303')

    def test_top_level_local_lives_in_program_scope_and_new_instances_do_not_share_it(self):
        out,engine=self.run_code('local let x=1. local set x=2. print x.')
        self.assertEqual(out,['2']); self.assertEqual(engine.scope.lookup('x').value,2)
        self.assertIsNone(Interpreter().scope.lookup('x'))

    def test_try_and_managed_blocks_release_locals_even_on_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            source='try. local let hidden=1. print 1/0. catch problem. local let explanation=problem.message. print "caught". end try. with open "x.txt" for writing as file. local let line="ok". write line to file. end with.'
            out,engine=self.run_code(source,base_directory=directory)
            self.assertEqual(out,['caught']);self.assertEqual(Path(directory,'x.txt').read_text(),'ok')
            for name in ('hidden','explanation','line'):self.assertIsNone(engine.scope.lookup(name))

    def test_closures_keep_needed_locals_but_other_local_bindings_are_released(self):
        import gc,weakref
        refs=[]
        class Observed(Interpreter):
            def assign(self,token,name,value,permanent=False,mode=None):
                binding=super().assign(token,name,value,permanent,mode)
                if mode=='local':refs.append(weakref.ref(binding))
                return binding
        engine=Observed(output_fn=lambda value:None)
        engine.run('repeat 10 times. local let temp=table(). end repeat.')
        gc.collect();self.assertTrue(all(ref() is None for ref in refs))
        self.assertEqual(self.run_code('if true. local let secret=42. function get(). return secret. end function. end if. print get().')[0],['42'])

    def test_bare_return_before_new_scoped_statement_and_managed_alias_boundary(self):
        self.assertEqual(self.run_code('function f()\nreturn\nglobal let unreachable=1\nend function\nprint f()')[0],['null'])
        with tempfile.TemporaryDirectory() as directory:
            self.run_code('with open "x.txt" for writing as file\nwrite "ok" to file\nglobal let done=true\nend with',base_directory=directory)
            self.assertEqual(Path(directory,'x.txt').read_text(),'ok')


class ScopeDiagnosticTests(unittest.TestCase):
    def analyze(self,source):
        from deltatext.diagnostics import analyze
        return analyze(source)

    def test_shadowing_is_a_warning_not_an_error_or_automatic_rename(self):
        source='global let Health=100.\nif true.\nlocal let Health=50.\nprint Health.\nend if.\nprint Health.'
        issues=self.analyze(source)
        self.assertEqual([(item['code'],item['severity'],item['line']) for item in issues],[('DT2304','warning',3)])
        self.assertIn('temporarily hides',issues[0]['explanation'])
        self.assertEqual(issues[0]['fixes'],[])

    def test_shadowing_permanent_global_is_allowed(self):
        issues=self.analyze('global plet x=100. if true. local let x=50. set x=40. end if. print x.')
        self.assertEqual([item['code'] for item in issues],['DT2304'])

    def test_parameter_update_is_not_misreported_as_shadowing(self):
        self.assertEqual(self.analyze('function f(value). local let value=2. return value. end function.'),[])

    def test_existing_function_local_is_updated_without_false_shadow_warning(self):
        self.assertEqual(self.analyze('function f(). let x=1. local let x=2. check if true,store in result. local set result=false. end function.'),[])
        issues=self.analyze('function f(). plet x=1. local let x=2. end function.')
        self.assertEqual([item['code'] for item in issues],['DT2002'])

    def test_nested_global_update_does_not_hide_local_permanence(self):
        issues=self.analyze('global let x=1. if true. local plet x=2. if true. global set x=3. end if. local set x=4. end if.')
        self.assertEqual([item['code'] for item in issues],['DT2304','DT2002'])

    def test_permanent_cannot_upgrade_mutable_diagnostic(self):
        self.assertEqual(self.analyze('let x=1. global plet x=2.')[0]['code'],'DT2002')

    def test_function_expired_local_read_and_name_memory_budget(self):
        engine=Interpreter(output_fn=lambda text:None)
        engine.run('function f(). local let gone=1. end function. call f().')
        with self.assertRaises(DeltaTextError) as caught:engine.run('print gone.')
        self.assertEqual(caught.exception.code,'DT2303')
        engine.scope.note_expired(['x'*(1024*1024+1)])
        self.assertLessEqual(engine.scope.expired_characters,1024*1024)

    def test_local_permanent_updates_warn_but_global_updates_use_root_binding(self):
        source='global let x=100. if true. local plet x=50. global set x=40. local set x=30. end if.'
        issues=self.analyze(source)
        self.assertEqual([item['code'] for item in issues],['DT2304','DT2002'])

    def test_expired_local_gets_beginner_explanation_without_fixes(self):
        issues=self.analyze('if true. local let damage=25. end if.\nprint damage.')
        self.assertEqual(issues[0]['code'],'DT2303');self.assertEqual(issues[0]['line'],2)
        self.assertEqual(issues[0]['fixes'],[])

    def test_loop_locals_are_not_advertised_as_visible_after_loop(self):
        self.assertEqual(self.analyze('repeat 2 times. local let x=1. end repeat. print x.')[0]['code'],'DT2303')

    def test_top_level_local_is_not_false_shadowing(self):
        self.assertEqual(self.analyze('local let x=1. local set x=2. print x.'),[])

    def test_function_local_shadowing_keeps_global_visible_after_function(self):
        issues=self.analyze('global plet x=1. function f(). local let x=2. return x. end function. print x.')
        self.assertEqual([item['code'] for item in issues],['DT2304'])
