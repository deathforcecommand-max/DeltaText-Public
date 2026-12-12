import gc
import unittest
import weakref
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext.lexer import Token


class ActionHistoryTests(unittest.TestCase):
    def engine(self,source,**options):
        return Interpreter(output_fn=lambda text:None,**options).run(source)

    def test_prints_are_formatted_exactly_and_skips_do_not_count(self):
        engine=self.engine('print "Health",100. if false. print "skipped". end if. print "a\\nb".')
        self.assertEqual(engine.history.outputs,{'Health 100','a\nb'})
        self.assertFalse(engine.history.printed('Health'))

    def test_failed_output_does_not_count(self):
        def fail(text):raise OSError('Closed output')
        engine=Interpreter(output_fn=fail)
        with self.assertRaises(OSError):engine.run('print "not completed".')
        self.assertEqual(engine.history.outputs,set())

    def test_same_value_assignments_do_not_change_creation_flag(self):
        engine=self.engine('let x=1. set x=1. set x=1.0.')
        binding=engine.scope.lookup('x')
        self.assertTrue(binding.created);self.assertFalse(engine.history.binding_changed(binding))
        engine.run('set x=2.')
        self.assertTrue(engine.history.binding_changed(binding))

    def test_failed_permanent_assignment_is_not_a_change(self):
        engine=self.engine('plet x=1.')
        with self.assertRaises(DeltaTextError):engine.run('set x=2.')
        self.assertFalse(engine.history.binding_changed(engine.scope.lookup('x')))

    def test_aliases_observe_only_mutations_since_their_binding_was_created(self):
        engine=self.engine('let t=table(). set t.x=1. let alias=t.')
        self.assertTrue(engine.history.binding_changed(engine.scope.lookup('t')))
        self.assertFalse(engine.history.binding_changed(engine.scope.lookup('alias')))
        engine.run('set t.x=2.')
        self.assertTrue(engine.history.binding_changed(engine.scope.lookup('alias')))
        self.assertTrue(engine.history.property_fact(engine.scope.lookup('t').value,'x','changed'))

    def test_property_creation_is_not_change_and_deletion_keeps_history(self):
        engine=self.engine('let t=table(). set t.x=1.')
        table=engine.scope.lookup('t').value
        self.assertTrue(engine.history.property_fact(table,'x','created'))
        self.assertFalse(engine.history.property_fact(table,'x','changed'))
        engine.run('set t.x=1. call remove(t,"x").')
        self.assertNotIn('x',table)
        self.assertTrue(engine.history.property_fact(table,'x','created'))
        self.assertTrue(engine.history.property_fact(table,'x','changed'))

    def test_list_mutations_and_builtin_calls_are_tracked(self):
        engine=self.engine('let items=[1]. call push(items,2).')
        self.assertTrue(engine.history.binding_changed(engine.scope.lookup('items')))
        self.assertTrue(engine.builtins['push'].called)
        self.assertFalse(engine.builtins['remove'].called)

    def test_successful_recursive_calls_and_failed_calls(self):
        engine=self.engine('function f(n). if n==0. return 1. end if. return f(n-1). end function. function bad(). return 1/0. end function. call f(3).')
        self.assertTrue(engine.scope.lookup('f').value.called)
        with self.assertRaises(DeltaTextError):engine.run('call bad().')
        self.assertFalse(engine.scope.lookup('bad').value.called)

    def test_previous_conditions_respect_nested_scope_and_else_result(self):
        engine=self.engine('if true. if false. print "skip". end if. end if.')
        self.assertIs(engine.history.previous(engine.scope),True)
        engine.run('if false. else if false. else. if true. end if. end if.')
        self.assertIs(engine.history.previous(engine.scope),False)

    def test_limits_preserve_old_programs_but_checks_never_guess(self):
        engine=Interpreter(output_fn=lambda text:None)
        engine.history.MAX_OUTPUTS=2
        engine.run('print "a". print "b". print "c".')
        self.assertEqual(len(engine.history.outputs),2)
        with self.assertRaises(DeltaTextError) as caught:engine.history.printed('c')
        self.assertEqual(caught.exception.code,'DT4001')
        engine.history.MAX_PROPERTY_FACTS=1
        engine.run('let t=table(). set t.a=1. set t.b=2.')
        self.assertEqual(engine.scope.lookup('t').value['b'],2)
        with self.assertRaises(DeltaTextError):engine.history.property_fact(engine.scope.lookup('t').value,'b','created')

    def test_expired_local_tables_are_not_retained_by_history(self):
        engine=self.engine('repeat 200 times. local let temp=table(). set temp.x=1. end repeat.')
        gc.collect()
        self.assertEqual(engine.history.properties,{})
        self.assertEqual(engine.history.property_count,0)
        self.assertEqual(engine.history.property_characters,0)

    def test_history_sessions_are_separate_and_reused_console_engine_persists(self):
        engine=self.engine('print "ready".')
        engine.run('let x=1.')
        self.assertTrue(engine.history.printed('ready'))
        self.assertFalse(Interpreter().history.printed('ready'))

    def test_rhs_cannot_bypass_freeze_or_resize_validation(self):
        source='let t=table(). function freezeit(). plet frozen=t. return 1. end function. set t.x=freezeit().'
        engine=Interpreter()
        with self.assertRaises(DeltaTextError):engine.run(source)
        self.assertNotIn('x',engine.scope.lookup('t').value)
        source='let items=[1]. function shrink(). call remove(items,0). return 2. end function. set items[0]=shrink().'
        with self.assertRaises(DeltaTextError):self.engine(source)
