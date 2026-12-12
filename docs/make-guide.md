# MAKE creation — DeltaText 0.8.1

MAKE creates a new value or file using existing DeltaText creation systems.
It does not read existing contents or open a desktop document. CREATE continues
to work. Periods are optional at suitable newlines, with the same rules as before.

## Tables and files

```dt
make table named soldier
set soldier.health=100
then if soldier was created
    print "Created",soldier.health
end then if
```

`make table named soldier` behaves like `create table named soldier`: it stores
a fresh mutable table in that binding, subject to existing permanent-variable
and scope restrictions. Use global/local before MAKE to select the binding scope.
An existing mutable binding can be updated; a permanent binding is protected.

```dt
make file named "soldiers.txt"
write "Ready" to file "soldiers.txt"
read file "soldiers.txt",store in contents
print contents
```

`make file "soldiers.txt"` also works. MAKE FILE uses the existing exclusive
CREATE FILE operation: an existing file causes an error and is never replaced.
Paths may be variables, quoted text, or `text ... end text`. Permissions, Studio
source protection, private Academy file rules and error reporting are preserved.
File paths are not scoped bindings. No folder creation API exists, so MAKE FOLDER
is unsupported. Reading, writing and appending retain their original behavior.

## Library creations

Use `make KIND [named variable] using constructor(arguments)`. Import the library
first. Existing argument order, types, IDs, limits and cleanup rules still apply.
The variable receives the constructor's result; omitting named discards it.
The explicit constructor makes GUI versus Game/Graphics choices unambiguous.

```dt
import gui
make window named app using gui.window("main","MAKE demo",320,180)
make button named action using gui.button("go","Go",20,40,100,35)
print action.text
call gui.close()
```

| MAKE type | Existing constructors |
| --- | --- |
| window | gui.window, graphics.window, game2d.window |
| button, label, input, password, multiline | matching gui member |
| checkbox, radio, slider, progress, dropdown | matching gui member |
| panel, scroll | matching gui member |
| object | graphics.entity, game2d.entity |
| sprite | graphics.sprite, game2d.sprite |
| image | graphics.image, game2d.image, gui.image |
| scene | game2d.scene |
| animation | animation.make |
| timeline | animation.timeline |
| sound | audio.sound, game2d.sound |
| music | audio.music, game2d.music |

Game/Graphics window constructors return no handle, so omit named for those:
`make window using graphics.window("Drawing",400,200)`. GUI windows return
property tables. Other named results follow ordinary mutable assignments.
Library aliases and variables holding an actual constructor work; arbitrary
functions or expressions computing a constructor are rejected. A mismatched
constructor is rejected before its arguments execute. Permanent destinations
are checked before allocation. Runtime failures remain ordinary language errors.

MAKE does not automatically import libraries or change project security rules.
General offers every implemented MAKE kind. Specialized completion lists offer
Core table/file forms plus constructors from enabled libraries/dependencies.
Explicit imports continue to work in specialized projects, as before.

## History, diagnostics and learning

Successful named creations use the existing binding history. THEN IF can test
`soldier was created` without an earlier ordinary IF. Failed/skipped creations
do not create a binding or new history. Existing historical facts are not erased
by later failures. MAKE does not change the saved ordinary condition; THEN DO
still requires its existing successful previous condition.

File creation does not introduce filename-based WAS checks. Inspect a file with
the existing files.exists API. WAS created means a named binding/property was
created; it is not a permanent file audit log. Resource playback history remains
separate from creation.

DT2501 explains unsupported types, missing clauses and mismatched constructors.
A clearly missing named in MAKE TABLE offers an explicit Preview Suggested Fix;
ambiguous choices such as GUI versus Graphics are not repaired automatically.
MAKE shares CREATE's syntax color. Existing variables named make and members
such as animation.make remain valid. The new Academy lesson uses the actual
restricted interpreter, four reviewed hints and explicit solutions. AI references
teach these verified forms without changing the local backend or executing code.

This MAKE checkout/build is separate from the concurrent OPEN update. No OPEN,
REMOVE, CHANGE, SHOW or HIDE statement is added by this update. Existing library
members with those names remain available.
