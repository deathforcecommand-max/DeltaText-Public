import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QDialog
from deltatext.diagnostics import analyze
from deltatext_studio.window import StudioWindow
from deltatext_studio.reporting import DiagnosticLog
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until


class ProblemsTests(unittest.TestCase):
    def test_extra_clause_preview_requires_acceptance_and_supports_undo(self):
        source='if answer is text no end text, store in answer.'
        self.editor.setPlainText(source)
        item=analyze(source)[0]
        self.window.analysis_result(self.editor,source,[item])
        selections=[selection.cursor.selectedText() for selection in self.editor.extraSelections()]
        self.assertIn(', store in answer',selections)
        self.window.problems.tree.setCurrentItem(self.window.problems.tree.topLevelItem(0))
        self.assertIn('if answer is text no end text.', self.window.problems.details.toPlainText())
        self.assertTrue(self.window.problems.apply.isEnabled())
        with patch('deltatext_studio.window.FixPreview.exec',return_value=QDialog.DialogCode.Rejected):
            self.assertFalse(self.window.preview_fix(item['fixes'][0]))
        self.assertEqual(self.editor.toPlainText(),source)
        with patch('deltatext_studio.window.FixPreview.exec',return_value=QDialog.DialogCode.Accepted):
            self.assertTrue(self.window.preview_fix(item['fixes'][0]))
        self.assertEqual(self.editor.toPlainText(),'if answer is text no end text.')
        self.editor.undo();self.assertEqual(self.editor.toPlainText(),source)

    def test_clause_range_maps_crlf_and_non_bmp_text_to_editor(self):
        from deltatext_studio.documents import diagnostics_for_display
        source='#! 😀\r\nif "😀" is "no",\r\n store in answer.\r\nend if.'
        displayed=source.replace('\r\n','\n')
        self.editor.setPlainText(displayed)
        items=diagnostics_for_display(source,analyze(source))
        self.editor.diagnostics=items;self.editor.mark_lines()
        self.assertIn(',\u2029 store in answer',[s.cursor.selectedText() for s in self.editor.extraSelections()])

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.window = StudioWindow(settings_path=Path(self.folder.name).resolve()/'prefs.json')
        self.window.set_project(self.folder.name)
        self.editor = self.window.current_editor()

    def tearDown(self):
        self.window.live_checker.shutdown()
        self.window.runner.shutdown()
        for editor in self.window.documents:
            editor.document().setModified(False)
        self.window.close()
        self.window.deleteLater()
        APP.processEvents()

    def test_live_typo_diagnostics_without_running(self):
        self.editor.setPlainText('pritn("Hello").')
        wait_until(lambda: bool(self.editor.diagnostics))
        self.assertEqual(self.editor.diagnostics[0]['code'], 'DT1001')
        self.assertFalse(self.window.runner.active)
        self.assertEqual(self.window.problems.tree.topLevelItemCount(), 1)

    def test_quick_fix_requires_preview_acceptance_and_is_undoable(self):
        source = 'pritn("Hi").'
        self.editor.setPlainText(source)
        item = analyze(source)[0]
        self.window.analysis_result(self.editor, source, [item])
        with patch('deltatext_studio.window.FixPreview.exec', return_value=QDialog.DialogCode.Rejected):
            self.assertFalse(self.window.preview_fix(item['fixes'][0]))
        self.assertEqual(self.editor.toPlainText(), source)
        with patch('deltatext_studio.window.FixPreview.exec', return_value=QDialog.DialogCode.Accepted):
            self.assertTrue(self.window.preview_fix(item['fixes'][0]))
        self.assertEqual(self.editor.toPlainText(), 'print("Hi").')
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), source)

    def test_stale_repair_does_not_modify_newer_text(self):
        original = 'pritn("Hi").'
        item = analyze(original)[0]
        self.editor.setPlainText(original)
        self.window.analysis_result(self.editor, original, [item])
        self.editor.insertPlainText('changed')
        changed = self.editor.toPlainText()
        self.assertFalse(self.window.preview_fix(item['fixes'][0]))
        self.assertEqual(self.editor.toPlainText(), changed)

    def test_edit_during_preview_is_preserved(self):
        source = 'pritn("Hi").'
        self.editor.setPlainText(source)
        item = analyze(source)[0]
        self.window.analysis_result(self.editor, source, [item])
        def edit_then_accept():
            self.editor.setPlainText('print("Newer work").')
            return QDialog.DialogCode.Accepted
        with patch('deltatext_studio.window.FixPreview.exec', side_effect=edit_then_accept):
            self.assertFalse(self.window.preview_fix(item['fixes'][0]))
        self.assertEqual(self.editor.toPlainText(), 'print("Newer work").')

    def test_missing_period_marks_the_instruction_needing_it(self):
        self.window.preferences['live_check'] = False
        self.window.apply_preferences()
        self.editor.setPlainText('let Health = 100 if Health is not = 100.\nprint("Get a medkit").\nend if.')
        self.window.run_current(check=True)
        wait_until(lambda: not self.window.runner.active)
        self.assertEqual(self.window.problems.items[0]['line'], 1)
        self.assertEqual(self.editor.error_line, 1)
        from PySide6.QtGui import QTextCharFormat
        markers=[selection for selection in self.editor.extraSelections()
                 if selection.format.underlineStyle()==QTextCharFormat.UnderlineStyle.WaveUnderline]
        self.assertTrue(any(marker.cursor.selectedText()=='0' for marker in markers))
        self.window.go_to_error()
        self.assertEqual(self.editor.textCursor().blockNumber(), 0)

    def test_filter_counts_and_runtime_error_details(self):
        self.editor.setPlainText('print 1 divide 0.')
        self.window.run_current()
        wait_until(lambda: not self.window.runner.active)
        self.assertEqual(self.window.problems.items[0]['code'], 'DT2003')
        self.window.problems.filter.setCurrentIndex(2)
        self.assertEqual(self.window.problems.tree.topLevelItemCount(), 0)
        self.window.problems.filter.setCurrentIndex(1)
        self.assertEqual(self.window.problems.tree.topLevelItemCount(), 1)

    def test_settings_independent_and_persisted(self):
        self.editor.show_completions(True)
        self.window.preferences.update(pair_parens=False, pair_quotes=True, live_check=False,
                                       autocomplete=False, syntax_highlighting=False, diagnostic_verbosity='detailed')
        self.window.apply_preferences()
        self.window.persist_preferences()
        values, _, _ = self.window.settings_store.load()
        self.assertFalse(values['pair_parens'])
        self.assertTrue(values['pair_quotes'])
        self.assertFalse(self.editor.highlighter.enabled)
        self.assertFalse(self.editor.options['pair_parens'])
        self.assertTrue(self.editor.options['pair_quotes'])
        self.assertFalse(self.editor.options['autocomplete'])
        self.assertFalse(self.editor.completer.popup().isVisible())
        self.assertFalse(self.window.live_checker.runner.active)

    def test_logs_exclude_private_messages_source_and_paths(self):
        log = DiagnosticLog()
        secret = 'secret-value-source-path-C:/Users/Alice'
        try:
            raise RuntimeError(secret)
        except RuntimeError as error:
            log.record_exception(type(error), error.__traceback__)
        log.record('program_error', 'DT2003')
        report = log.report()
        self.assertNotIn(secret, report)
        self.assertNotIn('Alice', report)
        self.assertNotIn('test_problems.py', report)
        self.assertIn('DT2003', report)
        from deltatext import __version__
        self.assertEqual(json.loads(report)['language_version'], __version__)

    def test_new_successful_run_clears_old_problems(self):
        self.window.preferences['live_check'] = False
        self.window.apply_preferences()
        self.editor.setPlainText('print 1 divide 0.')
        self.window.run_current()
        wait_until(lambda: not self.window.runner.active)
        self.assertTrue(self.window.problems.items)
        self.editor.setPlainText('print("Ready").')
        self.window.run_current()
        wait_until(lambda: not self.window.runner.active)
        self.assertEqual(self.window.problems.items, [])
        self.assertEqual(self.editor.diagnostics, [])

    def test_unchecked_state_and_runtime_findings_survive_tab_switch(self):
        self.window.preferences['live_check'] = False
        self.window.apply_preferences()
        self.assertIn('Not checked', self.window.problems.counts.text())
        self.editor.setPlainText('print("Ready").')
        self.window.run_current(check=True)
        wait_until(lambda: not self.window.runner.active)
        self.assertIn('Syntax checked', self.window.problems.counts.text())
        self.editor.insertPlainText('\n')
        self.assertIn('Not checked', self.window.problems.counts.text())
        self.editor.setPlainText('print 1 divide 0.')
        self.window.run_current()
        wait_until(lambda: not self.window.runner.active)
        self.window.new_document()
        self.window.tabs.setCurrentWidget(self.editor)
        self.assertEqual(self.window.problems.items[0]['code'], 'DT2003')

    def test_check_repairs_use_display_offsets_and_keep_original_newlines(self):
        path = Path(self.folder.name).resolve() / 'mixed.dt'
        original = 'print("first\u2028second").\r\npritn("Hi").\r\n'
        path.write_bytes(original.encode('utf-8'))
        editor = self.window.open_file(path)
        self.window.preferences['live_check'] = False
        self.window.apply_preferences()
        self.window.run_current(check=True)
        wait_until(lambda: not self.window.runner.active)
        item = self.window.problems.items[0]
        self.assertEqual(item['line'], 3)
        with patch('deltatext_studio.window.FixPreview.exec', return_value=QDialog.DialogCode.Accepted):
            self.assertTrue(self.window.preview_fix(item['fixes'][0]))
        self.assertTrue(self.window.save_editor(editor))
        self.assertEqual(path.read_bytes(), original.replace('pritn', 'print').encode('utf-8'))

    def test_debug_input_restores_pause_and_ends_execution_marker(self):
        self.window.preferences['live_check'] = False
        self.window.apply_preferences()
        self.editor.setPlainText('ask "Name?", store in name.\nwhile true. end while.')
        self.window.max_steps = 1_000_000_000
        self.window.run_current(debug=True)
        wait_until(lambda: self.window.debug_paused)
        self.assertEqual(self.editor.execution_line, 1)
        self.window.resume_action.trigger()
        wait_until(lambda: self.window.input_entry.isEnabled())
        self.assertIsNone(self.editor.execution_line)
        self.assertFalse(self.window.pause_action.isEnabled())
        self.window.input_entry.setText('Marcus')
        self.window.submit_input()
        self.assertTrue(self.window.pause_action.isEnabled())
        self.window.pause_action.trigger()
        wait_until(lambda: self.window.debug_paused)
        self.window.runner.stop()
        wait_until(lambda: not self.window.runner.active)
        self.assertIsNone(self.editor.execution_line)
        self.assertIn('Debugging ended', self.window.debug_status.text())

    def test_comparison_alternatives_are_colored_in_normal_detail(self):
        source='let Health = 100.\nif Health is less than = 100.\nend if.'
        self.editor.setPlainText(source)
        issue=analyze(source)[0]
        self.window.analysis_result(self.editor,source,[issue])
        panel=self.window.problems
        panel.tree.setCurrentItem(panel.tree.topLevelItem(0))
        text=panel.details.toPlainText()
        self.assertIn('is less than 100',text)
        self.assertIn('is less than or equal to 100',text)
        self.assertIn('#ffa340',panel.details.toHtml().lower())
        self.assertIn('#ffe066',panel.details.toHtml().lower())
        self.assertFalse(panel.apply.isEnabled())
        panel.recommendations=False
        panel.show_detail()
        self.assertNotIn('Recommended corrections',panel.details.toPlainText())

    def test_safe_comparison_fix_uses_preview_and_one_undo(self):
        source='let Health = 100.\nif Health is not = 100.\nend if.'
        self.editor.setPlainText(source)
        issue=analyze(source)[0]
        self.window.analysis_result(self.editor,source,[issue])
        with patch('deltatext_studio.window.FixPreview.exec',return_value=QDialog.DialogCode.Accepted):
            self.assertTrue(self.window.preview_fix(issue['fixes'][0]))
        self.assertIn('if Health is not 100.',self.editor.toPlainText())
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(),source)

    def test_comparison_worker_reports_exact_operator_column(self):
        self.window.preferences['live_check']=False
        self.window.apply_preferences()
        self.editor.setPlainText('let Health = 100.\nif Health is less than = 100.\nend if.')
        self.window.run_current(check=True)
        wait_until(lambda:not self.window.runner.active)
        issue=self.window.problems.items[0]
        self.assertEqual((issue['code'],issue['line'],issue['column']),('DT1008',2,24))
        self.assertEqual(len(issue['examples']),2)
        self.assertEqual(issue['fixes'],[])

    def test_highlighting_refresh_does_not_discard_diagnostics(self):
        from PySide6.QtTest import QTest
        self.window.preferences['live_check']=False
        self.window.apply_preferences()
        source='if Health is less than = 100. end if.'
        self.editor.setPlainText(source)
        issues=analyze(source)
        self.window.analysis_result(self.editor,source,issues)
        self.editor.highlighter.last_source=None
        self.editor.highlighter.refresh()
        QTest.qWait(180)
        self.assertEqual(self.editor.diagnostics,issues)
        self.assertTrue(self.editor.analysis_checked)
        self.assertEqual(self.window.problems.items,issues)
        self.assertIn('1 errors',self.window.problems.counts.text())
