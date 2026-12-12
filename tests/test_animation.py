import os,unittest,time
from decimal import Decimal
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext.catalog import resolve_libraries


class AnimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.output=[];self.e=Interpreter(output_fn=self.output.append)
        self.e.run('import graphics. import animation. call graphics.window("test",300,200). let box=graphics.entity("box",10,20,20,20,"red"). let move=animation.make("move",box,"x",1). call animation.keyframe(move,1,110).')
        self.a=self.e.animation_backend;self.move=self.a.handles['move'];self.box=self.e.scope.lookup('box').value
    def tearDown(self):
        for value in list(self.a.handles.values()):
            if not value.closed and value.parent is None:self.a.unload(value)
        self.e.visual_backend.close()
        if hasattr(self.e,'gui_backend'):self.e.gui_backend.close()
        self.app.processEvents()
    def test_elapsed_interpolation_easing_colors_and_scale(self):
        self.a.apply(self.move,.5);self.assertEqual(self.box['x'],60)
        self.a.easing(self.move,'ease_in');self.a.apply(self.move,.5);self.assertEqual(self.box['x'],35)
        self.e.run('let color=animation.make("color",box,"color",1). call animation.keyframe(color,1,"blue"). let scale=animation.make("scale",box,"scale",1). call animation.keyframe(scale,1,2).')
        self.a.apply(self.a.handles['color'],.5);self.assertEqual(list(self.box['color']),[128,0,128,255])
        self.a.apply(self.a.handles['scale'],.5);self.assertEqual(self.box['width'],30)
        self.a.easing(self.move,'linear')
        self.e.run('let group=animation.timeline("group"). call animation.add(group,move). call animation.easing(group,"ease_in").')
        self.a.apply(self.a.handles['group'],.5);self.assertEqual(self.box['x'],35)
    def test_actual_timer_pause_resume_restart_and_history(self):
        self.e.run('call animation.start(move). call animation.run(0.04). call animation.pause(move). check if move was started,store in started. check if move was paused,store in paused.')
        x=self.box['x'];self.app.processEvents();self.assertEqual(self.box['x'],x)
        self.assertGreater(x,10);self.assertTrue(self.e.scope.lookup('started').value);self.assertTrue(self.e.scope.lookup('paused').value)
        self.e.run('call animation.speed(move,100). call animation.resume(move). call animation.run(). check if move was completed,store in finished.')
        self.assertEqual(self.box['x'],110);self.assertTrue(self.e.scope.lookup('finished').value)
        self.e.run('call animation.restart(move). call animation.stop(move). check if move was stopped,store in stopped.')
        self.assertTrue(self.e.scope.lookup('stopped').value)
    def test_timeline_callbacks_gui_and_cleanup(self):
        self.e.run('import gui. let window=gui.window("main","Fade",200,100). let label=gui.label("label","Fade",0,0,100,30). let fade=animation.make("fade",label,"opacity",0.04). call animation.keyframe(fade,0.04,0.2). let line=animation.timeline("line"). call animation.add(line,move). call animation.add(line,fade,0.01). let finished=0. function done(). set finished=finished+1. end function. call animation.on_complete(line,done). call animation.speed(line,100). call animation.start(line). call animation.run().')
        self.assertEqual(self.e.scope.lookup('finished').value,1)
        self.assertEqual(self.e.gui_backend.elements['label']['opacity'],Decimal('0.2'))
        self.e.run('call gui.close().');self.assertNotIn('fade',self.a.handles);self.assertNotIn('line',self.a.handles)
        self.e.run('call graphics.remove(box).');self.assertNotIn('move',self.a.handles)
    def test_loop_limits_conflicts_and_permanent_targets(self):
        self.e.run('call animation.loop(move). call animation.speed(move,100). call animation.start(move). call animation.run(0.06).')
        self.assertTrue(self.a.clock.isActive());self.assertNotIn('completed',self.move.actions)
        self.e.run('let other=animation.make("other",box,"x",1). call animation.keyframe(other,1,90).')
        with self.assertRaises(DeltaTextError):self.e.run('call animation.start(other).')
        self.e.run('call animation.stop(move). plet permanent=box.')
        with self.assertRaises(DeltaTextError):self.e.run('call animation.start(move).')
        for source in ('call animation.speed(move,0).','call animation.keyframe(move,2,4).','call animation.easing(move,"unknown").'):
            with self.assertRaises(DeltaTextError):self.e.run(source)
        self.assertNotIn('animation',resolve_libraries('game2d'));self.assertIn('animation',resolve_libraries('game2d',('animation',)))
    def test_callback_error_propagates_and_example_programs(self):
        self.e.run('function bad(). print 1/0. end function. call animation.on_complete(move,bad). call animation.speed(move,100). call animation.start(move).')
        with self.assertRaises(DeltaTextError):self.e.run('call animation.run().')
        from pathlib import Path
        for name in ('animation-graphics','animation-gui'):
            e=Interpreter(output_fn=lambda value:None)
            try:e.run((Path(__file__).resolve().parents[1]/f'examples/development/{name}.dt').read_text())
            finally:
                for value in list(e.animation_backend.handles.values()):
                    if value.parent is None and not value.closed:e.animation_backend.unload(value)
                e.visual_backend.close()
                if hasattr(e,'gui_backend'):e.gui_backend.close()
    def test_rendered_position_rotation_and_closing_cancels_resources(self):
        self.a.apply(self.move,.5)
        self.e.run('set box.rotation=90. call animation.start(move).')
        self.a.apply(self.move,.5)
        window=self.e.visual_backend.window;window.show();self.app.processEvents()
        pixels=window.grab().toImage();ratio=pixels.devicePixelRatio()
        self.assertGreater(pixels.pixelColor(round(65*ratio),round(25*ratio)).red(),200)
        self.e.run('call graphics.close().');self.assertFalse(self.a.handles);self.assertFalse(self.a.clock.isActive())
    def test_scale_conflicts_and_completion_callback_can_close_target(self):
        self.e.run('let size=animation.make("size",box,"scale",1). call animation.keyframe(size,1,2). let width=animation.make("width",box,"width",1). call animation.keyframe(width,1,60). let group=animation.timeline("group"). call animation.add(group,size).')
        with self.assertRaises(DeltaTextError):self.e.run('call animation.add(group,width).')
        self.e.run('function close_window(). call graphics.close(). end function. call animation.on_complete(move,close_window). call animation.speed(move,100). call animation.start(move). call animation.run().')
        self.assertFalse(self.a.handles)
