import tempfile
import unittest
from pathlib import Path
from studio_tests.test_stage1 import APP
from studio_tests.test_stage3 import wait_until
from deltatext_studio.window import StudioWindow


class ExplorerTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name).resolve()
        self.project=self.root/'project'; self.project.mkdir()
        for name in ('first.dt','second.DT','notes.txt','program.exe','helper.py'):
            (self.project/name).write_text('print "Ready".')
        (self.project/'nested').mkdir(); (self.project/'nested'/'child.dt').write_text('print 1.')
        self.prefs=self.root/'preferences.json'
        self.windows=[]
        self.window=self.create_window()
        self.window.set_project(self.project)
        wait_until(lambda:len(self.names())==3)

    def create_window(self):
        window=StudioWindow(settings_path=self.prefs)
        window.preferences['live_check']=False;window.apply_preferences()
        self.windows.append(window)
        return window

    def tearDown(self):
        for window in self.windows:
            window.runner.shutdown();window.live_checker.shutdown()
            for editor in window.documents:editor.document().setModified(False)
            window.close();window.deleteLater()
        APP.processEvents()

    def names(self, window=None):
        window=window or self.window
        model=window.project_filter; root=window.explorer.rootIndex()
        return {model.index(row,0,root).data() for row in range(model.rowCount(root))}

    def index(self, name):
        return self.window.project_filter.mapFromSource(self.window.file_model.index(str(self.project/name)))

    def test_only_deltatext_files_and_navigable_folders(self):
        self.assertEqual(self.names(),{'first.dt','second.DT','nested'})
        self.window.open_explorer_item(self.index('first.dt'))
        self.assertEqual(self.window.documents[self.window.current_editor()].path,self.project/'first.dt')
        self.window.explorer.expand(self.index('nested'))
        wait_until(lambda:self.window.project_filter.rowCount(self.index('nested'))==1)
        child=self.window.project_filter.index(0,0,self.index('nested'))
        self.window.open_explorer_item(child)
        self.assertEqual(self.window.documents[self.window.current_editor()].path,self.project/'nested'/'child.dt')

    def test_hide_persists_without_changing_file_or_open_editor_and_restore(self):
        self.window.open_explorer_item(self.index('first.dt'))
        editor=self.window.current_editor(); text=editor.toPlainText()
        self.window.hide_explorer_item(self.index('first.dt'))
        self.assertNotIn('first.dt',self.names())
        self.assertEqual(editor.toPlainText(),text)
        self.assertEqual((self.project/'first.dt').read_text(),text)
        other=self.create_window();other.set_project(self.project)
        wait_until(lambda:self.names(other)=={'second.DT','nested'})
        self.assertTrue(other.restore_files_action.isEnabled())
        other.restore_files_action.trigger()
        wait_until(lambda:'first.dt' in self.names(other))
        self.assertFalse(other.restore_files_action.isEnabled())

    def test_hiding_folders_project_isolation_and_reopening_hidden_root(self):
        self.window.hide_explorer_item(self.index('nested'))
        self.assertNotIn('nested',self.names())
        self.assertTrue((self.project/'nested'/'child.dt').is_file())
        other=self.root/'other';other.mkdir();(other/'first.dt').write_text('print 2.')
        self.window.set_project(other)
        wait_until(lambda:self.names()=={'first.dt'})
        self.assertFalse(self.window.restore_files_action.isEnabled())
        self.window.restore_hidden_files()
        self.window.set_project(self.project)
        wait_until(lambda:self.names()=={'first.dt','second.DT'})
        self.window.set_project(self.project/'nested')
        wait_until(lambda:self.names()=={'child.dt'})
