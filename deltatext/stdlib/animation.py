"""Bounded elapsed-time animations shared by Graphics, Game and GUI targets."""
import time
from decimal import Decimal
from ..data import Builtin, ModuleValue, TableValue, ListValue


class AnimationValue:
    dt_type='animation'
    dt_actions_supported=frozenset(('started','paused','stopped','completed'))
    def __init__(self,owner,name,target=None,prop=None,duration=0):
        self.owner,self.name,self.target,self.prop,self.duration=owner,name,target,prop,duration
        self.frames=[];self.children=[];self.parent=None;self.callback=None
        self.actions=set();self.state='ready';self.position=0.;self.rate=1.;self.repeating=False
        self.curve='linear';self.closed=False;self.last=0.;self.scale_base=None


class Animation:
    def __init__(self,engine):
        from .game2d import create_module
        self.e=engine;self.visual=create_module(engine).backend;self.handles={}
        self.clock=self.visual.QTimer();self.clock.setInterval(10);self.clock.timeout.connect(self.tick)
        self.error=None;self.loop=None
    def fail(self,message):
        self.e.error(self.e.current_token or self.visual.token,message,
                     'Check the animation handle, target, property and keyframes.',code='DT5201',title='Animation operation failed')
    def require(self,value):
        if not isinstance(value,AnimationValue) or value.owner is not self or value.closed:self.fail('Use an animation still loaded by this program.')
        return value
    def number(self,value,lo=0,hi=3600):
        value=self.visual.number(value)
        if not lo<=value<=hi:self.fail(f'Use a number from {lo} to {hi}.')
        return value
    def allocate(self,name,target=None,prop=None,duration=0):
        if not isinstance(name,str) or not 1<=len(name)<=128 or name in self.handles or len(self.handles)>=128:self.fail('Use a unique name of 1..128 characters; at most 128 animations may be loaded.')
        value=AnimationValue(self,name,target,prop,duration);self.handles[name]=value;return value
    def target(self,value):
        from .gui import Element
        if isinstance(value,Element):
            if value.owner.e is not self.e:self.fail('Use a GUI target from this program.')
            value.owner.require(value)
        else:self.visual.require_entity(value)
        if value.frozen:self.fail('A permanent target cannot be animated. Use let for mutable objects.')
        return value
    def make(self,name,target,prop,duration):
        from .gui import Element
        self.target(target)
        allowed={'x','y','width','height','rotation','opacity','color','scale'}
        if isinstance(target,Element):
            allowed.add('background')
            if target.kind!='image':allowed.discard('rotation')
        if prop not in allowed:self.fail('This target cannot animate that property. Use position, size, color, opacity or scale; rotation requires a graphics object or GUI image.')
        duration=self.number(duration,.001)
        initial=1 if prop=='scale' else target.get(prop,1)
        initial=self.validate(prop,initial)
        value=self.allocate(name,target,prop,duration);value.frames=[(0.,initial)]
        if prop=='scale':value.scale_base=(target['width'],target['height'])
        return value
    def validate(self,prop,value):
        if prop in ('color','background'):return tuple(self.visual.color_value(value).getRgb())
        number=self.visual.number(value)
        if prop=='opacity' and not 0<=number<=1:self.fail('Opacity must be from zero to one.')
        if prop in ('width','height','scale') and number<=0:self.fail('Size and scale must stay positive.')
        return number
    def keyframe(self,value,seconds,setting):
        value=self.require(value)
        if value.target is None:self.fail('Add keyframes to a property animation, not a timeline.')
        if value.state=='running' or value.parent and value.parent.state=='running':self.fail('Pause or stop before editing keyframes.')
        seconds=self.number(seconds,0,value.duration);setting=self.validate(value.prop,setting)
        frames=[item for item in value.frames if item[0]!=seconds]+[(seconds,setting)]
        if len(frames)>64 or sum(len(item.frames) for item in self.handles.values())-len(value.frames)+len(frames)>4096:self.fail('The keyframe limit is 64 per animation and 4096 per program.')
        value.frames=sorted(frames)
    def add(self,timeline,child,offset=0):
        timeline=self.require(timeline);child=self.require(child);offset=self.number(offset)
        if timeline.target is not None or child.target is None:self.fail('A timeline contains property animations; nested timelines are not supported.')
        if timeline.state!='ready' or child.state=='running' or child.parent is not None:self.fail('Add unused animations before starting the timeline.')
        if child.repeating:self.fail('Loop the whole timeline instead of a child animation.')
        end=offset+child.duration/child.rate
        if end>3600:self.fail('A timeline must last at most 3600 seconds.')
        for old,at in timeline.children:
            if self.conflicts(old,child) and max(offset,at)<min(end,at+old.duration/old.rate):self.fail('Two animations cannot write the same property at overlapping times.')
        timeline.children.append((child,offset));child.parent=timeline;timeline.duration=max(timeline.duration,end)
    def descendants(self,value):return [child for child,_ in value.children] if value.target is None else [value]
    def conflicts(self,first,second):
        def properties(value):return {'width','height'} if value.prop=='scale' else {value.prop}
        return first.target is second.target and bool(properties(first)&properties(second))
    def start(self,value):
        value=self.require(value)
        if value.parent:self.fail('Control this animation through its timeline.')
        if not value.duration:self.fail('Add at least one property animation to this timeline first.')
        for child in self.descendants(value):
            self.target(child.target)
            if len(child.frames)<2:self.fail('Add at least one keyframe after time zero before starting.')
            for other in self.handles.values():
                if other is value or other.parent is value or other.state!='running':continue
                if any(self.conflicts(old,child) for old in self.descendants(other)):self.fail('Another running animation already controls this target property.')
        value.position=0.;value.last=time.monotonic();value.state='running';value.actions.add('started')
        for child in self.descendants(value):child.state='ready';child.position=0.
        value.state='running';self.apply(value,0);self.clock.start()
    def pause(self,value):
        value=self.require(value)
        if value.parent:self.fail('Control this animation through its timeline.')
        if value.state=='running':
            self.advance(value,time.monotonic())
            if value.state=='running':value.state='paused';value.actions.add('paused')
        self.idle()
    def resume(self,value):
        value=self.require(value)
        if value.parent:self.fail('Control this animation through its timeline.')
        if value.state!='paused':self.fail('Only a paused animation can resume.')
        self.target_all(value);value.last=time.monotonic();value.state='running';self.clock.start()
    def stop(self,value):
        value=self.require(value)
        if value.parent:self.fail('Control this animation through its timeline.')
        value.state='stopped';value.actions.add('stopped')
        for child in value.children:child[0].state='stopped';child[0].actions.add('stopped')
        self.idle()
    def target_all(self,value):
        for child in self.descendants(value):self.target(child.target)
    def speed(self,value,rate):
        value=self.require(value);rate=self.number(rate,.01,100)
        if value.parent:self.fail('Set a child speed before adding it to a timeline.')
        if value.state=='running':self.advance(value,time.monotonic())
        value.rate=rate
    def looped(self,value,enabled=True):
        value=self.require(value)
        if value.parent:self.fail('Loop the whole timeline rather than a child.')
        value.repeating=self.e.boolean(self.e.current_token or self.visual.token,enabled)
    def easing(self,value,name):
        value=self.require(value)
        if name not in ('linear','ease_in','ease_out','ease_in_out'):self.fail('Use linear, ease_in, ease_out or ease_in_out easing.')
        value.curve=name
    def on_complete(self,value,callback):self.require(value).callback=self.visual.handler(callback,0)
    def curve_ratio(self,curve,ratio):
        if curve=='ease_in':return ratio*ratio
        if curve=='ease_out':return 1-(1-ratio)**2
        if curve=='ease_in_out':return ratio*ratio*(3-2*ratio)
        return ratio
    def interpolate(self,value,position):
        frames=value.frames
        for index in range(1,len(frames)):
            end,b=frames[index];begin,a=frames[index-1]
            if position<=end:
                ratio=max(0,min(1,(position-begin)/(end-begin)))
                if ratio==1:return ListValue(b) if isinstance(b,tuple) else Decimal(str(b))
                if ratio==0:return ListValue(a) if isinstance(a,tuple) else Decimal(str(a))
                ratio=self.curve_ratio(value.curve,ratio)
                if isinstance(a,tuple):return ListValue(round(x+(y-x)*ratio) for x,y in zip(a,b))
                return Decimal(str(a+(b-a)*ratio))
        result=frames[-1][1]
        return ListValue(result) if isinstance(result,tuple) else Decimal(str(result))
    def apply(self,value,position):
        if value.target is None:
            if value.duration:position=value.duration*self.curve_ratio(value.curve,max(0,min(1,position/value.duration)))
            for child,offset in sorted(value.children,key=lambda item:item[1]):
                if value.closed or value.state not in ('running','ready'):break
                if child.closed:continue
                if position<offset:continue
                elapsed=min(child.duration,(position-offset)*child.rate)
                if child.state=='completed':continue
                child.state='running';child.actions.add('started');self.apply(child,elapsed)
                if elapsed>=child.duration:self.complete(child)
            return
        target=self.target(value.target);setting=self.interpolate(value,position)
        def put(key,result):
            from .gui import Element
            if isinstance(target,Element) and key in ('x','y','width','height'):result=round(result)
            target[key]=result
        if value.prop=='scale':
            width,height=value.scale_base;put('width',Decimal(str(width))*setting);put('height',Decimal(str(height))*setting)
        else:put(value.prop,setting)
        if self.visual.window:self.visual.window.update()
    def complete(self,value):
        value.state='completed';value.actions.add('completed')
        if value.callback:self.e.call_value(value.callback,[],self.e.current_token or self.visual.token)
    def advance(self,value,now):
        value.position+=max(0,now-value.last)*value.rate;value.last=now
        self.apply(value,min(value.position,value.duration))
        if value.closed or value.state!='running':return
        if value.position>=value.duration:
            if value.repeating:
                value.position%=value.duration
                for child,_ in value.children:child.state='ready'
                self.apply(value,value.position)
            else:self.complete(value)
    def idle(self):
        if not any(value.state=='running' and value.parent is None for value in self.handles.values()):
            self.clock.stop()
            if self.loop:self.loop.quit()
    def tick(self):
        try:
            self.e.tick(self.e.current_token or self.visual.token);now=time.monotonic()
            for value in list(self.handles.values()):
                if not value.closed and value.parent is None and value.state=='running':self.advance(value,now)
            self.idle()
        except Exception as error:
            self.error=error;self.clock.stop();self.visual.capture(error)
            if self.loop:self.loop.quit()
    def run(self,seconds=0):
        seconds=self.number(seconds)
        if self.loop:self.fail('An animation event loop is already running.')
        if self.visual.window:self.visual.window.show()
        gui=getattr(self.e,'gui_backend',None)
        if gui:
            for window in gui.windows:
                if window['visible']:window.widget.show()
        self.loop=self.visual.QEventLoop();timer=self.visual.QTimer();timer.setSingleShot(True)
        timer.timeout.connect(self.loop.quit)
        if seconds:timer.start(max(1,round(seconds*1000)))
        try:
            if self.clock.isActive():self.loop.exec()
        finally:timer.stop();self.loop=None
        if self.error:
            error=self.error;self.error=None;raise error
    def unload(self,value):
        value=self.require(value)
        if value.parent:self.fail('Unload the timeline before its child animations.')
        for child,_ in value.children:child.parent=None;child.state='stopped'
        value.state='stopped';value.closed=True;value.target=None;value.children=[];value.frames=[];value.callback=None
        self.handles.pop(value.name,None);self.idle()
    def cancel_target(self,target):
        for value in list(self.handles.values()):
            if value.target is target:
                if value.parent:self.stop(value.parent);self.unload(value.parent)
                value.actions.add('stopped');self.unload(value)


def create_module(engine,name='animation'):
    backend=getattr(engine,'animation_backend',None)
    if backend is None:backend=Animation(engine);engine.animation_backend=backend
    exports={}
    def add(name,lo,hi,callback):
        def invoke(e,t,args):backend.visual.token=t;return callback(*args)
        exports[name]=Builtin('animation.'+name,invoke,lo,hi)
    for key,lo,hi in (('make',4,4),('keyframe',3,3),('add',2,3),('start',1,1),('pause',1,1),('resume',1,1),('stop',1,1),('speed',2,2),('easing',2,2),('on_complete',2,2),('run',0,1),('unload',1,1)):
        add(key,lo,hi,getattr(backend,key))
    add('restart',1,1,backend.start);add('loop',1,2,backend.looped);add('timeline',1,1,backend.allocate)
    add('completed',1,1,lambda value:backend.require(value).state=='completed')
    module=ModuleValue('animation',exports);module.backend=backend;return module
