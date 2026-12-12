import os,tempfile,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from deltatext.runtime import Interpreter
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError
from deltatext.diagnostics import analyze,apply_fix


class MakeTests(unittest.TestCase):
    def tearDown(self):
        if hasattr(self.e,'gui_backend'):self.e.gui_backend.close()
        if hasattr(self.e,'visual_backend'):self.e.visual_backend.close()
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.output=[];self.e=Interpreter(base_directory=self.folder.name,output_fn=self.output.append)
    def test_table_create_equivalence_and_mixed_optional_terminators(self):
        for word in ('make','create'):
            self.e.run(f'{word} table named soldier. set soldier.health=100. print soldier.health.')
        self.assertEqual(self.output,['100','100'])
        self.e.run('make table named unit\nset unit.health=(\n1.5+2.5\n)\nprint unit.health. make table named other. print length(other)')
        self.assertEqual(self.output[-2:],['4','0'])
    def test_file_creation_never_overwrites_and_accepts_text_paths(self):
        self.e.run('make file named text soldiers.txt end text\nwrite "saved" to file "soldiers.txt"')
        with self.assertRaises(DeltaTextError):self.e.run('make file "soldiers.txt"')
        self.assertEqual((Path(self.folder.name).resolve()/'soldiers.txt').read_text(),'saved')
        self.e.run('create file "old.txt". make file named "new.txt".')
        self.assertEqual((Path(self.folder.name).resolve()/'old.txt').read_bytes(),(Path(self.folder.name).resolve()/'new.txt').read_bytes())
    def test_history_scope_failed_and_skipped_creation(self):
        self.e.run('global make table named soldier\nthen if soldier was created\nprint "created"\nend then if\nif true\nlocal make table named temporary\ncheck if temporary was created,store in exists\nprint exists\nend if\nif false\nmake table named skipped\nend if\ncheck if skipped was created,store in absent\nprint absent')
        self.assertEqual(self.output,['created','true','false'])
        self.e.run('plet fixed=1')
        with self.assertRaises(DeltaTextError):self.e.run('make table named fixed')
        self.assertEqual(self.e.scope.lookup('fixed').value,1)
        with self.assertRaises(DeltaTextError):self.e.run('print temporary')
    def test_invalid_forms_and_safe_preview(self):
        for source in ('make','make folder named "x"','make dragon named x','make button named b','make button using gui.button','global make file "x"'):
            with self.subTest(source=source),self.assertRaises(DeltaTextError) as caught:compile_source(source)
            self.assertEqual(caught.exception.code,'DT2501')
        source='make table soldier'
        issue=analyze(source,live=False)[0]
        self.assertTrue(issue['fixes'],issue)
        repaired=apply_fix(source,issue['fixes'][0]);self.assertEqual(repaired,'make table named soldier');compile_source(repaired)
        self.assertEqual(issue['line'],1)
        self.assertEqual(analyze('make folder',live=True)[0]['severity'],'error')
        self.assertEqual(analyze('make table',live=True)[0]['severity'],'warning')
    def test_make_remains_a_usable_name_and_existing_member(self):
        self.e.run('let make=2\nfunction identity(make)\nreturn make\nend function\nprint identity(make)')
        self.assertEqual(self.output,['2'])
        compile_source('import animation\ncall animation.make("x",target,"x",1)')
        compile_source('open file "x"')  # OPEN is restored alongside MAKE.
    def test_gui_graphics_game_animation_share_existing_constructors(self):
        self.e.run('import gui as ui\nimport graphics\nimport game2d\nimport animation\nmake window named window using ui.window("main","MAKE",300,200)\nmake button named button using ui.button("go","Go",0,0,80,30)\nmake object named box using graphics.entity("box",0,0,10,10)\nmake scene named scene using game2d.scene("second")\nmake animation named move using animation.make("move",box,"x",0.02)\ncall animation.keyframe(move,0.02,50)\nmake timeline named line using animation.timeline("line")\ncall animation.add(line,move)\ncall animation.start(line)\ncall animation.run()\nprint box.x\ncheck if button was created,store in made\nprint made')
        self.assertEqual(self.output,['50','true'])
        self.e.run('call ui.close()')
        self.e.visual_backend.close()
    def test_wrong_constructor_and_permanent_destination_have_no_creation_effect(self):
        self.e.run('import gui\nplet fixed=1\nlet evaluated=false\nfunction side()\nset evaluated=true\nreturn "text"\nend function')
        for source in ('make button named bad using gui.window(side(),"bad",100,100)','make window named fixed using gui.window("main","bad",100,100)'):
            with self.assertRaises(DeltaTextError):self.e.run(source)
        self.assertFalse(self.e.scope.lookup('evaluated').value);self.assertFalse(self.e.gui_backend.windows)
    def test_existing_protected_file_service_is_used(self):
        from deltatext_studio.worker import ProtectedFiles
        path=Path(self.folder.name).resolve()/'source.dt';path.write_text('print "safe"')
        self.e.files=ProtectedFiles(self.folder.name,[str(path)])
        with self.assertRaises(DeltaTextError):self.e.run('make file named "source.dt"')
        self.assertEqual(path.read_text(),'print "safe"')
    def test_new_examples_preserve_trees_with_optional_or_explicit_periods(self):
        for path in (Path(__file__).resolve().parents[1]/'examples/make').glob('*.dt'):
            source=path.read_text()
            explicit='\n'.join(line+'.' if line.strip() and not line.lstrip().startswith('#!') else line for line in source.splitlines())
            self.assertEqual(compile_source(source),compile_source(explicit,legacy=True),path)
    def test_make_gui_creation_steps_through_existing_debugger(self):
        from deltatext_studio.debugger import DebugInterpreter
        class Session:
            step=False;pause_requested=False
            def __init__(self):self.breakpoints={2,3};self.pauses=[]
            def poll(self):pass
            def pause(self,engine,token,reason):self.pauses.append(token.line);self.breakpoints.discard(token.line)
        session=Session();e=DebugInterpreter(session,output_fn=lambda value:None)
        try:e.run('import gui\nmake window named win using gui.window("main","debug",100,100)\nmake button named button using gui.button("go","Go",0,0,50,30)\ncall gui.close()')
        finally:
            if hasattr(e,'gui_backend'):e.gui_backend.close()
        self.assertEqual(session.pauses,[2,3])
    def test_make_audio_uses_existing_loader_and_resource_history(self):
        import wave
        from PySide6.QtMultimedia import QMediaDevices
        with wave.open(str(Path(self.folder.name).resolve()/'tone.wav'),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b'\0\0'*800)
        if not QMediaDevices.audioOutputs():return
        try:
            self.e.run('import audio\nmake sound named tone using audio.sound("tone.wav")\ncheck if tone was created,store in made\nprint made\ncall audio.unload(tone)')
            self.assertEqual(self.output,['true'])
        finally:
            if hasattr(self.e,'visual_backend'):self.e.visual_backend.close()
    def test_all_gui_make_kinds_reuse_native_controls(self):
        from PySide6.QtGui import QImage
        self.e.run('import gui\nimport graphics\nmake window named win using gui.window("main","Kinds",300,200)')
        for kind in ('button','label','input','password','multiline','checkbox','radio','slider','progress','dropdown'):
            self.e.run(f'make {kind} named control using gui.{kind}("{kind}","value",0,0,50,25)')
            self.assertIn(kind,self.e.gui_backend.elements)
        for kind in ('panel','scroll'):
            self.e.run(f'make {kind} named container using gui.{kind}("{kind}",0,0,100,100)')
        image=QImage(4,4,QImage.Format.Format_ARGB32);image.fill(0xff00ff00);image.save(str(Path(self.folder.name).resolve()/'image.png'))
        self.e.run('make image named label using gui.image("picture","image.png",0,0,30,30)\nmake image named texture using graphics.image("image.png")\nmake sprite named sprite using graphics.sprite("sprite",texture,0,0,30,30)')
        self.assertEqual(self.e.scope.lookup('sprite').value['name'],'sprite')
    def test_argument_side_effect_cannot_allocate_into_a_new_permanent_destination(self):
        self.e.run('import gui\nfunction name()\nglobal plet win=1\nreturn "main"\nend function')
        with self.assertRaises(DeltaTextError):self.e.run('make window named win using gui.window(name(),"bad",100,100)')
        self.assertFalse(self.e.gui_backend.windows)
