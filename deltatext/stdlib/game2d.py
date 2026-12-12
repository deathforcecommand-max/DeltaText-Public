"""Small event-driven 2D library. Qt is loaded only when game2d is imported."""
import math
import time
from decimal import Decimal
from itertools import combinations
from pathlib import Path

from ..catalog import GAME_DOCS
from ..data import Builtin, UserFunction, TableValue, ListValue, ModuleValue
from ..errors import DeltaTextError

EVENTS={'update':1,'draw':0,'key_down':1,'key_up':1,'mouse_down':3,'mouse_up':3,'collision':2,'restart':0,'scene_enter':1,'scene_exit':1,'resize':2,'closing':0,'mouse_move':2}


class ImageValue:
    dt_type='image'
    def __init__(self,image): self.image=image


class AudioValue:
    dt_type='audio'
    def __init__(self,player,output=None):
        self.player,self.output,self.closed=player,output,False
        self.actions=set();self.finished=False;self.manual_stop=False;self.logical_volume=.5
        self.kind='music' if output else 'sound';self.callback=None
        self.dt_actions_supported=frozenset(('played','completed','stopped','paused') if output else ('played','completed','stopped'))


class Game:
    def __init__(self,engine):
        try:
            from PySide6.QtCore import Qt,QTimer,QEventLoop,QRectF,QPointF,QUrl,QCoreApplication,QEvent
            from PySide6.QtGui import QColor,QPainter,QPen,QFont,QImage,QImageReader
            from PySide6.QtWidgets import QApplication,QWidget
        except ImportError:
            engine.error(engine.current_token,'game2d requires PySide6.','Run with Studio or install studio-requirements.txt.',code='DT5001')
        self.e=engine; self.token=engine.current_token
        self.app=QApplication.instance() or QApplication([]); self.app.setQuitOnLastWindowClosed(False)
        self.QTimer,self.QEventLoop,self.QRectF,self.QPointF=QTimer,QEventLoop,QRectF,QPointF
        self.QColor,self.QPen,self.QFont,self.QImage,self.QUrl=QColor,QPen,QFont,QImage,QUrl
        self.QImageReader=QImageReader; self.image_pixels=0
        self.QCoreApplication,self.QEvent=QCoreApplication,QEvent
        self.Qt=Qt; self.window=None; self.entities={}; self.handlers={}; self.timers=[]; self.audio=[]
        self.commands=[]; self.static=[]; self.held=set(); self.down=set(); self.up=set(); self.buttons=set()
        self.mouse_xy=[0,0]; self.running=False; self.paused=False; self.error=None; self.loop=None; self.pairs=set()
        self.color=QColor('black'); self.fps=60; self.frame_count=0
        game=self
        class Window(QWidget):
            def paintEvent(self,event):
                painter=QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                try: game.render(painter)
                except Exception as error: game.capture(error)
                finally: painter.end()
            def closeEvent(self,event):
                if not getattr(game,'closing',False):
                    game.closing=True
                    try:game.guard(lambda:game.invoke('closing'))
                    finally:game.closing=False
                game.running=False
                if hasattr(game,'clock'):game.clock.stop()
                for timer in game.timers:timer.stop()
                animation=getattr(game.e,'animation_backend',None)
                if animation:
                    for entity in list(game.entities.values()):animation.cancel_target(entity)
                game.release_audio()
                if game.loop:game.loop.quit()
                event.accept()
            def keyPressEvent(self,event):
                if event.isAutoRepeat():return
                key=game.key_name(event)
                game.held.add(key); game.down.add(key); game.guard(lambda:game.invoke('key_down',key))
            def keyReleaseEvent(self,event):
                if event.isAutoRepeat():return
                key=game.key_name(event)
                game.held.discard(key); game.up.add(key); game.guard(lambda:game.invoke('key_up',key))
            def focusOutEvent(self,event):
                game.held.clear(); game.buttons.clear()
                super().focusOutEvent(event)
            def mouseMoveEvent(self,event):
                game.mouse_xy=[int(event.position().x()),int(event.position().y())]
                game.guard(lambda:game.invoke('mouse_move',*game.mouse_xy))
            def resizeEvent(self,event):
                game.guard(lambda:game.invoke('resize',event.size().width(),event.size().height()))
                super().resizeEvent(event)
            def mousePressEvent(self,event):
                self.mouseMoveEvent(event); button=game.button_name(event.button()); game.buttons.add(button)
                game.guard(lambda:game.invoke('mouse_down',button,*game.mouse_xy))
            def mouseReleaseEvent(self,event):
                self.mouseMoveEvent(event); button=game.button_name(event.button()); game.buttons.discard(button)
                game.guard(lambda:game.invoke('mouse_up',button,*game.mouse_xy))
        self.Window=Window

    def fail(self,message): self.e.error(self.token,message,'Check the game2d arguments and registered handler parameters.',code='DT5001')
    def number(self,value):
        number=float(self.e.number(self.token,value))
        if not math.isfinite(number) or abs(number)>1_000_000:self.fail('Game coordinates and sizes must be finite and within one million.')
        return number
    def integer(self,value,lo,hi):
        if type(value) is not int or not lo<=value<=hi:self.fail(f'Use a whole number from {lo} to {hi}.')
        return value
    def text_value(self,value):
        if not isinstance(value,str):self.fail('This argument must be text.')
        return value
    def color_value(self,value):
        if isinstance(value,ListValue) and len(value) in (3,4): color=self.QColor(*[self.integer(v,0,255) for v in value])
        else: color=self.QColor(self.text_value(value))
        if not color.isValid():self.fail('This color is invalid. Use a color name, #RRGGBB, or [red,green,blue,alpha].')
        return color
    def require_window(self):
        if self.window is None:self.fail('Create a game2d.window before this operation.')
    def capture(self,error):
        if not isinstance(error,DeltaTextError):
            error=DeltaTextError(f'Game operation failed ({type(error).__name__}): {error}',filename=self.e.filename,
                                 line=self.token.line,column=self.token.column,code='DT5001',suggestion='Check the current game operation.')
        self.error=error
        if self.window:self.QTimer.singleShot(0,self.close)
    def guard(self,callback):
        try:callback()
        except Exception as error:self.capture(error)
    def invoke(self,event,*args):
        callback=self.handlers.get(event)
        if callback:self.e.call_value(callback,list(args),self.token)
    def handler(self,callback,count):
        valid=isinstance(callback,UserFunction) and len(callback.parameters)==count or isinstance(callback,Builtin) and callback.minimum<=count<=callback.maximum
        if not valid:self.fail(f'This event needs a function accepting {count} arguments.')
        return callback
    def key_name(self,event):
        special={self.Qt.Key.Key_Left:'LEFT',self.Qt.Key.Key_Right:'RIGHT',self.Qt.Key.Key_Up:'UP',self.Qt.Key.Key_Down:'DOWN',self.Qt.Key.Key_Space:'SPACE',self.Qt.Key.Key_Escape:'ESCAPE'}
        return special.get(event.key(),event.text().upper())
    def button_name(self,value):
        return {self.Qt.MouseButton.LeftButton:1,self.Qt.MouseButton.RightButton:2,self.Qt.MouseButton.MiddleButton:3}.get(value,0)
    def create_window(self,title,width,height,background='black',fps=60):
        if self.running:self.fail('Close the running game before creating another window.')
        title=self.text_value(title); width=self.integer(width,1,8192); height=self.integer(height,1,8192)
        color=self.color_value(background); fps=self.integer(fps,1,240)
        if self.window:self.window.close()
        self.timers=[]
        self.window=self.Window(); self.window.setWindowTitle(title)
        self.window.resize(width,height); self.window.setMouseTracking(True)
        self.color=color; self.fps=fps
        self.clock=self.QTimer(self.window); self.clock.timeout.connect(lambda:self.guard(self.frame))
    def run(self,frames=None):
        self.require_window()
        if self.running:self.fail('A game loop is already running.')
        if frames is not None:self.integer(frames,1,100000)
        self.run_token=self.token
        self.limit=frames; self.frame_count=0; self.error=None; self.running=True; self.last=time.monotonic()
        self.loop=self.QEventLoop(); self.window.show(); self.window.activateWindow(); self.window.setFocus()
        self.clock.start(max(1,round(1000/self.fps)))
        try:self.loop.exec()
        finally:
            self.clock.stop(); self.running=False
            for timer in self.timers:timer.stop()
            for sound in self.audio:sound.player.stop()
        if self.error:raise self.error
    def close(self):
        if self.window:self.window.close()
        else:self.release_audio()
    def release_audio(self):
        for audio in self.audio:
            audio.manual_stop=True
            audio.callback=None
            audio.player.stop(); audio.player.setSource(self.QUrl())
            audio.closed=True; audio.player.deleteLater()
            if audio.output:audio.output.deleteLater()
        self.audio.clear()
        # Release Windows decoder file handles even without an outer Qt loop.
        self.QCoreApplication.sendPostedEvents(None,self.QEvent.Type.DeferredDelete)
    def frame(self):
        now=time.monotonic(); delta=Decimal(str(min(now-self.last,.25))); self.last=now
        self.e.tick(self.run_token); self.commands=[]
        if not self.paused:self.invoke('update',delta)
        if not self.running:return
        self.invoke('draw')
        if 'collision' in self.handlers:
            active=[(name,self.rect_of(entity)) for name,entity in self.entities.items() if entity.get('visible',True) and (not hasattr(self,'entity_active') or self.entity_active(entity))]
            pairs=set()
            for (a,ra),(b,rb) in combinations(active,2):
                if ra.intersects(rb):
                    pair=tuple(sorted((a,b))); pairs.add(pair)
                    if pair not in self.pairs:self.invoke('collision',a,b)
            self.pairs=pairs
        self.down.clear(); self.up.clear(); self.window.update(); self.frame_count+=1
        if self.limit and self.frame_count>=self.limit:self.close()
    def entity(self,name,x,y,width,height,color='lime'):
        self.text_value(name)
        if not name or name in self.entities or len(self.entities)>=500:self.fail('Entity names must be new and nonempty; at most 500 entities are supported.')
        for value in (x,y,width,height):self.number(value)
        if width<=0 or height<=0:self.fail('Entity width and height must be positive.')
        self.color_value(color)
        entity=TableValue(name=name,x=x,y=y,width=width,height=height,color=color,visible=True,rotation=0,image=None)
        entity.fixed_keys={'name'}
        self.entities[name]=entity; return entity
    def require_entity(self,entity):
        if not isinstance(entity,TableValue) or self.entities.get(entity.get('name')) is not entity:self.fail('This entity is no longer part of the game.')
        return entity
    def change(self,entity):
        self.require_entity(entity)
        if entity.frozen:self.fail('A permanent entity table cannot be modified.')
    def move(self,entity,dx,dy):
        self.change(entity); entity['x']=Decimal(str(self.number(entity['x'])))+Decimal(str(self.number(dx)))
        entity['y']=Decimal(str(self.number(entity['y'])))+Decimal(str(self.number(dy)))
    def rect_of(self,entity):
        self.require_entity(entity)
        values=[self.number(entity[key]) for key in ('x','y','width','height')]
        if values[2]<=0 or values[3]<=0:self.fail('Entity dimensions must stay positive.')
        return self.QRectF(*values)
    def draw(self,kind,*args):
        self.require_window()
        if kind == 'text':
            self.text_value(args[0]); self.number(args[1]); self.number(args[2])
            if len(args)>3:self.color_value(args[3])
            if len(args)>4:self.integer(args[4],1,200)
        else:
            count=3 if kind=='circle' else 4
            for value in args[:count]:self.number(value)
            if kind=='circle' and args[2]<0:self.fail('A circle radius cannot be negative.')
            if kind=='rect' and (args[2]<0 or args[3]<0):self.fail('Rectangle dimensions cannot be negative.')
            self.color_value(args[count])
            if kind=='line' and len(args)>5 and not 0<self.number(args[5])<=1000:self.fail('Line width must be greater than zero and at most 1000.')
        command=(kind,args)
        destination=self.commands if self.running else self.static
        if len(destination)>=10000:self.fail('Too many drawing commands in one frame.')
        destination.append(command)
    def render(self,painter,clear=True):
        if clear:painter.fillRect(self.window.rect(),self.color)
        for entity in list(self.entities.values()):
            if not entity.get('visible',True):continue
            rect=self.rect_of(entity); image=entity.get('image')
            opacity=self.number(entity.get('opacity',1))
            if not 0<=opacity<=1:self.fail('Entity opacity must be between zero and one.')
            painter.save(); painter.setOpacity(opacity); painter.translate(rect.center()); painter.rotate(self.number(entity.get('rotation',0)))
            target=self.QRectF(-rect.width()/2,-rect.height()/2,rect.width(),rect.height())
            if isinstance(image,ImageValue):painter.drawImage(target,image.image)
            else:painter.fillRect(target,self.color_value(entity.get('color','lime')))
            painter.restore()
        for kind,a in self.static+self.commands:
            if kind=='rect':painter.fillRect(self.QRectF(*[self.number(v) for v in a[:4]]),self.color_value(a[4]))
            elif kind=='circle':
                x,y,r=map(self.number,a[:3])
                if r<0:self.fail('A circle radius cannot be negative.')
                painter.setPen(self.Qt.PenStyle.NoPen); painter.setBrush(self.color_value(a[3])); painter.drawEllipse(self.QPointF(x,y),r,r)
            elif kind=='line':
                painter.setPen(self.QPen(self.color_value(a[4]),self.number(a[5]) if len(a)>5 else 1)); painter.drawLine(self.QPointF(*map(self.number,a[:2])),self.QPointF(*map(self.number,a[2:4])))
            elif kind=='text':
                painter.setPen(self.color_value(a[3] if len(a)>3 else 'white')); painter.setFont(self.QFont(getattr(self,'font_family','Segoe UI'),self.integer(a[4],1,200) if len(a)>4 else 16))
                painter.drawText(self.QPointF(self.number(a[1]),self.number(a[2])),self.text_value(a[0]))
    def asset(self,path):
        name=self.text_value(path);path=self.e.files.path(name)
        # Unsaved built-in examples keep project data-file behavior, but may
        # fall back to their bundled media folder when the project has no asset.
        origin=getattr(self.e,'asset_directory',None)
        try:
            if origin and not Path(name).is_absolute() and not path.exists():path=Path(origin)/name
            if not path.is_file() or path.stat().st_size>20*1024*1024:self.fail('The asset is missing or exceeds 20 MB.')
        except OSError as error:self.fail('Could not access this asset: '+str(error))
        return path
    def image(self,path):
        reader=self.QImageReader(str(self.asset(path))); size=reader.size()
        pixels=size.width()*size.height()
        if not size.isValid() or self.image_pixels+pixels>20_000_000:self.fail('The image is invalid or the total loaded image budget exceeds 20 million pixels.')
        image=reader.read()
        if image.isNull():self.fail('The image could not be decoded.')
        self.image_pixels+=pixels
        return ImageValue(image)
    def sprite(self,name,image,x,y,width,height):
        if not isinstance(image,ImageValue):self.fail('sprite needs an image loaded by game2d.image.')
        entity=self.entity(name,x,y,width,height); entity['image']=image; return entity
    def on(self,event,callback):
        if event not in EVENTS:self.fail('Unknown event. Use '+', '.join(EVENTS)+'.')
        self.handlers[event]=self.handler(callback,EVENTS[event])
    def timer(self,seconds,callback,repeat=False):
        self.require_window(); delay=self.number(seconds)
        if not 0<delay<=3600 or len(self.timers)>=256:self.fail('Timers need 0 < seconds <= 3600; at most 256 timers are supported.')
        self.handler(callback,0); self.e.boolean(self.token,repeat)
        timer=self.QTimer(self.window); timer.setSingleShot(not repeat)
        def fire():
            self.guard(lambda:self.e.call_value(callback,[],self.token))
            if not repeat and timer in self.timers:
                self.timers.remove(timer); timer.deleteLater()
        timer.timeout.connect(fire)
        timer.start(max(1,round(delay*1000))); self.timers.append(timer)
    def load_audio(self,path,music=False):
        from PySide6.QtMultimedia import QSoundEffect,QMediaPlayer,QAudioOutput,QMediaDevices
        path=self.asset(path)
        if len(self.audio)>=32:self.fail('At most 32 audio handles can be loaded.')
        if not QMediaDevices.audioOutputs():self.fail('No audio output device is available on this computer.')
        if music:
            player=QMediaPlayer(); output=QAudioOutput(); output.setVolume(.5); player.setAudioOutput(output); player.setSource(self.QUrl.fromLocalFile(str(path)))
            player.errorOccurred.connect(lambda *args:self.capture(DeltaTextError('Could not decode or play this music file.',filename=self.e.filename,line=self.token.line,column=self.token.column,code='DT5001',suggestion='Use a supported audio format and check the output device.')))
        else:
            if path.suffix.lower()!='.wav':self.fail('Sound effects must be WAV files. Use music for other supported formats.')
            player=QSoundEffect(); output=None; player.setVolume(.5); player.setSource(self.QUrl.fromLocalFile(str(path)))
            player.statusChanged.connect(lambda:self.capture(DeltaTextError('Could not load this WAV sound.',filename=self.e.filename,line=self.token.line,column=self.token.column,code='DT5001',suggestion='Use a valid PCM WAV file.')) if player.status()==QSoundEffect.Status.Error else None)
        value=AudioValue(player,output)
        def completed():
            if value.closed or value.manual_stop:return
            value.finished=True;value.actions.add('completed')
            if value.callback:self.guard(lambda:self.e.call_value(value.callback,[],self.token))
        if output:
            def state_changed(state):
                if state==QMediaPlayer.PlaybackState.PlayingState:value.actions.add('played')
                elif state==QMediaPlayer.PlaybackState.PausedState:value.actions.add('paused')
            player.playbackStateChanged.connect(state_changed)
            player.mediaStatusChanged.connect(lambda status:completed() if status==QMediaPlayer.MediaStatus.EndOfMedia else None)
        else:
            def playing_changed():
                if player.isPlaying():value.actions.add('played')
                elif 'played' in value.actions and player.loopsRemaining()==0:completed()
            player.playingChanged.connect(playing_changed)
        self.audio.append(value); return value
    def require_audio(self,value):
        if not isinstance(value,AudioValue):self.fail('Use a handle returned by sound or music.')
        if value.closed:self.fail('This audio handle closed with its game. Load a new audio handle before playing it again.')
        return value


def create_module(engine):
    from .visual import VisualGame,add_visual_exports,add_game_exports
    game=getattr(engine,'visual_backend',None)
    if game is None:game=VisualGame(engine);engine.visual_backend=game
    exports={}
    def add(name,lo,hi,callback):
        def invoke(e,t,a):
            game.token=t
            return callback(*a)
        exports[name]=Builtin('game2d.'+name,invoke,lo,hi)
    add('window',3,5,game.create_window); add('run',0,1,game.run); add('close',0,0,game.close)
    add('background',1,1,lambda color:setattr(game,'color',game.color_value(color)))
    def fullscreen(enabled):
        game.require_window(); engine.boolean(game.token,enabled)
        game.window.showFullScreen() if enabled else game.window.showNormal()
    add('fullscreen',1,1,fullscreen); add('on',2,2,game.on); add('timer',2,3,game.timer)
    add('pause',1,1,lambda value:setattr(game,'paused',engine.boolean(game.token,value)))
    def restart():game.paused=False; game.invoke('restart')
    add('restart',0,0,restart); add('entity',5,6,game.entity); add('move',3,3,game.move)
    def remove(entity):game.change(entity); del game.entities[entity['name']];game.forget_entity(entity)
    add('remove',1,1,remove)
    def visible(entity,value):game.change(entity); entity['visible']=value
    add('show',1,1,lambda entity:visible(entity,True)); add('hide',1,1,lambda entity:visible(entity,False))
    for name,lo,hi in [('rect',5,5),('circle',4,4),('line',5,6),('text',3,5)]:
        add(name,lo,hi,lambda *args,name=name:game.draw(name,*args))
    def clear():game.static.clear(); game.commands.clear();game.draw_states.clear()
    add('clear',0,0,clear); add('image',1,1,game.image); add('sprite',6,6,game.sprite)
    add('key',1,1,lambda key:game.text_value(key).upper() in game.held)
    add('pressed',1,1,lambda key:game.text_value(key).upper() in game.down)
    add('released',1,1,lambda key:game.text_value(key).upper() in game.up)
    add('mouse',0,0,lambda:ListValue(game.mouse_xy)); add('mouse_button',1,1,lambda button:game.integer(button,1,3) in game.buttons)
    add('overlap',2,2,lambda a,b:game.rect_of(a).intersects(game.rect_of(b)))
    def circles(x,y,r,a,b,s):
        x,y,r,a,b,s=map(game.number,(x,y,r,a,b,s))
        if r<0 or s<0:game.fail('Collision circle radii cannot be negative.')
        return (x-a)**2+(y-b)**2<(r+s)**2
    add('circles',6,6,circles)
    def inside(entity):game.require_window(); return game.QRectF(game.window.rect()).contains(game.rect_of(entity))
    add('inside',1,1,inside); add('sound',1,1,game.load_audio); add('music',1,1,lambda path:game.load_audio(path,True))
    def play(audio):
        audio=game.require_audio(audio);audio.manual_stop=False;audio.finished=False;audio.player.play()
    add('play',1,1,play)
    def stop(audio):
        if isinstance(audio,AudioValue) and audio.closed:return
        audio=game.require_audio(audio);audio.manual_stop=True;audio.player.stop();audio.actions.add('stopped')
    add('stop',1,1,stop)
    def volume(audio,value):
        audio=game.require_audio(audio); v=game.number(value)
        if not 0<=v<=1:game.fail('Audio volume must be between zero and one.')
        audio.logical_volume=v
        controller=getattr(engine,'audio_backend',None)
        if controller:controller.gain(audio)
        else:(audio.output or audio.player).setVolume(v)
    add('volume',2,2,volume)
    add_visual_exports(game,exports,'game2d')
    add_game_exports(game,exports)
    module=ModuleValue('game2d',exports); module.backend=game
    return module
