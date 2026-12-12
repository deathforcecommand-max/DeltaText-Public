import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')

@unittest.skipUnless(importlib.util.find_spec('PySide6'),'game2d needs the Studio environment')
class Game2DTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.output=[]; self.engine=Interpreter(base_directory=self.folder.name,output_fn=self.output.append,max_steps=10000)
    def tearDown(self):
        module=self.engine.modules.get('builtin:game2d')
        if module:
            module.backend.close()
            if module.backend.window:module.backend.window.deleteLater()
        self.app.processEvents()
    def game(self):return self.engine.modules['builtin:game2d'].backend

    def test_real_rendered_shapes_and_entity_pixels(self):
        self.engine.run('import game2d. call game2d.window("Shapes",200,200). call game2d.rect(10,10,40,40,"red"). call game2d.circle(100,100,15,"blue"). call game2d.line(0,150,180,150,"white",2). call game2d.text("DFU",10,180). let p=game2d.entity("player",140,10,30,30,"lime"). call game2d.run(3).')
        image=self.game().window.grab().toImage()
        ratio=image.devicePixelRatio()
        self.assertGreater(image.pixelColor(round(20*ratio),round(20*ratio)).red(),200)
        self.assertGreater(image.pixelColor(round(100*ratio),round(100*ratio)).blue(),200)
        self.assertGreater(image.pixelColor(round(150*ratio),round(20*ratio)).green(),200)
        self.assertEqual(self.game().frame_count,3)

    def test_held_pressed_released_keyboard_and_frame_independent_movement(self):
        from PySide6.QtCore import QTimer,Qt
        from PySide6.QtTest import QTest
        self.engine.run('import game2d. call game2d.window("Input",200,200). let p=game2d.entity("p",0,0,20,20). let downs=0. let ups=0. function down(key). set downs=downs+1. end function. function up(key). set ups=ups+1. end function. function update(dt). if game2d.key("D"). call game2d.move(p,100*dt,0). end if. end function. call game2d.on("key_down",down). call game2d.on("key_up",up). call game2d.on("update",update).')
        original=self.game().frame
        def frame():
            if self.game().frame_count==0:QTest.keyPress(self.game().window,Qt.Key.Key_D)
            if self.game().frame_count==3:QTest.keyRelease(self.game().window,Qt.Key.Key_D)
            original()
        self.game().frame=frame
        self.engine.run('call game2d.run(8).')
        self.assertGreater(self.engine.scope.lookup('p').value['x'],0)
        self.assertEqual(self.engine.scope.lookup('downs').value,1)
        self.assertEqual(self.engine.scope.lookup('ups').value,1)

    def test_collision_enter_events_timers_pause_and_restart(self):
        self.engine.run('import game2d. call game2d.window("Collision",200,200). let a=game2d.entity("a",0,0,30,30). let b=game2d.entity("b",10,10,30,30). let hits=0. let ticks=0. function collide(x,y). set hits=hits+1. end function. function timer(). set ticks=ticks+1. end function. function reset(). set ticks=0. end function. call game2d.on("collision",collide). call game2d.on("restart",reset). call game2d.timer(0.01,timer). call game2d.run(4). print hits, ticks, game2d.overlap(a,b),game2d.inside(a),game2d.circles(0,0,10,5,5,10). call game2d.restart(). print ticks.')
        self.assertEqual(self.output,['1 1 true true true','0'])

    def test_transparent_scaled_rotated_sprite(self):
        from PySide6.QtGui import QImage,QColor
        image=QImage(10,10,QImage.Format.Format_ARGB32); image.fill(QColor(255,0,0,128))
        image.save(str(Path(self.folder.name).resolve()/'sprite.png'))
        self.engine.run('import game2d. call game2d.window("Sprite",100,100). let image=game2d.image("sprite.png"). let p=game2d.sprite("p",image,20,20,40,20). set p.rotation=90. call game2d.run(2).')
        image=self.game().window.grab().toImage(); ratio=image.devicePixelRatio()
        color=image.pixelColor(round(40*ratio),round(30*ratio))
        self.assertTrue(100<color.red()<200)
        self.assertEqual(color.green(),0)

    def test_callback_errors_propagate_and_bad_parameters_do_not_crash(self):
        with self.assertRaises(DeltaTextError) as caught:
            self.engine.run('import game2d. call game2d.window("Error",100,100). function update(dt). print 1/0. end function. call game2d.on("update",update). call game2d.run(3).')
        self.assertEqual(caught.exception.code,'DT2003')
        for source in ('call game2d.window("Bad",0,100).','call game2d.on("unknown",1).','call game2d.sound("missing.wav").'):
            with self.assertRaises(DeltaTextError):self.engine.run(source)

    def test_mouse_events_pause_visibility_and_removed_entities(self):
        from PySide6.QtCore import QTimer,Qt,QPoint
        from PySide6.QtTest import QTest
        self.engine.run('import game2d. call game2d.window("Mouse",100,100). let p=game2d.entity("p",0,0,10,10). let clicks=0. let updates=0. function mouse(button,x,y). set clicks=clicks+1. end function. function update(dt). set updates=updates+1. end function. call game2d.on("mouse_down",mouse). call game2d.on("update",update). call game2d.pause(true). call game2d.hide(p).')
        QTimer.singleShot(5,lambda:QTest.mousePress(self.game().window,Qt.MouseButton.LeftButton,pos=QPoint(25,30)))
        QTimer.singleShot(25,lambda:QTest.mouseRelease(self.game().window,Qt.MouseButton.LeftButton,pos=QPoint(25,30)))
        self.engine.run('call game2d.run(4). print clicks,updates,game2d.mouse(),game2d.mouse_button(1). call game2d.show(p). call game2d.remove(p).')
        self.assertEqual(self.output,['1 0 [25, 30] false'])
        with self.assertRaises(DeltaTextError):self.engine.run('call game2d.move(p,1,0).')

    def test_invalid_graphics_and_audio_handles_are_specific_errors(self):
        self.engine.run('import game2d. call game2d.window("Validation",100,100).')
        for source in ('call game2d.circle(0,0,-1,"red").', 'call game2d.rect(0,0,1,1,"not-a-color").',
                       'call game2d.circles(0,0,-1,1,1,1).', 'call game2d.play(1).',
                       'call game2d.volume(1,2).', 'call game2d.timer(0,1).'):
            with self.subTest(source=source),self.assertRaises(DeltaTextError) as caught:self.engine.run(source)
            self.assertEqual(caught.exception.code,'DT5001')

    def test_real_wav_audio_api_or_clear_missing_device_diagnostic(self):
        import wave
        from PySide6.QtMultimedia import QMediaDevices
        from PySide6.QtTest import QTest
        with wave.open(str(Path(self.folder.name).resolve()/'tone.wav'),'wb') as sound:
            sound.setnchannels(1); sound.setsampwidth(2); sound.setframerate(8000)
            sound.writeframes(b'\0\0'*800)
        self.engine.run('import game2d. call game2d.window("Audio API",100,100).')
        if not QMediaDevices.audioOutputs():
            with self.assertRaises(DeltaTextError) as caught:self.engine.run('let effect=game2d.sound("tone.wav").')
            self.assertEqual(caught.exception.code,'DT5001')
            self.assertIn('output device',caught.exception.message)
            return
        self.engine.run('let effect=game2d.sound("tone.wav"). call game2d.volume(effect,0). let music=game2d.music("tone.wav"). call game2d.volume(music,0).')
        QTest.qWait(100)
        self.engine.run('call game2d.play(effect). call game2d.play(music). call game2d.run(4). call game2d.stop(effect). call game2d.stop(music).')
        with self.assertRaises(DeltaTextError):self.engine.run('call game2d.volume(effect,2).')
