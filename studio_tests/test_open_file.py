import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from deltatext.diagnostics import analyze
from deltatext.stdlib.files import FileProblem
from deltatext_studio.intelligence import completions
from deltatext_studio.syntax import spans
from deltatext_studio.academy_worker import ExerciseFiles
from deltatext_studio.worker import run_request


class OpenIntegrationTests(unittest.TestCase):
    def test_completion_and_existing_syntax_colors(self):
        entries,_,_=completions('op',2)
        self.assertIn('Windows',next(x.description for x in entries if x.label=='open'))
        entries,_,_=completions('open ',5)
        self.assertEqual(entries[0].label,'file')
        self.assertIn(('open','command'),[( 'open file "notes.txt"'[a:b],kind) for a,b,kind in spans('open file "notes.txt"')])

    def test_live_notepad_example_is_valid(self):
        source=(Path(__file__).resolve().parents[1]/'examples/make/Open Notepad.dt').read_text()
        self.assertEqual(analyze(source,live=True),[])

    def test_academy_cannot_launch_applications(self):
        with tempfile.TemporaryDirectory() as folder:
            files=ExerciseFiles(folder);(Path(folder).resolve()/'notes.txt').touch()
            with patch('deltatext.stdlib.files.os.startfile',create=True) as launch:
                with self.assertRaisesRegex(FileProblem,'regular Studio editor'):files.perform('open','notes.txt')
                launch.assert_not_called()

    def test_worker_launches_once_and_keeps_source_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder).resolve()/'notepad.exe';path.touch();events=[]
            source='if true\nend if\nthen do\nopen file "notepad.exe"\nend then do'
            with patch('deltatext.stdlib.files.os.startfile',create=True) as launch:
                code=run_request({'source':source,'filename':'demo.dt','directory':folder,'protected':[str(path)]},lambda:None,events.append)
                launch.assert_called_once_with(str(path),'open')
            self.assertEqual(code,0);self.assertTrue(next(e for e in events if e['kind']=='done')['success'])
            self.assertFalse([e for e in events if e['kind']=='output'])
