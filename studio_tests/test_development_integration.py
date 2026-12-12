import os,tempfile,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from deltatext.catalog import REGISTRY,resolve_libraries,runtime_modules,MODULE_DOCS
from deltatext_studio.intelligence import completions
from deltatext_studio.editor import CodeEditor
from deltatext_studio.syntax import DeltaHighlighter
from deltatext_studio.themes import default_theme
from deltatext.runtime import Interpreter


class DevelopmentIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_all_new_modules_complete_with_aliases_and_use_catalog_colors(self):
        theme=default_theme()
        for module in ('graphics','audio','gui','animation','game2d'):
            source=f'import {module} as lib\ncall lib.'
            entries,_,_=completions(source,len(source),enabled_libraries=resolve_libraries('core'))
            self.assertEqual({item.label for item in entries},set(MODULE_DOCS[module]),module)
            member=next(iter(MODULE_DOCS[module]));source=f'import {module}\ncall {module}.{member}'
            editor=CodeEditor();editor.highlighter=DeltaHighlighter(editor.document(),theme);editor.setPlainText(source);editor.highlighter.refresh()
            self.assertTrue(editor.document().lastBlock().layout().formats(),module);editor.deleteLater()
        for library in ('graphics','audio','gui','applications','animation'):self.assertEqual(REGISTRY[library].status,'BETA')
    def test_game_animation_stays_optional_and_all_independent_imports_work(self):
        self.assertNotIn('animation',resolve_libraries('game2d'))
        self.assertIn('animation',resolve_libraries('game2d',('animation',)))
        self.assertEqual(runtime_modules(resolve_libraries('audio')),{'audio'})
        self.assertEqual(runtime_modules(resolve_libraries('graphics')),{'graphics'})
        self.assertEqual(runtime_modules(resolve_libraries('gui')),{'graphics','gui'})
    def test_new_graphics_and_audio_demonstrations(self):
        from PySide6.QtMultimedia import QMediaDevices
        root=Path(__file__).resolve().parents[1]/'examples/development'
        for name in ('graphics','audio'):
            e=Interpreter(base_directory=root,input_fn=lambda prompt:'3',output_fn=lambda value:None)
            if name=='audio' and not QMediaDevices.audioOutputs():continue
            try:
                if name=='audio':e.run('import audio. call audio.mute().')
                e.run((root/(name+'.dt')).read_text())
            finally:
                if hasattr(e,'visual_backend'):e.visual_backend.close()
    def test_general_example_menu_contains_nested_development_programs(self):
        from deltatext_studio.window import StudioWindow
        with tempfile.TemporaryDirectory() as folder:
            window=StudioWindow(settings_path=Path(folder)/'settings.json')
            try:
                labels={action.text() for action in window.example_menu.actions()}
                self.assertTrue({'Audio','Graphics','Calculator Gui','Animation Graphics','Animation Gui'}<=labels,labels)
            finally:window.close();window.deleteLater()
    def test_unsaved_audio_example_uses_bundled_asset_without_changing_file_base(self):
        from PySide6.QtMultimedia import QMediaDevices
        from unittest.mock import patch
        from deltatext_studio.window import StudioWindow
        from deltatext_studio.worker import run_request
        if not QMediaDevices.audioOutputs():return
        root=Path(__file__).resolve().parents[1]/'examples/development'
        with tempfile.TemporaryDirectory() as folder:
            window=StudioWindow(settings_path=Path(folder)/'settings.json');window.set_project(folder)
            try:
                window.open_example(root/'audio.dt');editor=window.current_editor()
                editor.setPlainText(editor.toPlainText().replace('call audio.volume(tone,0.2).','call audio.volume(tone,0).'))
                with patch.object(window.runner,'start') as start:window.run_current()
                request=start.call_args.args[0]
                self.assertEqual(Path(request['directory']),Path(folder));self.assertEqual(Path(request['asset_directory']),root)
                events=[];self.assertEqual(run_request(request,lambda:None,events.append),0,events)
                self.assertTrue(any(item.get('text')=='Audio demo finished' for item in events))
                self.assertFalse((Path(folder)/'assets').exists())
            finally:
                for item in window.documents:item.document().setModified(False)
                window.close();window.deleteLater()
