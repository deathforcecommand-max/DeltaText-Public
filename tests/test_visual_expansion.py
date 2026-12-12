import os,tempfile,unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt

class VisualExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.engine=Interpreter(base_directory=self.folder.name,output_fn=lambda value:None)
    def tearDown(self):
        backend=getattr(self.engine,'visual_backend',None)
        if backend:
            backend.close()
            if backend.window:backend.window.deleteLater()
        self.app.processEvents()
    def test_independent_import_and_shared_identity(self):
        self.engine.run('import graphics. import game2d.')
        self.assertIs(self.engine.modules['builtin:graphics'].backend,self.engine.modules['builtin:game2d'].backend)
    def test_actual_pixels_camera_layers_transparency_clip_and_resize(self):
        self.engine.run('import graphics. call graphics.window("Shared",100,100). call graphics.camera(10,0). call graphics.layer(2). call graphics.rect(20,10,30,30,"red"). call graphics.layer(1). call graphics.rect(20,10,30,30,"blue"). call graphics.clip(70,70,10,10). call graphics.layer(3). call graphics.rect(70,70,30,30,"lime"). call graphics.run(2).')
        game=self.engine.visual_backend;image=game.window.grab().toImage();ratio=image.devicePixelRatio()
        self.assertGreater(image.pixelColor(round(15*ratio),round(15*ratio)).red(),200)
        self.assertGreater(image.pixelColor(round(65*ratio),round(75*ratio)).green(),200)
        self.assertLess(image.pixelColor(round(85*ratio),round(85*ratio)).green(),50)
        game.resize(120,110);self.assertEqual(game.window.width(),120)
    def test_image_unload_budget_and_permanent_guards(self):
        image=QImage(4,4,QImage.Format.Format_ARGB32);image.fill(Qt.GlobalColor.red);image.save(str(Path(self.folder.name).resolve()/'x.png'))
        self.engine.run('import graphics. let image=graphics.image("x.png"). let p=graphics.sprite("p",image,0,0,10,10).')
        with self.assertRaises(DeltaTextError):self.engine.run('call graphics.unload(image).')
        self.engine.run('call graphics.remove(p). call graphics.unload(image).')
        self.assertEqual(self.engine.visual_backend.image_pixels,0)
        self.engine.run('let p=graphics.entity("q",0,0,10,10). plet fixed=p.')
        with self.assertRaises(DeltaTextError):self.engine.run('call graphics.scale(p,2,2).')
    def test_bad_transform_values_have_language_errors(self):
        self.engine.run('import graphics.')
        for source in ('call graphics.camera(0,0,0).','call graphics.clip(0,0,-1,2).','call graphics.layer(10001).'):
            with self.assertRaises(DeltaTextError):self.engine.run(source)
