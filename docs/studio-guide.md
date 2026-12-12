# DeltaText Studio 0.6.1

Select text and press **Ctrl+C** to copy; use **Ctrl+V** to paste. **Ctrl+A**
selects everything in the text box you are using. Copy Output, Copy Details,
Copy Conversation, and Edit → Copy All Code copy whole panels without selecting.
See [copying text](clipboard-fix.md) for the Studio 0.6.1 clipboard repair.

Normal startup now opens the Library Hub. Choose General or a focused
environment, create or reopen a local project, or open an existing `.dt` file.
Use **Home / Library Hub** to return from the editor. See
[Library Hub](library-hub.md) for statuses, project settings and safe navigation.

## Hide items in the project explorer

The project explorer shows `.dt` files (including `.DT`) and folders. Other file
types are filtered out. Right-click a file or folder and choose **Hide in Studio**
to hide it from this list. This does not delete, rename, or change anything on
disk, and an already open editor tab stays open. Hidden paths are saved in your
local preferences and apply to the same items when you restart Studio.

Choose **View → Restore Hidden Items in This Project**, or the same command on
the explorer's right-click menu, to show them again. Other projects' hidden items
stay hidden. You can still open a hidden file using **File → Open**.

DeltaText Studio is a desktop editor for the DeltaText 0.5 interpreter. It runs
real programs and keeps all original English syntax. Optional equals signs,
quoted strings, and parentheses are described in the Beginner's Guide.

## Launch without a terminal

Double-click `dist/DeltaText Studio.exe` after building, or use
`Launch DeltaText Studio.vbs` in the source project. The source launcher prefers
the built executable and otherwise uses this project's private `.venv` Python.
The packaged executable includes Python, Qt, the interpreter, examples, and
guides. It does not need a separate Python installation.

The source launcher needs the prepared private environment. If it is missing,
the launcher explains where to find the setup instructions rather than opening
a terminal or silently failing.

## Your workspace

- **Toolbar:** New, Open, Save, Open Project Folder, Run, Stop, and Check Syntax.
- **Left:** project folders and `.dt` source files. Double-click a file to open it.
- **Center:** multiple editor tabs, line numbers, and syntax colors.
- **Bottom:** Output with an input field for `ask`, Problems, and Debugger tabs.
- **Status bar:** current file, line, column, and interpreter status.

Open a project folder to choose the explorer's root. Opening a file twice
selects its existing tab. Tabs with a dot have changes you have not saved.

## Save and protect your work

Use Save or Save As from the File menu. Studio asks before closing a changed
document. Closing the app also checks every changed tab and asks before
stopping a running program.

Saving uses an atomic replacement so a failed editor save keeps the previous
file. If another application changes or removes the file, Studio asks what you
want to do. Save As lets you keep both versions. It refuses to save over another
tab's open file. The Save dialog adds `.dt` before checking for an existing file.

UTF-8, an existing UTF-8 BOM, and existing line endings are preserved. The editor
shows normal paragraphs while retaining the original separators, including
mixed separators inside literal text. New lines use the file's dominant line
ending; new documents use LF. Source files up to 5 MB can be opened.

Studio does not replace Git. Save checkpoints using the included Git guide
when you want a version you can return to later.

## Run a program

Write or open code, then click Run or press F5:

```dt
ask text What is your name? end text, store in name.
print text Hello end text, name.
```

Type your answer in the input field at the bottom and press Enter or Send.
The input field becomes available only when the program asks a question.

Run uses a snapshot of the current editor contents, including unsaved edits.
It does not save or replace your source file. A saved program uses its own
folder for relative data file paths. An untitled program uses the chosen project
folder. Built-in examples open as copies, so Save As chooses your own location.

Programs run in a separate process. You can continue editing while they run.
Stop or Shift+F5 terminates the process, including a loop or a wait for input.
The default 100,000-step interpreter limit also remains in effect; Settings
can raise it for longer programs.

By default, the source files open when you press Run are protected from
program writes. This also checks existing hard-link aliases when available.
Editor Settings can turn that protection off when you intentionally want a
program to edit source files. Programs can otherwise read, create, replace,
and append data files using the normal interpreter rules. Studio is not a file
sandbox, and Stop does not undo writes already completed or guarantee that a
write interrupted by termination was complete.

Check Syntax or F6 checks grammar without executing the program. It does not
prove that variable names, types, or files will be valid at runtime.

## Problems and suggested repairs

Live checking waits briefly after typing and analyzes a snapshot in a separate
process. It never executes instructions or reads the data files named in your
program. Incomplete typing is a warning when appropriate. F6 is an explicit
check and treats unfinished syntax as an error.

The Problems tab shows red errors, yellow warnings, blue recommendations, and
a lime success message after a syntax check without findings. Syntax success
does not prove that a program will run successfully. Possible undefined names,
permanent updates, and literal zero divisors are warnings because execution
paths affect whether they happen. Missing files, input values, and value types
are checked when the relevant instruction runs.

Each finding has a code, location, excerpt, explanation, and suggested next
step. Filter by severity, expand an explanation, or click a finding to jump to
its line. Markers beside line numbers and underlines show locations in the
editor. Changing a buffer clears its old findings and marks it unchecked; rerun a check
for current findings. Navigation to an old run can open its snapshot instead
of replacing your edits.

When a correction is clear, select a finding and click **Preview Suggested Fix**.
Review the highlighted before/after code, then Apply or Cancel. Nothing changes
until you accept. Ctrl+Z undoes the entire repair. A repair is refused if you
have edited the buffer since the finding or while its preview was open.
Proposals are parsed before being offered, but still need your review: they
cannot know the meaning you intended or guarantee runtime success. Ambiguous
errors keep their explanations without a guessed code edit.

Version 0.2.1 shows colored correction examples at normal or detailed diagnostic
detail. Mixed comparisons such as `is less than =` show both strict and inclusive
alternatives, with an explanation of their different meanings. The application
does not choose between those meanings. Clear redundant spellings such as
`is not =` can offer an explicit, undoable repair. Missing-period locations now
agree with the parser and command-line errors. See `diagnostic-improvements.md`
for the error-code coverage and regression results.

## Errors

Errors appear in red with their file and source location. Click Go to Error
to select that line in the editor. If you changed or closed the original tab
after starting the run, Studio opens the original run snapshot in a new tab
and preserves your newer work.

The output panel is bounded to keep the editor responsive. Older output is
removed as the panel fills, and individual output values over 65,536 characters
are shortened with a warning. This affects the display, not variable values or
file contents. Clear removes the displayed output.

## Editing tools

| Action | Shortcut |
| --- | --- |
| New / Open / Save | Ctrl+N / Ctrl+O / Ctrl+S |
| Save As | Ctrl+Shift+S |
| Close tab | Ctrl+W |
| Open project folder | Ctrl+Shift+O |
| Undo / Redo | Ctrl+Z / Ctrl+Y |
| Find / Replace | Ctrl+F / Ctrl+H |
| Keyword completion | Ctrl+Space |
| Run / Stop / Check Syntax | F5 / Shift+F5 / F6 |
| Start Debug / Step | F9 / F10 |
| Build Executable | Ctrl+Shift+B |
| Larger / smaller font | Ctrl+= / Ctrl+- |
| Indent / remove indentation | Tab / Shift+Tab |
| Exit | Ctrl+Q |

Find and replace acts on the current tab, supports match-case and whole-word
options, and wraps around. Replace All is one undoable edit.

Autocomplete opens while you type and suggests supported commands, phrases,
earlier mutable/permanent names, and condition/loop/input/file snippets. The
innermost open block's ending is prioritized. A declaration inside a condition
or loop belongs to its enclosing scope, but may never execute; a name
suggestion is not proof that it has a runtime value. Future declarations are
not suggested. Descriptions and syntax colors explain each item. Arrow keys
select, Tab or Enter accepts, and Escape dismisses. Ctrl+Space opens the menu
manually. Commands are suppressed inside comments and both kinds of text.
Hover over supported keywords or earlier names for a short explanation.

When an instruction is unfinished or invalid, matching supported keywords also
appear as fallback suggestions. Contextual choices remain first. A suggestion
does not mean the whole line is valid: `test if` can complete `if`, but `test`
is not a DeltaText instruction. Inside English literal content, only its
`end text` closer is offered when you begin typing that phrase. Comments and
quoted string content still suppress executable keywords.

Typing `(` or `"` inserts a matching closer and places the cursor between the
characters. Typing an existing closer moves past it. A selected range can be
surrounded, and Backspace between an empty pair removes both characters as
one undoable edit. Literal content and escaped quotes are preserved. An
unmatched `)` gives a status-bar hint instead of guessing a new expression.

Automatic block completion is available in Editor Settings and defaults to
off to preserve earlier Enter behavior. When enabled, Enter after a new `if`,
`repeat`, or `while` header can insert its matching ending. Completion and
pairing are editing conveniences; review the result before running it.

Automatic indentation helps align blocks but is not needed to execute code.
It does not add padding inside literal text. Settings control indentation width,
automatic indentation, word wrap, font size, program step limit, and source
protection. Large files remain runnable; syntax highlighting and completion are
limited beyond 250,000 characters to preserve editing responsiveness.

Editor Settings independently control autocomplete, automatic keyword and
block completion, each kind of pairing, live checks, recommendations, quick
fixes, hover help, debug indicators, diagnostic detail, and highlighting. The
autocomplete switch controls the whole popup; the automatic keyword switch
controls typing-triggered suggestions, leaving Ctrl+Space available when the
popup is enabled. **Restore default editor settings** resets these controls;
OK saves them and Cancel leaves current settings in place.

## Build a program to share

File → Build Executable, the toolbar button, or Ctrl+Shift+B exports your current
editor snapshot as a Windows console EXE. It contains the interpreter, so the
recipient needs neither Python nor Studio. Extra data files must be included
separately beside the executable. Building checks syntax without running the
program. Cancel Build stops a pending export; existing source files are protected.
Use Output for the result and Problems for source errors. See `program-builds.md`
for a complete walkthrough, path rules, limits, and developer commands.

## D.F.U themes

The default **D.F Command** theme uses the requested dark military green UI and
red, lime, blue, purple, orange, yellow, cyan, silver, green, and white syntax
colors. Comments and literal text use the interpreter's lexical rules, so
keywords inside them do not become executable-looking commands.

String content is cyan; quotation marks and parentheses are silver. English
`text` and `end text` delimiters are silver around cyan content. Complete
`end if.`, `end while.`, and `end repeat.` statements are silver. The colors
for string content, block endings, and parentheses/quotes are separate settings.
Old saved themes load with the new punctuation color added automatically.

View → Theme Colors lets you change each interface and syntax color, name your
theme, save it as JSON, load it again, or restore the default. Presets include
C.D.F, Ch.D.F, D.F.K.F, D.G.E.G, D.F.L.E.G, and D.F.L.E.A. Colors are checked for
readable text contrast before they are accepted. Themes change appearance only.

Preferences are stored locally under the Windows user's local application-data
folder in `DeltaText/DeltaText Studio/preferences.json`. Nothing is uploaded.
The application can display its guides offline through the Help menu.

## Supported language

Studio uses the DeltaText 0.5 interpreter: comments, text, input/output,
mutable/permanent variables, arithmetic, comparisons, logic, conditions,
repeat/while loops, and UTF-8 file handling, plus functions/returns, collections,
modules, managed files, conversions, for-each/ranges, and try/catch. See the
built-in Keyword Reference and Language Specification for exact syntax.

## Debug one instruction at a time

Click beside a line number to add or remove a breakpoint, then press F9 or
choose Run → Debug. The debugger pauses before the first instruction. F10
executes one instruction and pauses at the next instruction or loop check.
Resume continues until a breakpoint, requested pause, error, or completion.
The Run menu and Debugger tab provide Pause, Resume, and Step controls.
Shift+F5 or Stop terminates the worker even while it is paused or awaiting input.

The highlighted line has not executed yet. The read-only table shows current
local and enclosing variable values, types, and permanent flags. Values are limited to 256
display characters and at most 500 names; underlying values are unchanged.
The stack shows the global program and active function calls. Step enters
function bodies and shows local parameters. Imported stops show their filename;
Studio does not highlight a main-file line for another module. A separate
Step Over command is not implemented; Resume continues to a breakpoint.

Breakpoints are temporary line numbers in each tab, not saved program content.
Check them again after inserting or deleting lines. Only executable instructions
and loop checks can pause; a breakpoint on a comment, blank line, or `end` line
has no effect. Loops can pause again at their header while checking another
iteration. A program waiting for input must receive input or be stopped; Pause
takes effect at the next instruction/check. A single file operation must return
before stepping or Pause can take effect, while Stop can terminate its process.
Stop does not undo file writes. Ordinary F5 execution does not use breakpoints.

Execution uses a snapshot. If you edit during debugging, the current-line marker
is withheld when the buffer no longer matches; restart Debug for the new text.
The last variable table after termination is a snapshot, not a running program.

## Private diagnostic reports

Help → Review Diagnostic Report shows a local report before you copy or export
it. It contains application/language versions, OS/Python versions, recent event
categories and error codes, and sanitized internal exception types/frames.
Source code, file paths, variable values, and raw exception messages are excluded
because they can contain private data. Program errors and internal worker
failures have separate categories. No report is sent automatically.

An unexpected application exception opens a dialog and writes the sanitized
report beside preferences as `studio-error.log`. Save your work after such a
dialog. The log does not store program contents. Recent events are bounded to
100 entries. Copy/Export is an explicit action, and you should review a report
before choosing to share it.

The four issues in `code-review.md` have not been patched in the core interpreter
as part of this application work. Studio runs isolated workers with ordinary
decimal defaults and a compatible integer-display limit, and reports unexpected
worker failures without closing the editor. The core's previous review tests
remain available and intentionally reproduce those earlier findings.

## Source setup, updates, and rebuilds

The ready-made executable needs no commands. These developer commands are only
for rebuilding from source, from the DeltaText project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studio-requirements.txt
.\.venv\Scripts\python.exe studio_launcher.py
.\.venv\Scripts\python.exe -m unittest discover -s studio_tests -v
.\.venv\Scripts\python.exe build_studio.py
```

The build writes `dist/DeltaText Studio.exe`. Close a running copy before
replacing it during an update. Your source files and saved preferences are
outside the executable and are retained. If you change only `.dt` programs,
you do not need to rebuild Studio.

The desktop build uses pinned PySide6 and PyInstaller versions. The interpreter
itself still needs only the Python standard library. The original core tests
remain runnable with `python -m unittest discover -s tests -v`.

## Language and game expansion (0.4)

Help → Language expansion explains functions, input expressions, managed files, collections, modules, loops, and recoverable errors. Help → 2D game guide lists every game2d function. Help → Open Example includes three actual game windows. Enter plays normally; a numeric frame count runs briefly. Stop closes the separate worker. New syntax uses the existing independently customizable D.F.U colors and preferences. Ctrl+Space also offers imported library members and known table properties; argument hints appear in the status bar. Debug steps into functions and displays their local parameters and call stack.

For source examples imported from Help, supporting module declarations are read from the bundled examples folder while ordinary data writes still use your selected project folder. After Save As, copy the support folder beside your saved module example. Export embeds the .dt dependencies; images and sounds still travel beside the EXE.
