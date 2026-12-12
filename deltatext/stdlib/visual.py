"""Shared visual extensions over the established renderer and event loop."""
from decimal import Decimal
from .game2d import Game,ImageValue
from ..data import TableValue,Builtin,ModuleValue


class VisualGame(Game):
    def __init__(self,engine):
        super().__init__(engine)
        self.camera_xy=(0.,0.);self.zoom=1.;self.follow_target=None
        self.layer_value=0;self.draw_states={};self.font_family='Segoe UI';self.clip_rect=None
        self.images=[]
        self.scenes={'default'};self.current_scene='default';self.entity_scenes={};self.ids={};self.next_id=1
        self.gravity_xy=(0.,0.);self.transitioning=False;self.bodies=set()

    def entity(self,*args,**kwargs):
        entity=super().entity(*args,**kwargs)
        self.entity_scenes[entity['name']]=self.current_scene
        self.ids[entity['name']]=self.next_id;self.next_id+=1
        return entity
    def forget_entity(self,entity):
        animation=getattr(self.e,'animation_backend',None)
        if animation:animation.cancel_target(entity)
        self.entity_scenes.pop(entity['name'],None);self.ids.pop(entity['name'],None)
        self.bodies.discard(entity['name'])
        if self.follow_target is entity:self.follow_target=None
    def entity_active(self,entity):return self.entity_scenes.get(entity['name'],'default')==self.current_scene
    def scene(self,name):
        self.text_value(name)
        if not name or len(name)>128 or name in self.scenes or len(self.scenes)>=64:self.fail('Use a new scene name of 1..128 characters; at most 64 scenes are supported.')
        self.scenes.add(name);return name
    def change_scene(self,name):
        self.text_value(name)
        if name not in self.scenes:self.fail('Create this scene before switching to it.')
        if self.transitioning:self.fail('Do not change scenes recursively inside a scene transition handler.')
        if name==self.current_scene:return
        self.transitioning=True
        try:
            super().invoke('scene_exit',self.current_scene)
            self.current_scene=name;self.pairs.clear();self.follow_target=None
            super().invoke('scene_enter',name)
        finally:self.transitioning=False
    def velocity(self,entity,x,y):
        self.change(entity);x,y=self.number(x),self.number(y)
        entity['vx']=Decimal(str(x));entity['vy']=Decimal(str(y));entity['body']=True
        self.bodies.add(entity['name'])
    def gravity(self,x,y):self.gravity_xy=(self.number(x),self.number(y))
    def invoke(self,event,*args):
        super().invoke(event,*args)
        if event=='update':
            delta=float(args[0])
            for entity in list(self.entities.values()):
                if not self.entity_active(entity) or entity['name'] not in self.bodies:continue
                if not self.e.boolean(self.token,entity.get('body',False)):continue
                self.change(entity)
                vx=self.number(entity.get('vx',0))+self.gravity_xy[0]*delta
                vy=self.number(entity.get('vy',0))+self.gravity_xy[1]*delta
                self.number(Decimal(str(vx)));self.number(Decimal(str(vy)))
                self.move(entity,Decimal(str(vx*delta)),Decimal(str(vy*delta)))
                entity['vx']=Decimal(str(vx));entity['vy']=Decimal(str(vy))
    def resolve(self,first,second,bounce=0):
        self.change(first);a,b=self.rect_of(first),self.rect_of(second);bounce=self.number(bounce)
        if not 0<=bounce<=1:self.fail('Collision bounce must be between zero and one.')
        if not a.intersects(b):return False
        dx=b.left()-a.right() if a.center().x()<=b.center().x() else b.right()-a.left()
        dy=b.top()-a.bottom() if a.center().y()<=b.center().y() else b.bottom()-a.top()
        if abs(dx)<=abs(dy):
            self.move(first,Decimal(str(dx)),0);first['vx']=Decimal(str(-self.number(first.get('vx',0))*bounce))
        else:
            self.move(first,0,Decimal(str(dy)));first['vy']=Decimal(str(-self.number(first.get('vy',0))*bounce))
        return True

    def draw(self,kind,*args):
        super().draw(kind,*args)
        command=(self.commands if self.running else self.static)[-1]
        self.draw_states[id(command)]=(self.layer_value,self.font_family,self.clip_rect)

    def frame(self):
        self.draw_states={id(command):self.draw_states.get(id(command),(0,'Segoe UI',None)) for command in self.static}
        super().frame()

    def camera(self,x,y,zoom=1):
        x,y,zoom=map(self.number,(x,y,zoom))
        if not .01<=zoom<=100:self.fail('Camera zoom must be between 0.01 and 100.')
        self.camera_xy=(x,y);self.zoom=zoom;self.follow_target=None

    def layer(self,value):self.layer_value=self.integer(value,-10000,10000)
    def resize(self,width,height):
        self.require_window();self.window.resize(self.integer(width,1,8192),self.integer(height,1,8192))
    def follow(self,entity):self.follow_target=self.require_entity(entity)
    def opacity(self,entity,value):
        self.change(entity);value=self.number(value)
        if not 0<=value<=1:self.fail('Opacity must be between zero and one.')
        entity['opacity']=Decimal(str(value))
    def scale(self,entity,x,y):
        self.change(entity);x,y=self.number(x),self.number(y)
        if x<=0 or y<=0:self.fail('Scale factors must be positive.')
        width=self.number(entity['width'])*x;height=self.number(entity['height'])*y
        self.number(Decimal(str(width)));self.number(Decimal(str(height)))
        entity['width']=Decimal(str(width));entity['height']=Decimal(str(height))
    def font(self,family):
        self.text_value(family)
        if not family or len(family)>128:self.fail('Use a font family name of 1 to 128 characters.')
        self.font_family=family
    def clip(self,x,y,width,height):
        values=list(map(self.number,(x,y,width,height)))
        if values[2]<0 or values[3]<0:self.fail('Clip dimensions cannot be negative.')
        self.clip_rect=tuple(values)
    def image(self,path):
        if len(self.images)>=1024:self.fail('Unload unused images before loading more than 1024 handles.')
        image=super().image(path);self.images.append(image);return image
    def unload(self,image):
        if not isinstance(image,ImageValue) or image not in self.images:self.fail('Use an image loaded by this program.')
        if getattr(image,'gui_users',0) or any(entity.get('image') is image for entity in self.entities.values()):self.fail('Remove sprites and GUI images using this image before unloading it.')
        self.image_pixels-=image.image.width()*image.image.height();image.image=self.QImage();self.images.remove(image)

    def render(self,painter):
        painter.fillRect(self.window.rect(),self.color)
        if self.follow_target is not None:
            target=self.require_entity(self.follow_target)
            self.camera_xy=(self.number(target['x'])-self.window.width()/(2*self.zoom),self.number(target['y'])-self.window.height()/(2*self.zoom))
        entities,static,commands=self.entities,self.static,self.commands
        font=self.font_family
        jobs=[(self.number(entity.get('layer',0)),'entity',entity,None) for entity in entities.values() if self.entity_active(entity)]
        for command in static+commands:
            state=self.draw_states.get(id(command),(0,'Segoe UI',None))
            jobs.append((state[0],'command',command,state))
        painter.save();painter.scale(self.zoom,self.zoom);painter.translate(-self.camera_xy[0],-self.camera_xy[1])
        try:
            for _,kind,value,state in sorted(jobs,key=lambda item:item[0]):
                self.entities={value['name']:value} if kind=='entity' else {}
                self.static=[value] if kind=='command' else [];self.commands=[]
                painter.save()
                try:
                    if state:
                        self.font_family=state[1]
                        if state[2] is not None:painter.setClipRect(self.QRectF(*state[2]))
                    super().render(painter,clear=False)
                finally:painter.restore()
        finally:
            self.entities,self.static,self.commands,self.font_family=entities,static,commands,font
            painter.restore()


def add_visual_exports(game,exports,module_name='graphics'):
    def add(name,lo,hi,callback):
        def invoke(engine,token,args):game.token=token;return callback(*args)
        exports[name]=Builtin(module_name+'.'+name,invoke,lo,hi)
    for name,lo,hi in (('resize',2,2),('camera',2,3),('follow',1,1),('layer',1,1),('scale',3,3),('opacity',2,2),('font',1,1),('clip',4,4),('unload',1,1)):
        add(name,lo,hi,getattr(game,name))
    add('unclip',0,0,lambda:setattr(game,'clip_rect',None))


def add_game_exports(game,exports):
    def add(name,lo,hi,callback):
        def invoke(engine,token,args):game.token=token;return callback(*args)
        exports[name]=Builtin('game2d.'+name,invoke,lo,hi)
    for name,lo,hi in (('scene',1,1),('change_scene',1,1),('velocity',3,3),('gravity',2,2),('resolve',2,3)):
        add(name,lo,hi,getattr(game,name))
    add('scene_name',0,0,lambda:game.current_scene)
    add('id',1,1,lambda entity:game.ids[game.require_entity(entity)['name']])


def create_module(engine,name='graphics'):
    from .game2d import create_module as original
    base=original(engine)
    from ..catalog import GRAPHICS_DOCS
    exports={name:base.exports[name] for name in GRAPHICS_DOCS if name in base.exports}
    add_visual_exports(base.backend,exports)
    module=ModuleValue('graphics',exports);module.backend=base.backend;return module
