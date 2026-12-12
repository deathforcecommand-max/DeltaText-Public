import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from deltatext import __version__
from deltatext.standalone import FORMAT, SOURCE_CAPACITY, METADATA_CAPACITY, SOURCE_NAME, METADATA_NAME, read_program
from deltatext_studio.window import StudioWindow
from deltatext_studio.execution import ProgramRunner
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class StudioProgramBuildTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name).resolve()
        self.template=self.root/'template'; self.template.mkdir()
        self.layout={'format':FORMAT,'language_version':__version__,'source_offset':64,'metadata_offset':SOURCE_CAPACITY+96}
        runtime=self.template/'DeltaText Runtime.exe'
        runtime.write_bytes(b'MZ'+b'\0'*(self.layout['metadata_offset']+METADATA_CAPACITY-2))
        self.layout.update(bytes=runtime.stat().st_size,sha256=hashlib.sha256(runtime.read_bytes()).hexdigest())
        (self.template/'template.json').write_text(json.dumps(self.layout))
        self.window=StudioWindow(settings_path=self.root/'prefs.json')
        self.window.set_project(self.root)
        self.window.preferences['live_check']=False; self.window.apply_preferences()
        self.editor=self.window.current_editor()
        self.output=self.root/'My program.exe'

    def tearDown(self):
        self.window.runner.shutdown(); self.window.live_checker.shutdown()
        for editor in self.window.documents: editor.document().setModified(False)
        self.window.close(); self.window.deleteLater(); APP.processEvents()

    def start(self, source='print("Ready").', **options):
        self.editor.setPlainText(source)
        self.assertTrue(self.window.build_current(self.output,template=self.template,**options))
        self.assertFalse(self.window.build_action.isEnabled())

    def finish(self):
        wait_until(lambda:not self.window.runner.active)
        self.assertTrue(self.window.build_action.isEnabled())
        self.assertEqual(list(self.root.glob('.deltatext-build-*.part')),[])

    def test_snapshot_build_keeps_newer_unsaved_edits_and_does_not_run(self):
        self.start('write "data" to file "must-not-run.txt".')
        self.editor.selectAll()
        self.editor.insertPlainText('print("Newer edits").')
        self.finish()
        self.assertIsNotNone(self.window.last_build)
        self.assertEqual(self.editor.toPlainText(),'print("Newer edits").')
        self.assertTrue(self.editor.document().isModified())
        self.assertFalse((self.root/'must-not-run.txt').exists())
        data=self.output.read_bytes()
        (self.root/SOURCE_NAME).write_bytes(data[64:64+SOURCE_CAPACITY])
        (self.root/METADATA_NAME).write_bytes(data[self.layout['metadata_offset']:])
        self.assertEqual(read_program(self.root)[0],'write "data" to file "must-not-run.txt".')

    def test_source_errors_navigate_without_replacing_existing_executable(self):
        self.output.write_bytes(b'keep')
        self.start('let x = 1 print x.',overwrite=True)
        self.finish()
        self.assertEqual(self.output.read_bytes(),b'keep')
        self.assertEqual(self.window.problems.items[0]['code'],'DT1002')
        self.window.go_to_error()
        self.assertEqual(self.editor.textCursor().blockNumber(),0)

    def test_unconfirmed_overwrite_and_missing_runtime_keep_output(self):
        self.output.write_bytes(b'keep')
        self.start(); self.finish()
        self.assertEqual(self.output.read_bytes(),b'keep')
        self.assertFalse(self.window.error_button.isEnabled())
        self.assertIsNone(self.editor.error_line)
        self.assertIn('program_build_failed',self.window.diagnostic_log.report())
        self.assertNotIn('worker_failure',self.window.diagnostic_log.report())
        self.assertTrue(self.window.build_current(self.output,overwrite=True,template=self.root/'missing'))
        self.finish()
        self.assertEqual(self.output.read_bytes(),b'keep')

    def test_cancel_removes_reserved_partial_and_keeps_previous_output(self):
        self.output.write_bytes(b'keep')
        self.start('print 1.\n'*30000,overwrite=True)
        self.window.stop_action.trigger()
        self.finish()
        self.assertEqual(self.output.read_bytes(),b'keep')

    def test_saved_mixed_newlines_survive_export(self):
        path=self.root/'original.dt'
        source='print("first\r\nsecond").\n'
        path.write_bytes(source.encode('utf-8'))
        self.editor=self.window.open_file(path)
        self.assertTrue(self.window.build_current(self.output,template=self.template))
        self.finish()
        data=self.output.read_bytes()
        (self.root/SOURCE_NAME).write_bytes(data[64:64+SOURCE_CAPACITY])
        (self.root/METADATA_NAME).write_bytes(data[self.layout['metadata_offset']:])
        self.assertEqual(read_program(self.root)[0],source)
        self.assertEqual(path.read_bytes(),source.encode('utf-8'))

    def test_failed_worker_start_cleans_temporary_file(self):
        runner=ProgramRunner(command=[str(self.root/'missing-worker.exe')])
        self.addCleanup(runner.shutdown)
        runner.start_build({'source':'print 1.','output':str(self.output),'directory':str(self.root)})
        wait_until(lambda:not runner.active)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob('.deltatext-build-*.part')),[])

    def test_cannot_start_second_build(self):
        self.start('print 1.\n'*30000)
        self.assertFalse(self.window.build_current(self.root/'other.exe',template=self.template))
        self.window.runner.stop(); self.finish()
        self.assertFalse((self.root/'other.exe').exists())

    def test_build_action_opens_save_dialog_and_cancel_does_not_build(self):
        from unittest.mock import patch
        with patch('deltatext_studio.window.QFileDialog') as dialog, patch.object(self.window,'build_current') as build:
            dialog.return_value.exec.return_value=True
            dialog.return_value.selectedFiles.return_value=[str(self.output)]
            self.window.build_action.trigger()
            build.assert_called_once_with(self.output,overwrite=False)
            dialog.return_value.setDefaultSuffix.assert_called_once_with('exe')
            build.reset_mock()
            dialog.return_value.exec.return_value=False
            self.window.build_action.trigger()
            build.assert_not_called()
