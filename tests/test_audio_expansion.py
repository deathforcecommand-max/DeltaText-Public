import os,tempfile,wave,unittest,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QMediaDevices
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError

class AudioExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        with wave.open(str(Path(self.folder.name).resolve()/'tone.wav'),'wb') as sound:
            sound.setnchannels(1);sound.setsampwidth(2);sound.setframerate(8000);sound.writeframes(b'\0\0'*8000)
        self.engine=Interpreter(base_directory=self.folder.name,output_fn=lambda value:None)
        self.engine.run('import audio.')
    def tearDown(self):
        self.engine.visual_backend.close();self.app.processEvents()
    def test_independence_and_invalid_controls(self):
        self.assertIsNone(self.engine.visual_backend.window)
        for code in ('call audio.volume(1,0).','call audio.position(1).','call audio.master(2).','call audio.sound("missing.wav").','call audio.run(0).'):
            with self.assertRaises(DeltaTextError):self.engine.run(code)
    def test_native_pause_resume_mixer_completion_and_history(self):
        if not QMediaDevices.audioOutputs():
            with self.assertRaisesRegex(DeltaTextError,'output device'):self.engine.run('let sound=audio.sound("tone.wav").')
            return
        self.engine.run('let sound=audio.sound("tone.wav"). call audio.volume(sound,0). call audio.play(sound). call audio.run(0.15). call audio.pause(sound).')
        handle=self.engine.scope.lookup('sound').value
        self.assertIn('played',handle.actions);self.assertIn('paused',handle.actions)
        self.engine.run('check if sound was played,store in played. check if sound was paused,store in paused. call audio.master(0.5). call audio.sound_volume(0.5). call audio.mute().')
        self.assertTrue(self.engine.scope.lookup('played').value);self.assertTrue(self.engine.scope.lookup('paused').value)
        self.assertEqual(handle.output.volume(),0)
        self.engine.run('call audio.volume(sound,0.8). call audio.unmute(). call audio.loop(sound,true).')
        self.assertAlmostEqual(handle.output.volume(),.2,places=5)
        self.assertEqual(handle.player.loops(),-1)
        self.engine.run('call audio.loop(sound,false). call audio.volume(sound,0). let finishedCalls=0. function done(). set finishedCalls=finishedCalls+1. end function. call audio.on_complete(sound,done).')
        self.engine.run('call audio.unmute(). call audio.resume(sound).')
        deadline=time.monotonic()+4
        while not handle.finished and time.monotonic()<deadline:self.engine.run('call audio.run(0.1).')
        self.engine.run('check if sound was completed,store in completed.')
        self.assertTrue(self.engine.scope.lookup('completed').value)
        self.assertEqual(self.engine.scope.lookup('finishedCalls').value,1)
        self.engine.run('call audio.unload(sound).');self.assertTrue(handle.closed)
    def test_preloaded_audio_survives_creating_window_and_stop_is_not_completion(self):
        if not QMediaDevices.audioOutputs():return
        self.engine.run('let sound=audio.sound("tone.wav"). import graphics. call graphics.window("audio",100,100). call audio.volume(sound,0). call audio.play(sound). call audio.stop(sound).')
        handle=self.engine.scope.lookup('sound').value
        self.assertIn(handle,self.engine.visual_backend.audio)
        self.assertIn('stopped',handle.actions);self.assertNotIn('completed',handle.actions)
        self.engine.visual_backend.close();self.assertTrue(handle.closed)
        self.engine.visual_backend.window.deleteLater()
    def test_legacy_position_is_rejected_and_cleanup_drops_callbacks(self):
        if not QMediaDevices.audioOutputs():return
        self.engine.run('import game2d. let legacy=game2d.sound("tone.wav").')
        with self.assertRaisesRegex(DeltaTextError,'no playback position'):self.engine.run('print audio.position(legacy).')
        self.engine.run('let sound=audio.sound("tone.wav"). function done(). print "done". end function. call audio.on_complete(sound,done).')
        handle=self.engine.scope.lookup('sound').value;self.assertIsNotNone(handle.callback)
        self.engine.run('call audio.close().');self.assertIsNone(handle.callback);self.assertTrue(handle.closed)
