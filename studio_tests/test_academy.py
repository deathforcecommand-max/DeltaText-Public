import os,sys,json,time,tempfile,subprocess,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from deltatext.compiler import compile_source
from deltatext_studio.academy import AcademyWindow,Progress,ExerciseRunner
from deltatext_studio.academy_lessons import LESSONS,BY_ID
from deltatext_studio.academy_worker import evaluate,ExerciseFiles
from deltatext_studio.themes import default_theme
from deltatext_studio.hub import LibraryHub
from deltatext.stdlib.files import FileProblem

ROOT=Path(__file__).resolve().parents[1]


class AcademyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name).resolve()/'academy.json'
    def wait(self,condition,seconds=10):
        deadline=time.monotonic()+seconds
        while not condition() and time.monotonic()<deadline:self.app.processEvents();time.sleep(.01)
        self.assertTrue(condition(),'asynchronous exercise did not finish')
    def test_reviewed_lessons_examples_solutions_and_alternatives(self):
        self.assertEqual(len(LESSONS),24);self.assertEqual(len(BY_ID),24)
        self.assertTrue({'program','fill','fix','predict','logic','question','project'}<={lesson.kind for lesson in LESSONS})
        for lesson in LESSONS:
            with self.subTest(lesson=lesson.id):
                compile_source(lesson.example)
                self.assertEqual(len(lesson.hints),4)
                result=evaluate({'lesson':lesson.id,'source':lesson.solution})
                self.assertTrue(result['success'],result)
        self.assertTrue(evaluate({'lesson':'math','source':'let value=30\nprint value'})['success'])
        self.assertTrue(evaluate({'lesson':'intro','source':'print(text Hello end text).'})['success'])
    def test_restricted_imports_files_and_infinite_loops(self):
        for source in ('import gui.','import "other.dt".','write "bad" to file "../outside.txt".','import files. call files.write_text("C:/outside.txt","bad").','while true. print "loop". end while.'):
            result=evaluate({'lesson':'intro','source':source});self.assertFalse(result['success']);self.assertTrue(result['diagnostics'],result)
        self.assertFalse((Path(self.folder.name).resolve()/'outside.txt').exists())
        source='let message="x"\nrepeat 14 times\nset message=message+message\nend repeat\nprint message'
        self.assertFalse(evaluate({'lesson':'intro','source':source})['success'])
        with tempfile.TemporaryDirectory() as folder:
            files=ExerciseFiles(folder)
            for filename in ('..','../escape','C:\\escape','/tmp/escape','sub/file','\\\\server\\share'):
                with self.assertRaises(FileProblem):files.perform('write',filename,'bad')
            with self.assertRaises(FileProblem):files.perform('write','large.txt','x'*65537)
    def test_process_has_os_limits_and_accepts_real_solution(self):
        request=json.dumps({'lesson':'intro','source':'print "Hello"'})+'\n'
        result=subprocess.run([sys.executable,str(ROOT/'studio_launcher.py'),'--academy-worker'],input=request,capture_output=True,text=True,timeout=10,cwd=ROOT)
        self.assertEqual(result.returncode,0,result.stderr);self.assertTrue(json.loads(result.stdout)['success'],result.stdout)
        # A large allocation stress case must stop instead of stalling the parent.
        source='let values=list()\nrepeat 2000 times\ncall push(values,range(100000))\nend repeat'
        result=subprocess.run([sys.executable,str(ROOT/'studio_launcher.py'),'--academy-worker'],input=json.dumps({'lesson':'intro','source':source})+'\n',capture_output=True,text=True,timeout=10,cwd=ROOT)
        self.assertTrue(result.returncode!=0 or not json.loads(result.stdout)['success'])
        proof='from deltatext_studio.academy_worker import enforce_limits\nenforce_limits()\ntry:\n data=bytearray(300*1024*1024)\n print("unbounded")\nexcept MemoryError:\n print("limited")'
        result=subprocess.run([sys.executable,'-c',proof],capture_output=True,text=True,timeout=10,cwd=ROOT)
        self.assertEqual(result.stdout.strip(),'limited',result.stderr)
    def test_progress_persistence_revisit_and_reset(self):
        p=Progress(self.path);p.attempt('intro','print "Hello"',{'success':True,'diagnostics':[]});p.current='math';p.record('math')['hint']=2;p.save()
        p=Progress(self.path);self.assertTrue(p.record('intro')['completed']);self.assertEqual(p.current,'math');self.assertEqual(p.record('math')['hint'],2)
        p.attempt('intro','bad',{'success':False,'diagnostics':[{'code':'DT1001'}]});self.assertTrue(p.record('intro')['completed']);self.assertEqual(p.record('intro')['attempts'],2)
        p.reset();self.assertFalse(p.records);self.assertEqual(Progress(self.path).current,'intro')
    def test_workspace_hints_solutions_checks_and_stale_results(self):
        window=AcademyWindow(default_theme(),self.path);self.addCleanup(window.close)
        self.assertFalse(window.solution_revealed)
        for _ in range(5):window.hint()
        self.assertEqual(window.progress.record('intro')['hint'],4);self.assertFalse(window.solution_revealed)
        window.editor.setPlainText('print "Hello"');window.check();self.wait(lambda:window.check_button.isEnabled())
        self.assertTrue(window.progress.record('intro')['completed']);self.assertEqual(window.editor.toPlainText(),'print "Hello"')
        window.solution();self.assertTrue(window.solution_revealed)
        window.editor.setPlainText('while true\nprint "x"\nend while');window.check();window.step(1)
        for _ in range(20):self.app.processEvents();time.sleep(.005)
        self.assertEqual(window.progress.record('print')['attempts'],0)
    def test_theme_initialization_has_no_uncaught_qt_callback_errors(self):
        from unittest.mock import patch
        errors=[]
        with patch.object(sys,'excepthook',lambda *args:errors.append(args)):
            window=AcademyWindow(default_theme(),self.path)
            try:
                self.app.processEvents();window.apply_theme(default_theme());self.app.processEvents()
            finally:window.close();self.app.processEvents()
        self.assertEqual(errors,[])
    def test_parent_removes_temporary_files_after_worker_cancellation(self):
        runner=ExerciseRunner();runner.start('intro','while true\nend while');process=runner.process
        folder=Path(process.exercise_folder.name);self.assertTrue(folder.is_dir())
        runner.cancel();self.wait(lambda:not folder.exists())
    def test_back_to_hub_saves_answer_cancels_check_and_reopens_progress(self):
        hub=LibraryHub(Path(self.folder.name).resolve()/'settings.json');self.addCleanup(hub.close)
        hub.open_academy();window=hub.academy;hub.hide()
        window.editor.setPlainText('print "Hello"');window.check()
        window.home_button.click();self.app.processEvents()
        self.assertFalse(window.isVisible());self.assertTrue(hub.isVisible())
        self.assertIsNone(window.runner.process)
        saved=Progress(window.progress.path)
        self.assertEqual(saved.record('intro')['source'],'print "Hello"')
        hub.open_academy();self.assertTrue(window.isVisible())
        self.assertEqual(window.editor.toPlainText(),'print "Hello"')
    def test_every_example_runs_and_managed_files_remain_private(self):
        from deltatext.runtime import Interpreter
        for lesson in LESSONS:
            with self.subTest(lesson=lesson.id):
                e=Interpreter(base_directory=self.folder.name,input_fn=lambda prompt:'Ada',output_fn=lambda value:None)
                try:e.run(lesson.example)
                finally:
                    if hasattr(e,'gui_backend'):e.gui_backend.close()
                    if hasattr(e,'visual_backend'):e.visual_backend.close()
        result=evaluate({'lesson':'files','source':'with open "note.txt" for writing as handle\nwrite "Hello" to handle\nend with\nread file "note.txt",store in message\nprint message'})
        self.assertTrue(result['success'],result)
