"""Independent audio controls over the same resource loader as game2d."""
import time,wave
from decimal import Decimal
from ..data import Builtin,ModuleValue


class Audio:
    def __init__(self,engine):
        from .game2d import create_module
        self.engine=engine;self.game=create_module(engine).backend
        self.master_level=1.;self.channel={'sound':1.,'music':1.};self.muted=False
    def level(self,value):
        number=self.game.number(value)
        if not 0<=number<=1:self.game.fail('Audio levels must be between zero and one.')
        return number
    def require(self,value):return self.game.require_audio(value)
    def load(self,path,kind):
        resolved=self.game.asset(path)
        if kind=='sound':
            try:
                with wave.open(str(resolved),'rb') as source:
                    if source.getcomptype()!='NONE':raise ValueError
            except (wave.Error,EOFError,ValueError,OSError):self.game.fail('Sound effects need a valid PCM WAV file; use audio.music for other supported formats.')
        value=self.game.load_audio(path,True);value.kind=kind;self.gain(value);return value
    def gain(self,value):
        level=0 if self.muted else value.logical_volume*self.master_level*self.channel[value.kind]
        (value.output or value.player).setVolume(level)
    def refresh(self):
        for value in self.game.audio:
            if not value.closed:self.gain(value)
    def volume(self,value,level):
        value=self.require(value);value.logical_volume=self.level(level);self.gain(value)
    def master(self,level):self.master_level=self.level(level);self.refresh()
    def channel_volume(self,kind,level):self.channel[kind]=self.level(level);self.refresh()
    def mute(self,enabled=True):self.muted=self.engine.boolean(self.game.token,enabled);self.refresh()
    def play(self,value):
        value=self.require(value);value.finished=False;value.manual_stop=False;self.gain(value);value.player.play()
    def pause(self,value):
        value=self.require(value)
        if value.output is None:self.game.fail('Use audio.sound rather than legacy game2d.sound for position-preserving pause/resume.')
        value.player.pause()
    def stop(self,value):
        value=self.require(value);value.manual_stop=True;value.player.stop();value.actions.add('stopped')
    def repeat(self,value,enabled=True):
        value=self.require(value);enabled=self.engine.boolean(self.game.token,enabled)
        if value.output is None:
            from PySide6.QtMultimedia import QSoundEffect
            value.player.setLoopCount(QSoundEffect.Infinite if enabled else 1)
        else:value.player.setLoops(-1 if enabled else 1)
    def unload(self,value):
        value=self.require(value);value.manual_stop=True;value.player.stop();value.player.setSource(self.game.QUrl())
        value.closed=True;value.callback=None;value.player.deleteLater()
        if value.output:value.output.deleteLater()
        self.game.audio.remove(value)
    def on_complete(self,value,callback):self.require(value).callback=self.game.handler(callback,0)
    def run(self,seconds):
        delay=self.game.number(seconds)
        if not 0<delay<=3600:self.game.fail('Audio event processing needs seconds greater than zero and at most 3600.')
        loop=self.game.QEventLoop();timer=self.game.QTimer();start=time.monotonic();error=[]
        def tick():
            try:
                self.engine.tick(self.game.token)
                if self.game.error:
                    problem=self.game.error;self.game.error=None;raise problem
                if time.monotonic()-start>=delay:loop.quit()
            except BaseException as problem:error.append(problem);loop.quit()
        timer.timeout.connect(tick);timer.start(10)
        try:loop.exec()
        finally:timer.stop()
        if error:raise error[0]


def create_module(engine,name='audio'):
    service=getattr(engine,'audio_backend',None)
    if service is None:service=Audio(engine);engine.audio_backend=service
    exports={}
    def add(name,lo,hi,callback):
        def invoke(e,token,args):service.game.token=token;return callback(*args)
        exports[name]=Builtin('audio.'+name,invoke,lo,hi)
    add('sound',1,1,lambda path:service.load(path,'sound'));add('music',1,1,lambda path:service.load(path,'music'))
    for key,lo,hi in (('play',1,1),('pause',1,1),('stop',1,1),('volume',2,2),('master',1,1),('mute',0,1),('unload',1,1),('on_complete',2,2),('run',1,1)):
        add(key,lo,hi,getattr(service,key))
    add('loop',1,2,service.repeat)
    add('resume',1,1,service.play);add('unmute',0,0,lambda:service.mute(False))
    add('sound_volume',1,1,lambda value:service.channel_volume('sound',value))
    add('music_volume',1,1,lambda value:service.channel_volume('music',value))
    add('completed',1,1,lambda value:service.require(value).finished)
    def position(value):
        value=service.require(value)
        if value.output is None:service.game.fail('Legacy game2d.sound has no playback position. Load with audio.sound or audio.music for position and pause/resume.')
        return int(value.player.position())
    add('position',1,1,position)
    add('close',0,0,service.game.release_audio)
    module=ModuleValue('audio',exports);module.backend=service;return module
