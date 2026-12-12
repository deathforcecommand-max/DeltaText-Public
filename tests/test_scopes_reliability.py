import gc
import tempfile
import unittest
import weakref
from pathlib import Path
from deltatext.cli import repl
from deltatext.runtime import Interpreter
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError


class ScopeHistoryReliabilityTests(unittest.TestCase):
    def test_console_persists_and_reset_clears_all_history_and_previous(self):
        lines=iter(['global let x=1','set x=2','print "ready"','if true','end if',
                    'then do','print x was changed','end then do',
                    'check if "ready" was printed,store in seen','print seen',
                    ':reset','print x was created','print "ready" was printed',
                    'then do','print "must skip"','end then do',':quit'])
        output=[];errors=[]
        self.assertEqual(repl(input_fn=lambda prompt:next(lines),output_fn=output.append,error_fn=errors.append),0)
        self.assertEqual([line for line in output if line in ('true','false')],['true','true','false','false'])
        self.assertEqual(len(errors),1);self.assertIn('DT2401',errors[0]);self.assertNotIn('must skip',output)

    def test_module_previous_is_separate_from_program_and_function(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'helper.dt').write_text('if false. end if. then if previous is false. global let moduleResult=true. end then if.')
            output=[];Interpreter(base_directory=folder,output_fn=output.append).run(
                'if true. end if. import "helper.dt" as h. then do. print h.moduleResult. end then do.')
            self.assertEqual(output,['true'])

    def test_repeated_independent_runs_release_scopes_and_history(self):
        references=[]
        for _ in range(40):
            engine=Interpreter(output_fn=lambda text:None)
            engine.run('global let x=1. set x=2. if true. local let t=table(). set t.x=1. end if. then do. print "ok". end then do.')
            references.extend((weakref.ref(engine),weakref.ref(engine.scope),weakref.ref(engine.history)))
        del engine;gc.collect()
        self.assertTrue(all(ref() is None for ref in references))

    def test_historical_expressions_and_then_still_obey_depth_and_step_limits(self):
        with self.assertRaises(DeltaTextError):compile_source('check if '+'not '*130+'x was created,store in result.')
        with self.assertRaises(DeltaTextError) as caught:
            Interpreter(max_steps=20,output_fn=lambda text:None).run('if true. end if. then do. while true. local let x=1. end while. end then do.')
        self.assertEqual(caught.exception.code,'DT4001')

    def test_print_and_property_character_caps_are_explicit_errors(self):
        engine=Interpreter(output_fn=lambda text:None);engine.history.MAX_OUTPUT_CHARACTERS=2
        engine.run('print "abc".')
        with self.assertRaises(DeltaTextError) as caught:engine.run('print "abc" was printed.')
        self.assertEqual(caught.exception.code,'DT4001')
        engine=Interpreter(output_fn=lambda text:None);engine.history.MAX_PROPERTY_CHARACTERS=2
        engine.run('let t=table(). set t.longname=1.')
        with self.assertRaises(DeltaTextError) as caught:engine.run('print t.longname was created.')
        self.assertEqual(caught.exception.code,'DT4001')
