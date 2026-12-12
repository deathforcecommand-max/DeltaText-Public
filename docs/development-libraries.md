# Verified development library reference

## Graphics drawing and game objects

`import graphics` uses the same renderer as Game. It does not import the public
game2d module or require a Game project. Coordinates are logical pixels, origin
top left; x increases right and y down. Angles are clockwise degrees. Colors are
names, #RRGGBB or [r,g,b,alpha] with components 0..255.

```dt
import graphics
call graphics.window("Drawing",400,240)
let box=graphics.entity("box",20,40,40,40,"lime")
set box.rotation=20
set box.layer=2
call graphics.opacity(box,0.5)
call graphics.rect(100,40,60,60,"orange")
call graphics.text("Hello",20,160,"white",18)
call graphics.run(120)
```

window(title,width,height[,background,fps]), run([frames]), close, background,
fullscreen, on, timer, entity, move/remove/show/hide, rect/circle/line/text/clear,
image/sprite/unload, resize, camera(x,y[,zoom]), follow(entity), layer(integer),
scale(entity,xFactor,yFactor), opacity, font(family), clip/unclip, key/pressed/
released/mouse/mouse_button are implemented. Camera transforms rendering; mouse
coordinates stay window-relative. Entities are mutable tables; permanent targets
reject changes. Remove sprites using an image before unloading it.

## Game scenes and movement

`import game2d` adds scene(name), change_scene(name), scene_name(), id(entity),
velocity(entity,vx,vy), gravity(x,y), resolve(first,second[,bounce]). A velocity
call opts an object into automatic motion in pixels/second; gravity is pixels
per second squared. Only active-scene entities render/move/collide. Static draw
commands and the camera are program-wide. on("update",function) receives delta
seconds; draw receives no arguments. Other event names: key_down/up(key),
mouse_down/up(button,x,y), mouse_move(x,y), collision(name1,name2), restart(),
resize(width,height), closing(), scene_enter/exit(name). Bodies and resolve are
basic motion/AABB separation, not an advanced physics solver. Keyboard/mouse are
implemented; no controller API. Animation is an optional separate library.

## Audio independent playback

```dt
import audio
let sound=audio.sound("tone.wav")
call audio.volume(sound,0.3)
call audio.play(sound)
call audio.run(1)
call audio.pause(sound)
call audio.resume(sound)
call audio.stop(sound)
call audio.unload(sound)
```

sound(path) supports PCM WAV, music(path) installed Qt codecs. play is asynchronous;
pause/resume preserve position for new Audio handles. loop(handle[,true]),
volume(handle,0..1), master(level), sound_volume(level), music_volume(level),
mute/unmute, position(handle) milliseconds, completed(handle), close(),
on_complete(handle,zeroArgumentFunction) are implemented. run(seconds) explicitly
processes events when no Game/GUI loop is running. No window is required. Audio
WAS played/paused/stopped/completed checks actual recorded actions once; it never
plays, waits or registers a callback. Legacy game2d.sound is not position-resumable.

## GUI native windows and controls

```dt
import gui
let window=gui.window("main","Hello",400,200)
let label=gui.label("message","Ready",20,20,250,40)
let button=gui.button("go","Go",20,80,100,40)
function clicked()
set label.text="Clicked"
end function
call gui.on(button,"click",clicked)
call gui.run()
```

Controls label/button/input/password/multiline/checkbox/radio/slider/progress/
dropdown use (id,text,x,y,width,height[,parent]). panel/scroll use
(id,x,y,width,height[,parent]); image uses (id,path,x,y,width,height[,parent]).
Parent defaults to the latest open window. layout(container,"vertical" or
"horizontal"), options(dropdown,listOfText), find(id), is_open, show/hide,
close([handle]), click(button), on/off are implemented. Mutable properties:
x/y/width/height/text/visible/enabled/checked/value/font/font_size/color/background/
opacity. Rotation is supported only by GUI image labels. Window text is its title.
Event names: click(), text_changed(text), change(value), mouse_move(x,y),
key_down/up(key), resize(width,height), closing(). Register a named function of
the appropriate parameter count; no string callbacks. WAS is not an event handler.

## Animation keyframes and timelines

```dt
import graphics
import animation
call graphics.window("Move",400,200)
let box=graphics.entity("box",10,60,30,30,"lime")
let move=animation.make("move",box,"x",1)
call animation.keyframe(move,1,300)
call animation.easing(move,"ease_in_out")
call animation.start(move)
call animation.run()
check if move was completed,store in finished
print finished
call graphics.close()
```

make(name,target,property,durationSeconds), keyframe(handle,time,value),
timeline(name), add(timeline,child[,offset]), start/restart/pause/resume/stop,
speed(handle,multiplier), loop(handle[,true]), easing(handle,name),
on_complete(handle,zeroArgumentFunction), completed, run([seconds]), unload are
implemented. Use make, not create: create is an existing file instruction.
Properties: x/y/width/height/rotation/scale/color/opacity; GUI also background,
GUI rotation only images. Scale multiplies captured dimensions. Time zero captures
the initial value. Easing: linear, ease_in, ease_out, ease_in_out. Child animations
are controlled by their timeline after add; nested timelines are unsupported.
Conflicting overlapping writes are rejected. WAS started/paused/stopped/completed
are historical facts. Completion callbacks are separate. Looping playback needs
a finite run(seconds) or a separate close/stop action. Closing a target cancels
its animations. Limits: 128 animations, 64 frames each, 4096 frames total.

## Academy and unavailable APIs

Academy is a Studio learning workspace, not an imported programming library.
never executes generated code. The AI language API, full physics engine,
networking, database, system and security libraries remain IN DEVELOPMENT.
No invented commands for those libraries are available. A parser check proves
grammar only, not resource availability, API existence or correct behavior.
