import tempfile
import unittest
from deltatext.diagnostics import analyze
from deltatext_studio.intelligence import completions,open_blocks
from deltatext_studio.syntax import spans
from deltatext_studio.execution import ProgramRunner
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class ConditionChoiceStudioTests(unittest.TestCase):
    def test_completion_explains_or_and_offers_runnable_example(self):
        entries,_,_=completions('or',2)
        self.assertIn('either text choice',next(x.description for x in entries if x.label=='or'))
        entries,_,_=completions('if',2)
        example=next(x for x in entries if x.label=='if either answer')
        self.assertFalse([d for d in analyze('let answer="yes". '+example.insertion) if d['severity']=='error'])

    def test_existing_colors_and_block_detection(self):
        source='if lower(answer) is "yes", "y" or "no" and true\n'
        colored=[(source[a:b],kind) for a,b,kind in spans(source)]
        self.assertIn(('or','operator'),colored);self.assertIn(('and','operator'),colored)
        self.assertEqual(open_blocks(source),['if'])

    def test_live_diagnostics_accept_choices_and_keep_destination(self):
        source='let answer="no"\ncheck if lower(answer) is "yes", "no",store in accepted\nprint accepted'
        self.assertEqual(analyze(source,live=True),[])

    def test_worker_executes_choices_with_input(self):
        with tempfile.TemporaryDirectory() as directory:
            runner=ProgramRunner();events=[];runner.event_received.connect(events.append)
            try:
                runner.start({'source':'ask "Answer?",store in answer\nif lower(answer) is "yes" or "no"\nprint "matched"\nend if','filename':'choices.dt','directory':directory})
                wait_until(lambda:any(e['kind']=='input' for e in events))
                runner.send_input('NO')
                wait_until(lambda:not runner.active)
                self.assertIn({'kind':'output','text':'matched'},events)
                self.assertTrue(next(e for e in events if e['kind']=='done')['success'])
            finally:runner.shutdown()
