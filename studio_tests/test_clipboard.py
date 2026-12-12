import tempfile
import unittest
import os
import subprocess
import sys
from pathlib import Path
from studio_tests.test_stage1 import APP
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QTextCursor
from deltatext_studio.window import StudioWindow


class ClipboardTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.window=StudioWindow(Path(self.folder.name).resolve()/'preferences.json')
        self.window.preferences['live_check']=False; self.window.apply_preferences()
        self.window.show(); self.window.activateWindow(); APP.processEvents()
        self.editor=self.window.current_editor()
        self.editor.setPlainText('print "Keep my source"')
        self.editor.selectAll()
        edit=next(action.menu() for action in self.window.menuBar().actions() if action.text()=='Edit')
        self.actions={action.text():action for action in edit.actions()}
        QApplication.clipboard().setText('clipboard sentinel')

    def tearDown(self):
        for editor in self.window.documents:editor.document().setModified(False)
        self.window.close(); self.window.deleteLater(); APP.processEvents(); self.folder.cleanup()

    def focus(self,widget):
        widget.setFocus(); APP.processEvents()

    def test_editor_ctrl_c_copies_unicode_multiline_source(self):
        source='#! Soldier Δ ready 😀\nprint "green"'
        self.editor.setPlainText(source); self.editor.selectAll(); self.focus(self.editor)
        QTest.keyClick(self.editor,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(QApplication.clipboard().text(),source)

    def test_copy_menu_uses_output_selection_instead_of_editor(self):
        self.window.console.setPlainText('Output Δ\nHealth: 100')
        self.window.console.selectAll(); self.focus(self.window.console)
        self.actions['Copy'].trigger()
        self.assertEqual(QApplication.clipboard().text(),'Output Δ\nHealth: 100')
        self.assertEqual(self.editor.toPlainText(),'print "Keep my source"')


    def test_problems_text_ctrl_c_copies_explanation(self):
        self.window.bottom_tabs.setCurrentWidget(self.window.problems)
        self.window.problems.details.setPlainText('DT1002: This instruction is incomplete.')
        self.window.problems.details.selectAll(); self.focus(self.window.problems.details)
        QTest.keyClick(self.window.problems.details,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(QApplication.clipboard().text(),'DT1002: This instruction is incomplete.')

    def test_select_all_ctrl_c_in_output_does_not_select_source(self):
        self.window.console.setPlainText('First line\nSecond line'); self.focus(self.window.console)
        QTest.keyClick(self.window.console,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(self.window.console,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(QApplication.clipboard().text(),'First line\nSecond line')


    def test_cut_and_paste_on_readonly_output_cannot_change_source(self):
        self.window.console.setPlainText('Read-only output'); self.window.console.selectAll(); self.focus(self.window.console)
        for name in ('Cut','Paste'):self.actions[name].trigger()
        self.assertEqual(self.window.console.toPlainText(),'Read-only output')
        self.assertEqual(self.editor.toPlainText(),'print "Keep my source"')
        self.assertFalse(self.editor.document().isUndoAvailable())

    def test_copy_without_selection_keeps_clipboard(self):
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.focus(self.editor); self.actions['Copy'].trigger()
        self.assertEqual(QApplication.clipboard().text(),'clipboard sentinel')

    def test_nontext_focus_does_not_copy_stale_editor_selection(self):
        self.focus(self.window.explorer); self.actions['Copy'].trigger()
        self.assertEqual(QApplication.clipboard().text(),'clipboard sentinel')


    def test_copy_all_code_needs_no_selection(self):
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.actions['Copy All Code'].trigger()
        self.assertEqual(QApplication.clipboard().text(),'print "Keep my source"')

    def test_empty_copy_button_preserves_clipboard(self):
        self.window.console.clear(); self.window.copy_output_button.click()
        self.assertEqual(QApplication.clipboard().text(),'clipboard sentinel')

    def test_edit_menu_keeps_the_text_control_selected_before_opening_menu(self):
        self.window.console.setPlainText('Selected output'); self.window.console.selectAll(); self.focus(self.window.console)
        self.focus(self.window.menuBar()); self.actions['Copy'].trigger()
        self.assertEqual(QApplication.clipboard().text(),'Selected output')

    def test_source_cut_paste_undo_and_redo_still_work(self):
        self.focus(self.editor); self.actions['Cut'].trigger()
        self.assertEqual(self.editor.toPlainText(),'')
        self.assertEqual(QApplication.clipboard().text(),'print "Keep my source"')
        self.actions['Undo'].trigger(); self.assertEqual(self.editor.toPlainText(),'print "Keep my source"')
        self.actions['Redo'].trigger(); self.assertEqual(self.editor.toPlainText(),'')
        self.actions['Paste'].trigger(); self.assertEqual(self.editor.toPlainText(),'print "Keep my source"')

    def test_readonly_repair_preview_keeps_native_copy_shortcut(self):
        from deltatext.diagnostics import analyze
        from deltatext_studio.problems import FixPreview
        from deltatext_studio.editor import CodeEditor
        dialog=FixPreview('pritn 1.',analyze('pritn 1.')[0]['fixes'][0],self.window.theme,self.window)
        try:
            dialog.show(); dialog.activateWindow(); APP.processEvents()
            preview=next(editor for editor in dialog.findChildren(CodeEditor) if editor.toPlainText()=='pritn 1.')
            preview.selectAll(); self.focus(preview)
            QTest.keyClick(preview,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(QApplication.clipboard().text(),'pritn 1.')
        finally:dialog.close(); dialog.deleteLater()

    def test_headless_clipboard_smoke_exits_cleanly(self):
        script='''
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from PySide6.QtWidgets import QApplication
from deltatext_studio.window import StudioWindow
from deltatext_studio.smoke import StudioSmokeTest
app=QApplication([])
with TemporaryDirectory() as folder:
    window=StudioWindow(Path(folder)/'preferences.json')
    probe=SimpleNamespace(window=window,checks=[])
    StudioSmokeTest.check_clipboard(probe)
    assert probe.checks==[{'name':'clipboard','passed':True}]
    window.close()
'''
        environment={**os.environ,'QT_QPA_PLATFORM':'offscreen'}
        result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],
                              env=environment,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr.decode('utf-8',errors='replace'))
