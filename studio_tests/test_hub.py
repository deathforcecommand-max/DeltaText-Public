import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studio_tests.test_stage1 import APP
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox
from deltatext.catalog import REGISTRY, STATUS_COLORS, resolve_libraries
from deltatext_studio.hub import LibraryHub, LibrariesDialog, NewProjectDialog
from deltatext_studio.projects import Project, HubState, PROJECT_FILE
from deltatext_studio.intelligence import completions
from deltatext_studio.dialogs import GuideDialog


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name).resolve()

    def test_create_save_reopen_and_context(self):
        project=Project.create(self.root,'math','starter',('strings',))
        reopened=Project.load(self.root)
        self.assertEqual(project,reopened)
        self.assertEqual(reopened.modules(),{'math','strings'})
        self.assertEqual(reopened.context()['environment'],'math')
        self.assertIn('print math.sqrt', (self.root/'main.dt').read_text())
        self.assertEqual(json.loads((self.root/PROJECT_FILE).read_text())['format'],1)

    def test_legacy_folder_remains_general_without_writing_metadata(self):
        (self.root/'old.dt').write_text('print 1.')
        project=Project.load(self.root)
        self.assertEqual(project.environment,'general'); self.assertFalse(project.configured)
        self.assertFalse((self.root/PROJECT_FILE).exists())

    def test_never_overwrite_existing_source_or_configuration(self):
        Project.create(self.root,'general','hello')
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        with self.assertRaises(ValueError):Project.create(self.root,'math','starter')
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})

    def test_unavailable_or_invalid_creation_has_no_side_effects(self):
        for environment,template in (('ai','hello'),('math','unknown'),('unknown','hello')):
            with self.subTest(environment=environment):
                with self.assertRaises(ValueError):Project.create(self.root,environment,template)
                self.assertEqual(list(self.root.iterdir()),[])
        with self.assertRaises(ValueError):Project.create(self.root,'math','starter',('networking',))
        self.assertEqual(list(self.root.iterdir()),[])

    def test_invalid_missing_and_unavailable_metadata(self):
        for value in ({'format':99}, {'format':1,'environment':'missing'},
                      {'format':1,'environment':'core','enabled_libraries':['ai']},
                      {'format':1,'environment':'core','enabled_libraries':'math'},
                      {'format':1,'environment':'core','entry':'../outside.dt'},
                      {'format':1,'environment':'core','entry':str(self.root/'main.dt')}):
            with self.subTest(value=value):
                path=self.root/PROJECT_FILE; path.write_text(json.dumps(value))
                before=path.read_bytes()
                with self.assertRaises(ValueError):Project.load(self.root)
                self.assertEqual(path.read_bytes(),before)

    def test_corrupt_and_oversized_configuration(self):
        for contents in ('{not JSON','x'*65537):
            (self.root/PROJECT_FILE).write_text(contents)
            with self.assertRaises(ValueError):Project.load(self.root)

    def test_failed_metadata_save_keeps_new_source(self):
        with patch.object(Project,'save',side_effect=OSError('Denied')):
            with self.assertRaisesRegex(ValueError,'source was kept'):Project.create(self.root,'general','hello')
        self.assertIn('Hello',(self.root/'main.dt').read_text())

    def test_recent_list_roundtrip_deduplicates_and_limits(self):
        state=HubState(self.root/'hub-state.json')
        for number in range(15):state.record(self.root/str(number))
        state.record(self.root/'14')
        reopened=HubState(state.path)
        self.assertEqual(len(reopened.recent),12)
        self.assertEqual(Path(reopened.recent[0]['path']),self.root/'14')

    def test_corrupt_recent_list_preserves_preferences(self):
        prefs=self.root/'preferences.json'; prefs.write_text('editor settings')
        path=self.root/'hub-state.json'; path.write_text('[')
        state=HubState(path)
        self.assertTrue(state.warning); self.assertEqual(state.recent,[])
        self.assertEqual(prefs.read_text(),'editor settings')


class HubTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.root=Path(self.folder.name).resolve()
        self.hub=LibraryHub(self.root/'preferences.json')
        self.hub.preferences['live_check']=False
        self.hub.show(); APP.processEvents()

    def tearDown(self):
        self.hub.shutdown()
        if self.hub.studio:
            self.hub.studio.navigation_guards.clear()
            for editor in self.hub.studio.documents:editor.document().setModified(False)
        self.hub.close(); self.hub.deleteLater(); APP.processEvents(); self.folder.cleanup()

    def open(self,environment='general',enabled=()):
        self.assertTrue(self.hub.open_project(Project(self.root,environment,enabled),recent=False))
        return self.hub.studio

    def test_startup_is_general_and_editor_is_lazy(self):
        self.assertEqual(self.hub.selected_id(),'general')
        self.assertIsNone(self.hub.studio)
        self.assertEqual(self.hub.libraries.count(),len(REGISTRY))
        self.assertTrue(self.hub.new_button.isEnabled())

    def test_search_and_custom_status_colors(self):
        self.hub.search.setText('Game Development')
        self.assertEqual(self.hub.selected_id(),'game2d')
        self.assertEqual(self.hub.libraries.currentItem().foreground().color().name().upper(),STATUS_COLORS['BETA'])
        self.hub.search.setText('Networking')
        self.assertEqual(self.hub.selected_id(),'networking')
        self.assertEqual(self.hub.libraries.currentItem().foreground().color().name().upper(),STATUS_COLORS['IN DEVELOPMENT'])
        self.assertFalse(self.hub.editor_button.isEnabled()); self.assertFalse(self.hub.new_button.isEnabled())
        self.hub.open_environment(); self.assertIsNone(self.hub.studio)
        self.assertIn('Networking APIs have not been implemented',self.hub.details.toPlainText())

    def test_search_no_matches_cannot_create(self):
        self.hub.search.setText('nosuchlibraryabcdef')
        self.assertIsNone(self.hub.libraries.currentItem())
        self.assertFalse(self.hub.new_button.isEnabled()); self.assertFalse(self.hub.editor_button.isEnabled())

    def test_specialization_uses_existing_editor_and_core(self):
        self.hub.search.setText('Mathematics'); self.hub.open_environment()
        studio=self.hub.studio
        self.assertEqual(studio.project_config.environment,'math')
        self.assertEqual(studio.current_editor().enabled_libraries,{'math','core'})
        self.assertEqual([studio.bottom_tabs.tabText(i) for i in range(studio.bottom_tabs.count())],['Output','Problems','Debugger'])
        self.assertEqual(studio.assistant_context['runtime_modules'],['math'])
        core,_,_=completions('pri',3,enabled_libraries=studio.current_editor().enabled_libraries)
        self.assertIn('print',{item.label for item in core})

    def test_import_suggestions_filtered_and_general_complete(self):
        for environment,enabled,expected in (('core',(),set()),('math',('strings',),{'math','strings'}),('graphics',(),{'graphics'}),('general',(),{'math','random','time','strings','files','game2d','graphics','audio','gui','animation'})):
            ids=resolve_libraries(environment,enabled)
            entries,_,_=completions('import ',7,enabled_libraries=ids)
            self.assertEqual({item.label for item in entries},expected)

    def test_explicit_imports_remain_usable_in_specialized_editor(self):
        entries,_,_=completions('import strings\nprint strings.',29,enabled_libraries=resolve_libraries('math'))
        self.assertIn('upper',{item.label for item in entries})

    def test_project_template_and_reopen_entry(self):
        project=Project.create(self.root,'math','starter')
        self.assertTrue(self.hub.open_project(Project.load(self.root)))
        self.assertIn('import math',self.hub.studio.current_editor().toPlainText())
        self.assertFalse(self.hub.studio.current_editor().document().isModified())
        self.assertEqual(len(self.hub.state.recent),1)

    def test_home_save_discard_cancel_and_preserved_theme(self):
        studio=self.open('math'); editor=studio.current_editor()
        editor.insertPlainText('print 42')
        with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.Cancel):
            self.assertFalse(self.hub.return_home())
        self.assertIs(studio.current_editor(),editor); self.assertEqual(editor.toPlainText(),'print 42')
        with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.Discard):
            self.assertTrue(self.hub.return_home())
        self.assertEqual(studio.tabs.count(),0); self.assertTrue(self.hub.isVisible())
        self.assertEqual(self.hub.theme,studio.theme)
        self.open(); editor=studio.current_editor(); editor.insertPlainText('print 100')
        original=studio.save_editor
        with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.Save), patch.object(studio,'save_editor',side_effect=lambda e:original(e,path=self.root/'saved.dt')):
            self.assertTrue(self.hub.return_home())
        self.assertEqual((self.root/'saved.dt').read_text(),'print 100')

    def test_save_cancel_preserves_editor(self):
        studio=self.open(); editor=studio.current_editor(); editor.insertPlainText('print 1')
        with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.Save),patch.object(studio,'save_editor',return_value=False):
            self.assertFalse(self.hub.return_home())
        self.assertIs(studio.current_editor(),editor)

    def test_switch_project_cancel_preserves_all_tabs(self):
        studio=self.open(); first=studio.current_editor(); first.insertPlainText('print 1')
        second=studio.new_document(); second.insertPlainText('print 2')
        with patch('deltatext_studio.window.QMessageBox.question',side_effect=[QMessageBox.StandardButton.Discard,QMessageBox.StandardButton.Cancel]):
            self.assertFalse(studio.open_project(Project(self.root,'math')))
        self.assertEqual(studio.tabs.count(),2)
        self.assertEqual(first.toPlainText(),'print 1'); self.assertTrue(first.document().isModified())
        self.assertEqual(studio.project_config.environment,'general')

    def test_running_program_is_not_stopped_on_unsaved_cancel(self):
        studio=self.open(); studio.current_editor().insertPlainText('print 1'); studio.runner.active=True
        try:
            with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.Cancel),patch.object(studio.runner,'shutdown') as stop:
                self.assertFalse(self.hub.return_home()); stop.assert_not_called()
        finally:studio.runner.active=False

    def test_running_program_requires_explicit_stop(self):
        studio=self.open(); studio.runner.active=True
        try:
            with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.No),patch.object(studio.runner,'shutdown') as stop:
                self.assertFalse(self.hub.return_home()); stop.assert_not_called()
            with patch('deltatext_studio.window.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes),patch.object(studio.runner,'shutdown') as stop:
                self.assertTrue(self.hub.return_home()); stop.assert_called_once()
        finally:studio.runner.active=False

    def test_future_conversation_guard_can_veto_navigation(self):
        studio=self.open(); studio.navigation_guards.append(lambda:False)
        self.assertFalse(self.hub.return_home()); self.assertTrue(studio.isVisible())




    def test_legacy_standalone_file_opens_without_creating_metadata(self):
        path=self.root/'old.dt'; path.write_text('print "old".')
        self.assertTrue(self.hub.open_path(path,'file'))
        self.assertEqual(self.hub.studio.current_editor().toPlainText(),'print "old".')
        self.assertEqual(self.hub.studio.project_config.environment,'general')
        self.assertFalse((self.root/PROJECT_FILE).exists())
        self.assertEqual(self.hub.state.recent[0]['kind'],'file')

    def test_invalid_project_does_not_discard_current_work(self):
        studio=self.open(); editor=studio.current_editor(); editor.insertPlainText('print 1')
        with self.assertRaises(Exception):studio.open_project(Project(self.root,'math',entry='missing.dt'))
        self.assertIs(studio.current_editor(),editor); self.assertTrue(editor.document().isModified())

    def test_optional_libraries_add_remove_and_persist(self):
        studio=self.open('math')
        with patch.object(LibrariesDialog,'exec',return_value=1),patch.object(LibrariesDialog,'enabled',return_value=('strings',)):
            studio.manage_libraries()
        self.assertEqual(Project.load(self.root).enabled,('strings',))
        self.assertIn('strings',studio.current_editor().enabled_libraries)
        with patch.object(LibrariesDialog,'exec',return_value=1),patch.object(LibrariesDialog,'enabled',return_value=()):studio.manage_libraries()
        self.assertNotIn('strings',studio.current_editor().enabled_libraries)

    def test_dependency_and_unavailable_controls(self):
        dialog=LibrariesDialog(Project(self.root,'graphics'))
        self.assertFalse(dialog.checks['game2d'].isChecked()); self.assertTrue(dialog.checks['game2d'].isEnabled())
        self.assertNotIn('ai',dialog.checks)
        self.assertTrue(dialog.checks['strings'].isEnabled()); dialog.deleteLater()

    def test_relevant_documentation_examples_and_context_updates(self):
        studio=self.open('math'); events=[]; studio.environment_changed.connect(events.append)
        guide=GuideDialog(parent=studio,files=__import__('deltatext.catalog',fromlist=['documentation_for']).documentation_for('math'))
        self.assertNotIn('2D game guide',guide.files); guide.deleteLater()
        self.assertNotIn('Movement 2D',{action.text() for action in studio.example_menu.actions()})
        studio.project_config=Project(self.root,'math',('game2d',)); studio.refresh_environment()
        self.assertIn('game2d',events[-1]['runtime_modules'])
        self.assertIn('Movement 2D',{action.text() for action in studio.example_menu.actions()})

    def test_missing_recent_reports_without_removing_other_entries(self):
        self.hub.record(self.root/'missing')
        with patch('deltatext_studio.hub.QMessageBox.warning') as warning:self.hub.open_recent(self.hub.recents.item(0))
        warning.assert_called_once(); self.assertEqual(len(self.hub.state.recent),1)

    def test_new_project_dialog_uses_registered_templates(self):
        dialog=NewProjectDialog('math',self.hub)
        self.assertEqual(dialog.template.count(),len(REGISTRY['math'].templates))
        dialog.folder.setText(str(self.root)); dialog.create()
        self.assertEqual(dialog.project.environment,'math'); self.assertTrue((self.root/'main.dt').exists()); dialog.deleteLater()
