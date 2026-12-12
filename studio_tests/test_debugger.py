import tempfile
import unittest
from deltatext_studio.execution import ProgramRunner
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class DebuggerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.events = []
        self.runner = ProgramRunner()
        self.runner.event_received.connect(self.events.append)
        self.addCleanup(self.runner.shutdown)

    def paused(self):
        return [event for event in self.events if event['kind']=='paused']

    def start(self, source, **options):
        self.runner.start({'mode':'debug', 'source':source, 'filename':'debug.dt',
                           'directory':self.directory.name, 'max_steps':1_000_000_000, **options})
        wait_until(lambda: bool(self.paused()))

    def test_step_breakpoint_resume_and_permanent_values(self):
        source = 'plet limit = 2.\nset count = 0.\nrepeat limit times.\nset count = count plus 1.\nend repeat.\nprint(count).'
        self.start(source, breakpoints=[4])
        self.assertEqual(self.paused()[-1]['line'], 1)
        self.runner.debug_command('step')
        wait_until(lambda: len(self.paused())==2)
        self.assertEqual(self.paused()[-1]['variables'][0], {'name':'limit','type':'integer','value':'2','permanent':True})
        self.runner.debug_command('resume')
        wait_until(lambda: len(self.paused())==3)
        self.assertEqual(self.paused()[-1]['line'], 4)
        self.runner.debug_command('breakpoints', lines=[])
        self.runner.debug_command('resume')
        wait_until(lambda: not self.runner.active)
        self.assertIn({'kind':'output','text':'2'}, self.events)

    def test_pause_and_stop_an_empty_loop(self):
        self.start('while true. end while.')
        self.runner.debug_command('resume')
        wait_until(lambda: any(event['kind']=='resumed' for event in self.events))
        self.runner.debug_command('pause')
        wait_until(lambda: len(self.paused())>=2)
        self.runner.stop()
        wait_until(lambda: not self.runner.active)
        self.assertTrue(any(event.get('text')=='Program stopped.' for event in self.events))

    def test_input_inside_debugging_uses_gui_protocol(self):
        self.start('ask "Name?", store in name. print(name).')
        self.runner.debug_command('resume')
        wait_until(lambda: any(event['kind']=='input' for event in self.events))
        self.runner.send_input('Marcus')
        wait_until(lambda: not self.runner.active)
        self.assertIn({'kind':'output', 'text':'Marcus'}, self.events)

    def test_debugger_does_not_bypass_constants(self):
        self.start('pset limit = 2. set limit = 3.')
        self.runner.debug_command('resume')
        wait_until(lambda: not self.runner.active)
        error = next(event for event in self.events if event['kind']=='error')
        self.assertEqual(error['diagnostic']['code'], 'DT2002')
