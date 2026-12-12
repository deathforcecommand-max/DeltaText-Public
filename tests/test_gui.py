import os,tempfile,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt,QTimer
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError


class GUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.engine=Interpreter(base_directory=self.folder.name,output_fn=lambda value:None)
        self.engine.run('import gui. let window=gui.window("main","Test",400,300).')
    def tearDown(self):
        self.engine.gui_backend.close();self.app.processEvents()
    def test_real_widgets_events_and_property_tables(self):
        self.engine.run('let count=0. let button=gui.button("go","Go",10,10,100,30). let entry=gui.input("name","",10,50,200,30). function clicked(). set count=count+1. end function. function changed(value). set button.text=value. end function. call gui.on(button,"click",clicked). call gui.on(entry,"text_changed",changed).')
        backend=self.engine.gui_backend
        QTest.mouseClick(backend.elements['go'].widget,Qt.MouseButton.LeftButton)
        QTest.keyClicks(backend.elements['name'].widget,'DeltaText')
        self.assertEqual(self.engine.scope.lookup('count').value,1)
        self.assertEqual(backend.elements['go']['text'],'DeltaText')
        self.assertEqual(backend.elements['go'].widget.text(),'DeltaText')
        self.engine.run('set button.x=25. set entry.text="Hello". check if button was changed,store in wasChanged.')
        self.assertEqual(backend.elements['go'].widget.x(),25)
        self.assertTrue(self.engine.scope.lookup('wasChanged').value)
    def test_all_controls_layout_and_multiwindow_cleanup(self):
        self.engine.run('let panel=gui.panel("panel",0,0,200,250). call gui.layout(panel,"vertical"). let note=gui.multiline("note","hello",0,0,80,30,panel). let check=gui.checkbox("check","yes",0,0,80,30,panel). let radio=gui.radio("radio","one",0,0,80,30,panel). let slide=gui.slider("slide","",0,0,80,30,panel). let progress=gui.progress("progress","",0,0,80,30,panel). let menu=gui.dropdown("menu","",0,0,80,30,panel). call gui.options(menu,["one","two"]). set menu.value=1. set check.checked=true. set slide.value=40. set progress.value=60. let scroll=gui.scroll("scroll",220,0,100,200). let second=gui.window("second","Two",200,100).')
        backend=self.engine.gui_backend
        self.assertEqual(backend.elements['menu'].widget.currentText(),'two')
        self.assertEqual(backend.elements['menu']['text'],'two')
        self.assertTrue(backend.elements['check'].widget.isChecked())
        self.assertEqual(backend.elements['slide'].widget.value(),40)
        self.engine.run('call gui.close(window).')
        self.assertFalse(backend.elements.get('panel'));self.assertIn('second',backend.elements)
        self.engine.run('call gui.close().');self.assertFalse(backend.elements)
    def test_window_loop_and_callback_errors_are_language_errors(self):
        QTimer.singleShot(40,lambda:self.engine.gui_backend.close())
        self.engine.run('call gui.run().')
        self.assertFalse(self.engine.gui_backend.windows)
        self.engine.run('let window=gui.window("again","Again",100,100). let button=gui.button("bad","Bad",0,0,50,30). function bad(). print 1/0. end function. call gui.on(button,"click",bad).')
        with self.assertRaises(DeltaTextError):self.engine.run('call gui.click(button).')
    def test_invalid_and_permanent_assignments_do_not_change_state(self):
        self.engine.run('let label=gui.label("label","hello",0,0,100,30).')
        with self.assertRaises(DeltaTextError):self.engine.run('set label.checked=true.')
        self.assertFalse(self.engine.scope.lookup('label').value['checked'])
        self.engine.run('plet frozen=label.')
        with self.assertRaises(DeltaTextError):self.engine.run('set label.text="changed".')
        self.assertEqual(self.engine.scope.lookup('label').value['text'],'hello')
        for source in ('call gui.button("label","duplicate",0,0,20,20).','call gui.on(window,"nonsense",1).'):
            with self.assertRaises(DeltaTextError):self.engine.run(source)

    def test_example_apps_and_calculator_behavior(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/'examples/development'
        for name in ('calculator','login','health','settings','controls'):
            engine=Interpreter(output_fn=lambda value:None)
            def interact(engine=engine,name=name):
                backend=engine.gui_backend
                if name=='calculator':
                    backend.click(backend.elements['calculate'])
                    self.assertEqual(backend.elements['answer']['text'],'13')
                elif name=='login':
                    backend.assign(backend.elements['user'],'text','demo')
                    backend.assign(backend.elements['password'],'text','example')
                    backend.click(backend.elements['login_action'])
                    self.assertIn('not authentication',backend.elements['result']['text'])
                elif name=='health':
                    backend.click(backend.elements['damage']);self.assertEqual(backend.elements['bar']['value'],90)
                    backend.click(backend.elements['heal']);self.assertEqual(backend.elements['bar']['value'],100)
                elif name=='settings':
                    backend.assign(backend.elements['volume'],'value',30)
                    self.assertEqual(backend.elements['status']['text'],'30')
                elif name=='controls':
                    backend.assign(backend.elements['check'],'checked',True)
                    self.assertTrue(backend.elements['button']['enabled'])
                    backend.click(backend.elements['button']);self.assertEqual(backend.elements['label']['text'],'Edit these notes')
                backend.close()
            failures=[]
            def finish(interact=interact,engine=engine,failures=failures):
                try:interact()
                except BaseException as error:failures.append(error)
                finally:engine.gui_backend.close()
            QTimer.singleShot(100,finish)
            try:
                engine.run((root/f'{name}-gui.dt').read_text())
                self.assertEqual(failures,[])
            finally:engine.gui_backend.close();self.app.processEvents()

    def test_image_rendering_and_shared_resource_cleanup(self):
        from PySide6.QtGui import QImage
        image=QImage(8,8,QImage.Format.Format_ARGB32);image.fill(Qt.GlobalColor.red)
        image.save(str(Path(self.folder.name).resolve()/'image.png'))
        self.engine.run('let picture=gui.image("picture","image.png",20,20,40,40). call gui.run(0.05).')
        backend=self.engine.gui_backend;handle=backend.elements['picture']
        pixels=handle.widget.grab().toImage();ratio=pixels.devicePixelRatio()
        self.assertGreater(pixels.pixelColor(round(10*ratio),round(10*ratio)).red(),200)
        with self.assertRaises(DeltaTextError):backend.visual.unload(handle.image)
        self.engine.run('call gui.close(window).')
        self.assertEqual(backend.image_pixels,0);self.assertEqual(backend.visual.image_pixels,0)
