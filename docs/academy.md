# DeltaText Academy

Choose **DeltaText Academy** in the Library Hub. No project, account, AI model or
internet connection is required. The editor, D.F.U colors, Problems panel and
explicit repair previews are the same components used by Studio.

Use **Back to Library Hub** at the top to leave Academy. Your answer and learning
progress are saved; an active check or tutor request is cancelled. Reopening
Academy lets you continue your lesson.

This first curriculum has one introductory lesson for each of 23 course topics:
introduction, printing, numbers/text, mutable/permanent variables, arithmetic,
input, comparisons, conditions, repeat loops, functions, tables, scopes, THEN,
WAS, CHECK, debugging, private files, Graphics/Audio, GUI, Game, Animation and a
small health project. Core lessons use executable challenges. The four media
topics begin with questions and runnable reference examples, not unrestricted
media execution inside the exercise checker. Larger hands-on courses remain
future curriculum work. No planned language API is taught as available.

Read the explanation and example, then write your answer in the lower editor.
Use **Check Answer** to run a program or check a question. Results explain syntax,
runtime and behavioral mistakes. Programs are judged by their output (and file
contents for the file lesson), accepting different valid implementations. This
does not prove that a solution uses every technique the lesson recommends.
Predict-output questions accept one output line per line of your answer.

**Hint** advances through four reviewed levels, from concept to partial guidance.
**Show Solution** reveals the reviewed solution only when clicked; it does not
replace your answer. Previous/Next allow revisiting. Recommended Practice chooses
an attempted unfinished lesson, then the next unfinished lesson. Reset Progress
asks before clearing only Academy data.

Progress is local in academy-progress.json beside Studio preferences, separate
from projects and AI history. It stores attempts, completed lessons, current
lesson, hints, bounded answer text and the last 12 diagnostic codes per lesson.
Successful completion stays recorded even if a later practice attempt fails.
The current course indicator shows completion percentage and attempts.

## Restricted execution

Each check starts a fresh child process and temporary private folder. The actual
DeltaText parser and interpreter run with 2000 steps, 16 KiB source, 8 KiB output,
256 MiB process memory, two CPU seconds and an eight-second parent deadline
(including worker startup). The worker refuses to execute if the OS memory/CPU
guard cannot start. Windows Job Objects enforce memory/CPU; Unix uses resource
limits. Editing the answer, switching lessons or closing Academy cancels its
worker. It never terminates another application or Studio program.

Allowed exercise imports: math, random, strings, files. Source-file imports,
media/GUI modules, networking and unrestricted OS operations are unavailable.
Both normal and managed file instructions use the private file service. Only
simple filenames are allowed: no absolute paths, parent traversal or folders.
Limits are 32 files, 64 KiB each and 1 MiB total. Files disappear after checking.
Supplied test input replaces real console input. Open full graphical programs
in Studio instead; normal project capabilities remain unchanged.

Automated tests exercise all lesson examples and solutions, alternative code,
real worker execution, infinite loops, output/file restrictions, OS memory limit
enforcement, hint progression, explicit solutions, progress persistence/reset,
stale-result cancellation and opening from the Hub without constructing an editor
or AI panel. This is a constrained teaching runner, not a general host-code sandbox.

MAKE creation is lesson 24: creating versus reading, tables and new files, actual
interpreter validation, alternate CREATE answers and four progressive hints.
