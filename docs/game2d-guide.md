# DeltaText 0.4 — first 2D games

`game2d` is a separate library with actual Qt windows and drawing. Studio and
exported Windows programs include it. When running source, use the environment
with `studio-requirements.txt`; the core console language itself still needs
only Python's standard library. No Python programming is needed in a game.

```dt
import game2d.
call game2d.window("My first game", 640, 360, "#080E0A", 60).
let player = game2d.entity("player", 20, 100, 30, 30, "lime").
set player.speed = 200.
function update(dt).
    if game2d.key("D").
        call game2d.move(player, player.speed * dt, 0).
    end if.
end function.
function draw().
    call game2d.text("Hold D to move", 20, 30, "white", 16).
end function.
call game2d.on("update", update).
call game2d.on("draw", draw).
call game2d.run(3).
```

This tiny example closes after three frames for a quick test. Replace
`call game2d.run(3).` with `call game2d.run().` to keep playing until the window
closes. In the three full game examples, an input prompt offers a frame count:
press Enter for normal play, or enter `8` for a short automatic run.

`dt` is elapsed seconds since the previous update, capped at 0.25 after a long
stall. Multiplying pixels per second by dt makes movement independent of frame
rate. Coordinates start at the top left; x increases right and y increases down.
Entities are automatically rendered. Update changes their positions; draw adds
text and shapes above them. Studio runs the entire game in its separate worker,
so Stop (Shift+F5) can end a game or an infinite callback.

## Windows, state, and events

| Function | Arguments and behavior |
| --- | --- |
| `window(title, width, height[, background, fps])` | Size 1–8192; fps 1–240, default 60; default background black |
| `run([frames])` | Start events until close, optionally 1–100000 frames |
| `close()` | Close the window and stop its timers/audio |
| `background(color)` | Change the clear color |
| `fullscreen(enabled)` | true for fullscreen; false for windowed |
| `on(event, handler)` | Register one named function for an event; a later registration replaces it |
| `timer(seconds, handler[, repeat])` | Call a zero-argument function; repeat defaults false; 0 < seconds <= 3600 |
| `pause(enabled)` | Pause update callbacks; drawing, input, collisions, and timers continue |
| `restart()` | Unpause and call your registered restart function |

Register an existing function value, without calling it: `call
game2d.on("update", update).` Event names and handler parameters are:

| Event | Parameters |
| --- | --- |
| `update` | `(dt)` |
| `draw` | `()` |
| `key_down`, `key_up` | `(key)` |
| `mouse_down`, `mouse_up` | `(button, x, y)` |
| `collision` | `(first_name, second_name)` |
| `restart` | `()` |

Use ordinary tables for health, inventory, scores, and menu state. A pause menu
can handle P in key_down and display its text in draw. Reset only the fields
you choose in restart; the library does not automatically reset your variables.
Use files/managed files to save and load text records. The supplied D.F.U game
demonstrates health, an inventory, a patrolling guard, collision events, a menu,
pause/restart, a timer, and a text save.

## Entities and graphics

| Function | Arguments and behavior |
| --- | --- |
| `entity(name, x, y, width, height[, color])` | New uniquely named, rendered table; default lime |
| `move(entity, dx, dy)` | Add movement offsets |
| `remove(entity)` | Remove it; later operations on it report an error |
| `show(entity)`, `hide(entity)` | Change visibility |
| `rect(x, y, width, height, color)` | Filled rectangle |
| `circle(x, y, radius, color)` | Filled circle |
| `line(x1, y1, x2, y2, color[, width])` | Line with default width 1 |
| `text(message, x, y[, color, size])` | Text with baseline at y; default white, size 16 |
| `clear()` | Remove persistent and current drawing commands |
| `image(path)` | Load a PNG/JPEG/other Qt-supported image; keeps transparency |
| `sprite(name, image, x, y, width, height)` | A rendered entity using a loaded image |

An entity has `name`, `x`, `y`, `width`, `height`, `color`, `visible`, `rotation`,
and `image`. Its name is fixed. Change other properties with normal `set`:
`set player.rotation = 45.` rotates around its center; width/height scale it.
Assign custom `speed`, `health`, or `inventory` properties yourself. Use mutable
`let` for entities that need movement; freezing an entity as permanent prevents
its modification. Removing required properties or giving them invalid types
produces a game diagnostic at use/render time.

Drawing calls before run remain until clear. Calls inside update/draw last for
the current frame; the next frame clears them. Entities draw below commands.
Colors accept names such as `"red"`, `"#80FF36"`, or `[r,g,b]` / `[r,g,b,a]`
with components from 0 to 255. Dimensions/radii cannot be negative; entities
need positive dimensions. Text sizes range from 1 to 200.

For a sprite, put `player.png` beside the program, load it with
`let image = game2d.image("player.png").`, then create it using
`let player = game2d.sprite("player", image, 50, 50, 64, 64).`.
Exported games need their images and sounds copied beside the EXE, keeping
the expected subfolders. Data assets are not embedded automatically.

## Input and collisions

| Function | Result |
| --- | --- |
| `key(name)` | Key is currently held |
| `pressed(name)` | Key went down since the previous frame |
| `released(name)` | Key went up since the previous frame |
| `mouse()` | `[x,y]` in window coordinates |
| `mouse_button(button)` | Button is held: 1 left, 2 right, 3 middle |
| `overlap(first, second)` | Axis-aligned entity rectangle overlap |
| `circles(x1,y1,r1,x2,y2,r2)` | Circle overlap using nonnegative radii |
| `inside(entity)` | Entire entity is inside the game window |

Use uppercase names for letters, or `LEFT`, `RIGHT`, `UP`, `DOWN`, `SPACE`,
`ESCAPE`. Key lookup accepts lowercase too. Named mouse handlers report
press/release positions. Held inputs clear when the window loses focus.

Collision events fire once when a visible pair begins overlapping; separating
then re-entering generates another event. Pair name order is not significant.
Rotated sprites still use their unrotated axis-aligned rectangle; this is not
pixel-perfect collision or a physics engine. Edge touching alone is not an
overlap. Collision does not automatically stop movement or resolve penetration;
your update/collision handlers decide the response.

## Audio

| Function | Arguments and behavior |
| --- | --- |
| `sound(path)` | Load a PCM WAV effect and return an audio handle |
| `music(path)` | Load background music using Qt's available codecs |
| `play(audio)` | Start playback |
| `stop(audio)` | Stop playback |
| `volume(audio, level)` | Level 0 to 1; initial level 0.5 |

Example instructions are `let effect = game2d.sound("pickup.wav").`,
`call game2d.volume(effect, 0.3).`, and `call game2d.play(effect).`.
Use `music` the same way for a background track. Playback is asynchronous;
keep the game running to hear it. Closing the game unloads its audio handles
and releases Windows file locks; load new handles before playing again. Calling
stop on a closed handle is harmless. Missing assets, missing output devices, and
decoder errors produce DT5001 diagnostics. Actual audibility and codecs depend
on the computer and device; hardware listening needs manual validation.

## Reliability and current boundaries

This first version supports one active game window per interpreter, at most
500 entities, 256 active timers, 10000 drawing commands per frame, 32 audio
handles, 20 MB per asset file, and a total loaded image budget of 20 million
pixels. Image dimensions are checked before decoding. Coordinates must be
finite and within one million. Existing execution limits also apply to game
frames, handlers, and timers. Repeated audio/image loads should happen during
setup, not every update. Close stops resources; the worker's exit releases them.

There is no tile map editor, physics solver, animation timeline, 3D renderer,
network multiplayer, or arbitrary graphics-backend access. Timer/delta timing
is approximate, not real-time scheduling. Drawing uses
[Qt QPainter](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QPainter.html), timers
use [QTimer](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QTimer.html), and WAV
effects use [QSoundEffect](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QSoundEffect.html).
These are implementation details; games use only the documented DeltaText API.
