import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest

from deltatext.compiler import compile_source
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext_studio.worker import ProtectedFiles


class OpenFileTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()
        self.engine = Interpreter(base_directory=self.root, output_fn=lambda _: None)

    def test_create_then_open_with_variable_spaces_and_unicode(self):
        with patch('deltatext.stdlib.files.os.startfile', create=True) as launch:
            self.engine.run('let name="My notes Δ.txt"\ncreate file name\nopen file name')
            self.assertEqual((self.root/'My notes Δ.txt').read_bytes(), b'')
            launch.assert_called_once_with(str(self.root/'My notes Δ.txt'), 'open')

    def test_existing_file_is_not_modified_and_absolute_path_works(self):
        path = self.root/'existing.txt'
        path.write_bytes(b'Keep my contents\r\n')
        source = 'open file ' + 'text ' + str(path) + ' end text.'
        with patch('deltatext.stdlib.files.os.startfile', create=True) as launch:
            self.engine.run(source)
            launch.assert_called_once_with(str(path), 'open')
        self.assertEqual(path.read_bytes(), b'Keep my contents\r\n')

    def test_missing_file_directory_and_wrong_type_have_language_errors(self):
        with patch('deltatext.stdlib.files.os.startfile', create=True) as launch:
            for source in ('open file "missing.txt".', 'open file ".".', 'open file 12.'):
                with self.subTest(source=source), self.assertRaises(DeltaTextError):
                    self.engine.run(source)
            launch.assert_not_called()

    def test_failed_association_is_catchable_and_preserves_contents(self):
        (self.root/'notes.txt').write_text('keep')
        with patch('deltatext.stdlib.files.os.startfile', create=True, side_effect=OSError('No association')):
            self.engine.run('let caught=false. try. open file "notes.txt". catch problem. set caught=true. end try.')
        self.assertTrue(self.engine.scope.lookup('caught').value)
        self.assertEqual((self.root/'notes.txt').read_text(), 'keep')

    def test_create_and_compile_do_not_launch_apps(self):
        with patch('deltatext.stdlib.files.os.startfile', create=True) as launch:
            compile_source('create file "new.txt". open file "new.txt".')
            self.assertFalse((self.root/'new.txt').exists())
            self.engine.run('create file "new.txt".')
            with self.assertRaises(DeltaTextError):
                self.engine.run('create file "new.txt".')
            launch.assert_not_called()

    def test_managed_open_and_contextual_name_remain_compatible(self):
        self.engine.run('let open=3. with open "managed.txt" for writing as file. write "keep" to file. end with.')
        self.assertEqual((self.root/'managed.txt').read_text(), 'keep')

    def test_studio_source_protection_allows_open_but_still_blocks_writes(self):
        path=self.root/'source.dt'
        path.write_text('print 1.')
        self.engine.files=ProtectedFiles(self.root,[path])
        with patch('deltatext.stdlib.files.os.startfile', create=True) as launch:
            self.engine.run('open file "source.dt".')
            launch.assert_called_once()
        with self.assertRaises(DeltaTextError):
            self.engine.run('write "bad" to file "source.dt".')

    def test_unavailable_platform_has_clear_error(self):
        (self.root/'notes.txt').touch()
        with patch('deltatext.stdlib.files.os.startfile', None, create=True):
            with self.assertRaisesRegex(DeltaTextError, 'Windows only'):
                self.engine.run('open file "notes.txt".')


class RestoredOpenTests(unittest.TestCase):
    def test_user_notepad_example_launches_once_without_other_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder).resolve()/'notepad.exe';path.touch();output=[]
            source=(Path(__file__).resolve().parents[1]/'examples/make/Open Notepad.dt').read_text()
            source=source.replace('C:/Windows/System32/notepad.exe',path.as_posix())
            with patch('deltatext.stdlib.files.os.startfile',create=True) as launch:
                Interpreter(output_fn=output.append).run(source)
                launch.assert_called_once_with(str(path),'open')
            self.assertEqual(output,[]);self.assertEqual(path.read_bytes(),b'')

    def test_false_condition_skips_and_missing_previous_reports_error(self):
        with patch('deltatext.stdlib.files.os.startfile',create=True) as launch:
            engine=Interpreter(output_fn=lambda _:None)
            engine.run('if false. end if. then do. open file "missing.exe". end then do.')
            with self.assertRaises(DeltaTextError):Interpreter().run('then do. open file "missing.exe". end then do.')
            launch.assert_not_called()

    def test_open_name_and_properties_remain_usable(self):
        output=[];engine=Interpreter(output_fn=output.append)
        engine.run('let open=3. make table named data. set data.open=7. print data.open,open.')
        self.assertEqual(output,['7 3'])

    def test_executable_collection_does_not_launch(self):
        from deltatext.bundler import collect_modules
        with tempfile.TemporaryDirectory() as folder,patch('deltatext.stdlib.files.os.startfile',create=True) as launch:
            collect_modules('if true. end if. then do. open file "missing.exe". end then do.','test.dt',folder)
            launch.assert_not_called()

    def test_debugger_steps_then_do_before_launch(self):
        from deltatext_studio.debugger import DebugInterpreter
        class Session:
            step=False;pause_requested=False
            def __init__(self):self.breakpoints={4};self.pauses=[]
            def poll(self):pass
            def pause(self,engine,token,reason):self.pauses.append(token.line);self.breakpoints.clear()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder).resolve()/'app.exe';path.touch();session=Session()
            with patch('deltatext.stdlib.files.os.startfile',create=True) as launch:
                DebugInterpreter(session,base_directory=folder,output_fn=lambda _:None).run('if true\nend if\nthen do\nopen file "app.exe"\nend then do')
                launch.assert_called_once_with(str(path),'open')
            self.assertEqual(session.pauses,[4])
