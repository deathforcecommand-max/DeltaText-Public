"""DeltaText GUI property tables and guarded native events; no host objects exposed."""
import time
from decimal import Decimal
from ..data import Builtin,ModuleValue,TableValue,ListValue
from ..errors import DeltaTextError

EVENTS={'click':0,'text_changed':1,'change':1,'mouse_move':2,'key_down':1,'key_up':1,'resize':2,'closing':0}


class Element(TableValue):
    def __init__(self,owner,widget,kind,name,parent,values):
        self.owner,self.widget,self.kind,self.parent,self.closed=owner,widget,kind,parent,False
        super().__init__(id=name,kind=kind,parent=parent.get('id') if parent else '',**values)
        self.fixed_keys={'id','kind','parent'}
    def __setitem__(self,key,value):
        self.owner.assign(self,key,value)


class GUI:
    def __init__(self,engine):
        from PySide6 import QtWidgets as W
        from PySide6.QtCore import QObject,QEvent,Qt
        from PySide6.QtGui import QFont,QPixmap,QTransform,QColor
        from .game2d import create_module
        self.e=engine;self.visual=create_module(engine).backend;self.W=W;self.Qt=Qt
        self.QFont,self.QPixmap,self.QTransform=QFont,QPixmap,QTransform
        self.elements={};self.widgets={};self.callbacks={};self.windows=[];self.error=None;self.loop=None;self.running=False
        self.image_pixels=0;self.closing=set()
        owner=self
        class Filter(QObject):
            def eventFilter(self,widget,event):
                handle=owner.widgets.get(id(widget))
                if handle is None or handle.closed:return False
                kind=event.type()
                if kind==QEvent.Type.Close and handle.kind=='window':
                    owner.guard(lambda:owner.close_event(handle))
                elif kind==QEvent.Type.Resize:
                    owner.guard(lambda:owner.native_resize(handle,event.size().width(),event.size().height()))
                elif kind==QEvent.Type.MouseMove:
                    owner.guard(lambda:owner.emit(handle,'mouse_move',int(event.position().x()),int(event.position().y())))
                elif kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease):
                    owner.guard(lambda:owner.emit(handle,'key_down' if kind==QEvent.Type.KeyPress else 'key_up',owner.visual.key_name(event)))
                return False
        self.filter=Filter()

    def fail(self,message):
        self.e.error(self.e.current_token or self.visual.token,message,'Check the GUI handle, property and event arguments. Use mutable let for interactive controls.',code='DT5101',title='GUI operation failed')
    def text(self,value):
        if not isinstance(value,str) or len(value)>65536:self.fail('Use text no longer than 65536 characters.')
        return value
    def require(self,handle):
        if not isinstance(handle,Element) or handle.owner is not self or handle.closed:self.fail('This GUI element is closed or belongs to another program.')
        return handle
    def native_put(self,handle,key,value):
        if handle.get(key)==value:return
        if handle.frozen:self.fail('A permanent GUI table cannot change. Use a mutable handle for interactive values.')
        TableValue.__setitem__(handle,key,value)
    def guard(self,callback):
        try:callback()
        except BaseException as error:
            self.error=error
            if self.loop:self.loop.quit()
    def emit(self,handle,event,*args):
        callback=self.callbacks.get((handle['id'],event))
        if callback:
            self.e.tick(self.e.current_token or self.visual.token)
            self.e.call_value(callback,list(args),self.e.current_token or self.visual.token)
    def native_resize(self,handle,width,height):
        self.native_put(handle,'width',width);self.native_put(handle,'height',height)
        self.emit(handle,'resize',width,height)
    def changed(self,handle,key,value,event):
        self.native_put(handle,key,value);self.emit(handle,event,value)
    def combo_changed(self,handle,value):
        text=handle.widget.currentText()
        self.native_put(handle,'value',value);self.native_put(handle,'text',text)
        self.emit(handle,'change',value);self.emit(handle,'text_changed',text)
    def container(self,handle):
        handle=self.require(handle)
        if handle.kind not in ('window','panel','scroll'):self.fail('This element cannot contain child controls.')
        return handle.content if handle.kind=='scroll' else handle.widget
    def make(self,name,kind,text,x,y,width,height,parent=None):
        name=self.text(name)
        if not name or len(name)>128 or name in self.elements or len(self.elements)>=500:self.fail('Use a unique ID of 1..128 characters; at most 500 elements may be open.')
        width=self.visual.integer(width,1,8192);height=self.visual.integer(height,1,8192)
        x,y=round(self.visual.number(x)),round(self.visual.number(y));text=self.text(text)
        if kind!='window':
            parent=parent if parent is not None else next((item for item in reversed(self.windows) if not item.closed),None)
            if parent is None:self.fail('Create a GUI window before adding controls.')
            native_parent=self.container(parent)
        else:
            if len([item for item in self.windows if not item.closed])>=16:self.fail('At most 16 GUI windows may be open.')
            native_parent=None
        W=self.W
        classes={'window':W.QWidget,'label':W.QLabel,'button':W.QPushButton,'input':W.QLineEdit,
                 'multiline':W.QPlainTextEdit,'checkbox':W.QCheckBox,'radio':W.QRadioButton,
                 'slider':W.QSlider,'progress':W.QProgressBar,'dropdown':W.QComboBox,'panel':W.QFrame,'scroll':W.QScrollArea,'image':W.QLabel}
        widget=classes[kind](native_parent)
        handle=Element(self,widget,kind,name,parent,dict(x=x,y=y,width=width,height=height,text=text,visible=True,enabled=True,checked=False,value=0,
                       font='Segoe UI',font_size=11,color='#C5CCD1',background='#080E0A' if kind=='window' else '#13271A',opacity=1,rotation=0))
        self.elements[name]=handle;self.widgets[id(widget)]=handle
        widget.setGeometry(x,y,width,height);widget.setMouseTracking(True);widget.installEventFilter(self.filter)
        widget.setAccessibleName(name)
        if kind=='window':widget.setWindowTitle(text);self.windows.append(handle)
        elif kind=='scroll':
            handle.content=W.QWidget();widget.setWidget(handle.content);widget.setWidgetResizable(True)
        elif kind in ('label','button','checkbox','radio'):widget.setText(text)
        elif kind=='input':widget.setText(text);widget.setMaxLength(65536)
        elif kind=='multiline':widget.setPlainText(text);widget.setMaximumBlockCount(2000)
        elif kind in ('slider','progress'):
            widget.setRange(0,100)
            if kind=='slider':widget.setOrientation(self.Qt.Orientation.Horizontal)
        elif kind=='dropdown':widget.addItem(text)
        if hasattr(widget,'clicked'):widget.clicked.connect(lambda *_:self.guard(lambda:self.emit(handle,'click')))
        if kind in ('checkbox','radio'):widget.toggled.connect(lambda value:self.guard(lambda:self.changed(handle,'checked',value,'change')))
        if kind=='input':widget.textChanged.connect(lambda value:self.guard(lambda:self.changed(handle,'text',value,'text_changed')))
        if kind=='multiline':widget.textChanged.connect(lambda:self.guard(lambda:self.changed(handle,'text',widget.toPlainText(),'text_changed')))
        if kind=='slider':widget.valueChanged.connect(lambda value:self.guard(lambda:self.changed(handle,'value',value,'change')))
        if kind=='dropdown':widget.currentIndexChanged.connect(lambda value:self.guard(lambda:self.combo_changed(handle,value)))
        self.style(handle)
        if parent is not None:
            native=self.container(parent)
            if native.layout():native.layout().addWidget(widget)
            if parent.kind=='scroll':native.setMinimumSize(max(native.minimumWidth(),x+width),max(native.minimumHeight(),y+height))
            widget.show()
        return handle
    def style(self,handle):
        colors=[]
        for key in ('color','background'):
            color=self.visual.color_value(handle[key]);r,g,b,a=color.getRgb();colors.append(f'rgba({r},{g},{b},{a})')
        handle.widget.setStyleSheet(f'color:{colors[0]};background-color:{colors[1]};')
        handle.widget.setFont(self.QFont(handle['font'],handle['font_size']))
    def assign(self,handle,key,value):
        handle=self.require(handle)
        if handle.frozen:self.fail('A permanent GUI table cannot be modified.')
        if key in handle.fixed_keys:self.fail('GUI IDs, kinds and parent IDs are fixed.')
        widget=handle.widget
        if key in ('x','y','width','height'):
            value=self.visual.integer(value,1,8192) if key in ('width','height') else round(self.visual.number(value))
        elif key in ('visible','enabled','checked'):value=self.e.boolean(self.e.current_token,value)
        elif key in ('text','font'):
            value=self.text(value)
            if key=='font' and (not value or len(value)>128):self.fail('Use a font family name of 1..128 characters.')
        elif key=='font_size':value=self.visual.integer(value,1,200)
        elif key in ('color','background'):self.visual.color_value(value)
        elif key=='opacity':
            value=self.visual.number(value)
            if not 0<=value<=1:self.fail('Opacity must be from zero to one.')
            value=Decimal(str(value))
        elif key=='rotation':
            if handle.kind!='image':self.fail('GUI rotation is supported for image labels; animate position/opacity for other controls.')
            value=Decimal(str(self.visual.number(value)))
        elif key=='value':
            if handle.kind not in ('slider','progress','dropdown'):self.fail('This control has no numeric value property.')
            value=self.visual.integer(value,0,widget.count()-1 if handle.kind=='dropdown' else 100)
        if key=='checked' and handle.kind not in ('checkbox','radio'):self.fail('Only checkboxes and radio buttons have checked state.')
        if key=='text' and handle.kind not in ('window','label','button','input','multiline','checkbox','radio','image'):self.fail('This control has no writable text property.')
        TableValue.__setitem__(handle,key,value)
        if key in ('x','y','width','height'):widget.setGeometry(handle['x'],handle['y'],handle['width'],handle['height'])
        elif key=='visible':widget.setVisible(value)
        elif key=='enabled':widget.setEnabled(value)
        elif key=='checked':
            widget.setChecked(value)
        elif key=='text':
            if handle.kind=='window':widget.setWindowTitle(value)
            elif handle.kind=='multiline':widget.setPlainText(value)
            elif hasattr(widget,'setText'):widget.setText(value)
        elif key in ('color','background','font','font_size'):self.style(handle)
        elif key=='value':widget.setCurrentIndex(value) if handle.kind=='dropdown' else widget.setValue(value)
        elif key=='opacity':
            if handle.kind=='window':widget.setWindowOpacity(float(value))
            else:
                effect=widget.graphicsEffect()
                if effect is None:effect=self.W.QGraphicsOpacityEffect(widget);widget.setGraphicsEffect(effect)
                effect.setOpacity(float(value))
        elif key=='rotation' and hasattr(handle,'image'):
            widget.setPixmap(self.QPixmap.fromImage(handle.image.image).transformed(self.QTransform().rotate(float(value))))
        if self.error:
            error=self.error;self.error=None;raise error
    def on(self,handle,event,callback):
        handle=self.require(handle);self.text(event)
        if event not in EVENTS:self.fail('Unknown GUI event; use '+', '.join(EVENTS)+'.')
        supported=(event not in ('click','change','text_changed','closing') or
                   event=='click' and handle.kind in ('button','checkbox','radio') or
                   event=='change' and handle.kind in ('checkbox','radio','slider','dropdown') or
                   event=='text_changed' and handle.kind in ('input','multiline','dropdown') or
                   event=='closing' and handle.kind=='window')
        if not supported:self.fail(f'The {event} event is not supported by this {handle.kind} control.')
        self.visual.handler(callback,EVENTS[event]);self.callbacks[handle['id'],event]=callback
    def layout(self,handle,direction):
        native=self.container(handle)
        if native.layout():self.fail('This container already has a layout.')
        if direction not in ('vertical','horizontal'):self.fail('Use vertical or horizontal layout.')
        layout=(self.W.QVBoxLayout if direction=='vertical' else self.W.QHBoxLayout)(native)
        for child in self.elements.values():
            if child.parent is handle:layout.addWidget(child.widget)
    def options(self,handle,items):
        handle=self.require(handle)
        if handle.kind!='dropdown' or not isinstance(items,ListValue) or not 1<=len(items)<=1024:self.fail('Dropdown choices need a nonempty list of at most 1024 text values.')
        for value in items:self.text(value)
        if handle.frozen:self.fail('A permanent dropdown cannot change.')
        widget=handle.widget;old=widget.blockSignals(True)
        try:
            widget.clear();widget.addItems(items)
            TableValue.__setitem__(handle,'value',0);TableValue.__setitem__(handle,'text',items[0])
        finally:widget.blockSignals(old)
    def image(self,name,path,x,y,width,height,parent=None):
        image=self.visual.image(path);pixels=image.image.width()*image.image.height()
        if self.image_pixels+pixels>20_000_000:
            self.visual.unload(image);self.fail('GUI images exceed the 20 million pixel budget.')
        try:handle=self.make(name,'image','',x,y,width,height,parent)
        except BaseException:self.visual.unload(image);raise
        handle.image=image;image.gui_users=getattr(image,'gui_users',0)+1
        self.image_pixels+=pixels;handle.widget.setPixmap(self.QPixmap.fromImage(image.image));handle.widget.setScaledContents(True)
        return handle
    def remove(self,handle):
        if handle.closed:return
        animation=getattr(self.e,'animation_backend',None)
        if animation:animation.cancel_target(handle)
        for child in list(self.elements.values()):
            if child.parent is handle:self.remove(child)
        handle.closed=True;self.elements.pop(handle['id'],None);self.widgets.pop(id(handle.widget),None)
        for key in list(self.callbacks):
            if key[0]==handle['id']:self.callbacks.pop(key,None)
        if hasattr(handle,'image'):
            self.image_pixels-=handle.image.image.width()*handle.image.image.height()
            handle.image.gui_users-=1;self.visual.unload(handle.image)
        handle.widget.deleteLater()
    def close_event(self,handle):
        if handle['id'] in self.closing:return
        self.closing.add(handle['id'])
        try:self.emit(handle,'closing')
        finally:
            self.remove(handle);self.closing.discard(handle['id'])
            self.windows=[item for item in self.windows if not item.closed]
            if self.loop and not self.windows:self.loop.quit()
    def close(self,handle=None):
        targets=[self.require(handle)] if handle is not None else list(self.windows)
        for item in targets:
            if item.kind=='window':item.widget.close()
            else:self.remove(item)
    def click(self,handle):
        handle=self.require(handle)
        if not isinstance(handle.widget,self.W.QAbstractButton):self.fail('click needs a button, checkbox or radio button.')
        handle.widget.click()
        if self.error:
            error=self.error;self.error=None;raise error
    def run(self,seconds=0):
        seconds=self.visual.number(seconds)
        if not 0<=seconds<=3600:self.fail('GUI run seconds must be zero (until closed) or at most 3600.')
        if self.running:self.fail('A GUI event loop is already running.')
        if not self.windows:self.fail('Create a GUI window before running it.')
        if not any(item['visible'] for item in self.windows):self.fail('Show at least one GUI window before running.')
        for item in self.windows:
            if item['visible']:item.widget.show()
        self.running=True;self.loop=self.visual.QEventLoop();timer=self.visual.QTimer();started=time.monotonic()
        def tick():
            try:
                self.e.tick(self.e.current_token or self.visual.token)
                if self.error:raise self.error
                if self.visual.error:raise self.visual.error
                if seconds and time.monotonic()-started>=seconds:self.loop.quit()
            except BaseException as error:self.error=error;self.loop.quit()
        timer.timeout.connect(tick);timer.start(20)
        try:self.loop.exec()
        finally:timer.stop();self.running=False;self.loop=None
        if self.error:
            error=self.error;self.error=None;raise error


def create_module(engine,name='gui'):
    backend=getattr(engine,'gui_backend',None)
    if backend is None:backend=GUI(engine);engine.gui_backend=backend
    exports={}
    def add(name,lo,hi,callback):
        def invoke(e,t,args):backend.visual.token=t;return callback(*args)
        exports[name]=Builtin('gui.'+name,invoke,lo,hi)
    add('window',4,4,lambda name,title,w,h:backend.make(name,'window',title,0,0,w,h))
    for kind in ('label','button','input','multiline','checkbox','radio','slider','progress','dropdown'):
        add(kind,6,7,lambda name,text,x,y,w,h,parent=None,kind=kind:backend.make(name,kind,text,x,y,w,h,parent))
    for kind in ('panel','scroll'):
        add(kind,5,6,lambda name,x,y,w,h,parent=None,kind=kind:backend.make(name,kind,'',x,y,w,h,parent))
    add('image',6,7,backend.image)
    def password(name,text,x,y,width,height,parent=None):
        handle=backend.make(name,'input',text,x,y,width,height,parent)
        handle.widget.setEchoMode(backend.W.QLineEdit.EchoMode.Password)
        return handle
    add('password',6,7,password)
    for key,lo,hi in (('layout',2,2),('options',2,2),('on',3,3),('run',0,1),('close',0,1),('click',1,1)):
        add(key,lo,hi,getattr(backend,key))
    add('off',2,2,lambda handle,event:backend.callbacks.pop((backend.require(handle)['id'],backend.text(event)),None) and None)
    add('find',1,1,lambda name:backend.elements.get(backend.text(name)))
    add('is_open',1,1,lambda handle:isinstance(handle,Element) and handle.owner is backend and not handle.closed)
    add('show',1,1,lambda handle:backend.assign(backend.require(handle),'visible',True))
    add('hide',1,1,lambda handle:backend.assign(backend.require(handle),'visible',False))
    module=ModuleValue('gui',exports);module.backend=backend;return module
