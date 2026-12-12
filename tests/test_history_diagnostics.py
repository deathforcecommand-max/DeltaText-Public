import unittest
from deltatext.compiler import compile_source
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext.diagnostics import analyze,apply_fix


class HistoricalDiagnosticsTests(unittest.TestCase):
    def test_computed_targets_and_hidden_calls_are_rejected_before_execution(self):
        for target in ('(1+2)','f()','hero[f()]','hero[1+f()]'):
            for action in ('changed','created','called'):
                output=[]
                with self.assertRaises(DeltaTextError) as caught:
                    Interpreter(output_fn=output.append).run(f'print "must not run". if {target} was {action}. end if.')
                self.assertEqual(output,[])
                self.assertEqual(caught.exception.code,'DT2404')

    def test_safe_extra_clause_removals_preview_and_compile(self):
        for source in ('global let Health=100,store in Health.',
                       'local set Health=100,store in Health.',
                       'then if true,store in answer. end then if.',
                       'check if true,store in answer,store in answer.'):
            issue=analyze(source)[0]
            self.assertEqual(issue['code'],'DT1016')
            self.assertEqual(len(issue['fixes']),1)
            compile_source(apply_fix(source,issue['fixes'][0]))

    def test_conflicting_check_destinations_do_not_offer_guessed_removal(self):
        issue=analyze('check if true,store in one,store in two.')[0]
        self.assertEqual(issue['fixes'],[])
