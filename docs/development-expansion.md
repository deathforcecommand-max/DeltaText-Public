# Development expansion — contract and staged record

Baseline: commit 9e1b03f, tag fallback-before-development-expansion; 575 tests
pass (343 core/AI, 197 Studio, 35 review). Existing rendering, game loop, input,
collisions, image/audio resources, scopes/history, local AI and Studio are reused.
No T.A.M files or unrelated projects belong to this update.

## Public command contract

No new punctuation or statement grammar is needed. Use existing instructions:
`import graphics`, `call graphics.window("Demo",640,360)`, and ordinary `let`,
`set`, functions and events. Members use the existing dot notation; periods and
suitable newlines retain their established meaning. Module members are the public
allowlisted commands. New APIs are documented and tested before being marked
functional. Application callbacks use function values, not source strings.

Coordinates are logical pixels, origin top left, positive x right/y down. Camera
coordinates apply to rendering, while input mouse coordinates stay in the window.
Angles are degrees clockwise. Scale/zoom must be positive. Layers sort from low
to high and retain creation order within one layer. Alpha is 0..1, color channels
0..255. The worker process isolates visual programs from Studio's UI.

Stage 2 adds independently importable graphics sharing the existing Game renderer:
window/run/close, original shapes/text/images/entities/input, resize, layer,
camera, follow, scale, opacity, font, clip and image unloading. Existing game2d
commands remain compatible. Public graphics resources use the same limits as the
existing renderer, with explicit cleanup. No alternate rendering engine is added.

Subsequent stages: scenes/motion/gravity and game demonstrations; independent
audio controls; GUI controls/events; independent time-based animation; Academy
with restricted exercises; AI tutoring/evaluation; final Hub/status/release gates.
This is a staged contract, not a claim that all later stages already exist.

Stage 2 gate: 347 core/AI, 197 Studio and 35 review tests pass (579 total).
Four new tests use actual Qt windows/images and check shared identity, camera,
layers, clipping, resize, unload, resource budgets and permanent-table guards.
The existing eight game tests also pass. Graphics no longer requires the game
environment; Hub import/dependency expectations were updated accordingly.
These are automated offscreen rendering checks, not manual hardware verification.

Stage 3 adds scene(name), change_scene(name), scene_name(), id(entity),
velocity(entity,vx,vy), gravity(x,y) and resolve(first,second[,bounce]). Names
remain globally unique; at most 64 scenes and 500 total live objects. Only the
active scene's entities render, receive automatic motion and generate collision-entry
events. Bodies opt in through velocity(); gravity is acceleration per second.
resolve performs one minimum-axis AABB separation; it is not a full physics solver.
Scene enter/exit callbacks receive the name; closing(), resize(width,height) and
mouse_move(x,y) callbacks extend the shared window. Pause preserves its original
behavior: update/motion pauses, drawing/input/timers continue. Game state remains
ordinary tables and variables. Animation is not a Game dependency.

Demonstrations: existing movement-2d.dt, collision-2d.dt and dfu-2d-game.dt;
new development/scenes.dt, health.dt and collect.dt. The new programs accept a
frame count for automated checks or empty input for interactive play. No controller
API is advertised: the installed Qt foundation has no gamepad integration or
verified controller hardware. Keyboard and mouse remain supported.

Stage 3 gate: 352 core/AI, 197 Studio and 35 review pass (584). New demos
execute real frames. Physics requires explicit velocity() opt-in; old custom
body properties do not activate it. Drawing clear also clears transient metadata.

## Audio contract

`import audio` does not require a game window or GUI project. sound(path) loads
PCM WAV; music(path) uses locally available Qt codecs. Both new handles support
play/pause/resume/stop, loop(handle[,true]), volume(handle,0..1), master(level),
sound_volume(level), music_volume(level), mute/unmute, position(handle) in ms,
completed(handle), unload(handle), on_complete(handle,function) and close().
Playback is asynchronous. run(seconds) explicitly processes events without a
window; a running game/GUI event loop also processes audio. No Python code needed.

Audio reuses the existing loader, file-size checks, device diagnostics and shared
32-handle budget. Shared program cleanup (audio.close or game-window close)
releases players and Windows decoder locks. New sound handles use QMediaPlayer
for position-preserving pause; legacy game2d.sound remains QSoundEffect. Attempting
position-preserving pause on a legacy effect gives a clear diagnostic rather than
pretending to resume at the correct position. Audio gain multiplies handle,
master and channel volumes. Missing/invalid assets and unsupported codecs produce
language errors; codecs and physical output depend on the machine.

Named audio handles support WAS played/paused/stopped/completed where the backend
supports the action. Played/paused/completed facts follow actual native playback
state; stopped records a successful explicit stop. Facts are sticky and per handle;
completed(handle) describes the current playback, not the whole historical lifetime.
No values or callbacks execute when a WAS condition is checked. Live completion
callbacks are separate from historical conditions. Resource facts are bounded
flags, not an unbounded action log. Future GUI/game WAS events are not advertised.

Automated audio tests use a silent PCM WAV and real Qt playback states. They do
not establish physical audibility; human listening remains a release limitation.

Stage 4 gate: 355 core/AI, 197 Studio and 35 review pass (587). Tests verify real
playing/paused/end states, multiplicative mixer gain, loop configuration, one
completion callback, sticky history, cleanup and old game audio compatibility.
Creating a window no longer drops references to audio preloaded without one.

## GUI contract (stage 5)

`gui.window(id,title,width,height)` returns a mutable property table. Controls
use `gui.label/button/input/multiline/checkbox/radio/slider/progress/dropdown`
with `(id,text,x,y,width,height[,parent])`. Containers panel/scroll use
`(id,x,y,width,height[,parent])`. Parent defaults to the most recent open window.
`gui.image(id,path,x,y,width,height[,parent])` creates an image label.
`gui.layout(container,"vertical"/"horizontal")` arranges direct children;
`gui.options(dropdown,[...])` replaces its choices atomically.

Supported table properties include x/y/width/height, text, visible, enabled,
checked, value, font/font_size, color/background, opacity and image-label rotation.
IDs, kinds and parent IDs are fixed. Use mutable let handles for interactive
controls. Source assignment honors permanent-table restrictions.
on(handle,event,function) accepts click(), text_changed(text), change(value),
mouse_move(x,y), key_down(key), key_up(key), resize(width,height), closing().
Callbacks are ordinary DeltaText functions, never strings or background WAS tests.
run([seconds]) shows windows and processes events in the program worker; zero
means until windows close. close([handle]), show/hide, click(button), find(id),
is_open(handle) and off(handle,event) manage resources. Caps: 16 windows, 500
controls, 64 KiB text per control, 1024 dropdown choices, 20 million GUI image
pixels. No modal dialogs or unrestricted native-object access are exposed.

Stage 5 gate: 361 core/AI, 197 Studio and 35 review pass (593). The calculator,
login demonstration, health app, settings form and controls app are registered
examples. Automated native-widget interaction verifies their behavior, including
calculator output 13, damage/heal values, settings changes and enabled controls.
Image pixels and shared-resource cleanup are also checked. The login example is
explicitly a form demo, not a credential or authentication system. password()
provides a masked input. Event registration rejects events unsupported by a
control, and dropdown text reflects the selected option. Physical/manual UI
inspection remains separate from these automated offscreen checks.

## Animation contract (stage 6)

Animation is an optional library depending on shared Graphics, never an automatic
Game dependency. `animation.make(name,target,property,durationSeconds)` creates
a named property animation. `keyframe(handle,seconds,value)` adds or replaces
frames (time zero starts with the captured property). Targets are live mutable
Graphics/Game entities or GUI controls from the same program. Properties: x, y,
width, height, color, opacity, scale; rotation for entities and GUI image labels,
background for GUI. Scale multiplies the captured initial width and height.

`timeline(name)` and `add(timeline,child[,offsetSeconds])` schedule property
animations. Nested timelines and overlapping writes to the same property are
rejected, including scale versus width/height. Set a child's speed before adding
it. Control the group afterward. Commands: start/restart, pause/resume, stop
(keeps displayed values), speed(0.01..100), loop([true]), easing(linear/ease_in/
ease_out/ease_in_out), on_complete(function), completed, run([seconds]), unload.
run() exits when idle; a time limit returns without stopping a looping animation.
Game/GUI loops also process the animation clock. Closing/removing targets cancels
their animations. Names/frames/callbacks are released on unload.

Limits: 128 handles, 64 keyframes each, 4096 total, durations/timelines at most
3600 seconds. WAS started/paused/stopped/completed are bounded historical facts;
callbacks are separate. Completion means a nonlooping playback ended. Repeating
playback does not mark the parent completed. Times use monotonic elapsed seconds,
not frame counts. Native timers, rendered pixels, interpolation, timelines, GUI
opacity, callbacks, permanent guards, cleanup and two demonstrations are tested.
No skeletal, particle or 3D animation is advertised.

Stage 6 full gate: 367 core/AI, 197 Studio and 35 review pass (599). The audio
completion test now waits for a native completion state with a four-second cap,
rather than assuming the decoder completes within a fixed 1.2-second sleep.
One additional scale/callback cleanup regression is checked after the full gate.

## Academy contract (stage 7)

The Hub opens a dedicated Academy window without creating a project or loading
an AI model. Its initial 23-course progression has one introductory lesson per
requested topic. Core challenges include programs, fill/fix/logic tasks, output
prediction and a small health project. Media courses begin with questions and
verified runnable examples. Larger advanced hands-on curricula remain future work.
See academy.md for the full user guide, restrictions and local progress format.

Checks use the actual parser/interpreter in a fresh restricted child process:
2000 steps, 16 KiB source, 8 KiB output, 256 MiB memory, two CPU seconds and an
eight-second parent deadline. Actual Windows Job Object enforcement is tested
with a rejected 300 MiB allocation. Worker startup fails closed if guards fail.
Normal and managed files share private-folder restrictions and bounded quotas.
Edits, lesson switches and closing cancel only the exercise worker. Highlighting
format refreshes no longer cancel a valid check; source content is compared.

Progress persists separately from normal projects/settings. Four reviewed hint
levels, explicit solution display, repair previews, revisit/reset and practice
recommendations are available offline. Completion remains recorded after a later
failed practice attempt. Syntax, runtime and behavioral feedback remain distinct.

Stage 7 gate: 368 core/AI, 204 Studio and 35 review pass (607). All 23 examples
and solutions run; alternative code, worker limits, file traversal rejection,
managed files, hints, progress and no-project/no-AI Hub entry are covered.

## Studio integration (stage 9)

Release 0.8.0 retains all prior syntax/settings and the main executable filename.
Library aliases complete from the same catalog used by runtime registration;
Graphics/Audio/GUI/Applications/Animation are functional BETA entries. Academy is
a separate Hub entry. Native workflows now include shared Graphics, GUI callbacks,
Animation timelines and an actual guarded Academy child process. The executable
builder's isolated checks add the new libraries and Game scenes/motion.

New standalone Graphics and Audio demonstrations include a locally generated
quiet PCM tone asset. Automated Audio demonstration checks mute output. Existing
0.6.1 main and repaired 0.5 executable hashes were recorded before packaging.
Legacy sound position now reports an unsupported operation rather than inventing
zero, and audio cleanup drops callbacks. Academy controls fit two shorter rows.

Stage 9 gate: 374 core/AI, 210 Studio and 35 review pass (619). README, ROADMAP,
specification and guides describe only implemented behavior and documented limits.

## Final release source gate (stage 10)

621 tests pass: 374 core/AI, 212 Studio and 35 review. Final regressions cover
General nested-example discovery, unsaved bundled-media lookup without changing
normal file bases, and timeline easing. Packaged verification records and hashes
are written separately after building to avoid self-referential archive hashes.
