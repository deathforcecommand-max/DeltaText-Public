# Build and share a DeltaText program — Studio 0.4

Build Executable packages a program with the DeltaText interpreter into a
single Windows `.exe`. The recipient does not need Python, Studio, or a `.dt`
source file. This is a packaged interpreter, not a native-code compiler; it
preserves existing language behavior rather than promising faster execution.

## Build in Studio

1. Open your program, or choose Help → Open Example → Shareable-Program.
2. Choose File → Build Executable, the toolbar button, or Ctrl+Shift+B.
3. Choose an existing folder and an `.exe` filename, such as `My Program.exe`.
4. Wait for “Build completed successfully” in Output. The file path is shown.

The build uses the current editor snapshot, including unsaved changes. It
does not save or replace your `.dt` file. Later edits stay in the editor and
do not change the built EXE: build again to include them. Existing literal
newlines and UTF-8 contents are preserved. Syntax is checked before output is
written, and a syntax error can be navigated through the usual Problems panel.
Undefined values, types, input, and file availability may still fail at runtime.

Build does not run the program's instructions. A `write` instruction therefore
does not modify its data file while you build. Existing output files require
explicit replacement; open source files, Studio, and the runtime template are
protected from being used as build destinations.

Build runs in a separate process, so you can keep editing. Cancel Build or
Shift+F5 stops a pending build. The output is published only when it is complete;
errors before publication preserve any previous executable. If cancellation
arrives after publication, the completed executable may already exist. Temporary
`.deltatext-build-*.part` files are cleaned after success, failure, or cancellation.

## Run and share

Double-click the EXE to open its console. Output appears there, and `ask` reads
answers from that console. A new double-click console normally waits for Enter
before closing. Running from an existing terminal exits normally. You can use
`--no-pause` when launching from another tool:

```powershell
& '.\My Program.exe' --no-pause
```

For the Shareable-Program example, enter your name. It prints a greeting,
“Get a medkit,” and `20`. Copy that one EXE to another Windows computer to try
it. No build tools are needed by the recipient. This release was tested on the
current Windows computer, including isolation from the source project and a
Python installation; other machines and Windows configurations still need testing.
It does not create macOS or Linux executables or include code signing.

If your program uses data files, share those separately beside the EXE, keeping
any subfolders it expects. Relative paths start in the EXE's folder, even when
the EXE is started from another working directory. Avoid paths that only exist
on your computer. Missing parent folders are not created automatically.
Files are not automatically discovered or copied: their paths can be calculated
while a program runs, so Studio cannot reliably infer every required file.

File writes use the recipient's normal permissions. The standalone runtime has
no Studio editor tabs to protect and is not a file sandbox. Completed writes
are not undone by Ctrl+C or closing the console. Normal error codes, permanent
protection, arithmetic rules, and step limits remain in effect.

The execution step limit selected in Editor Settings is captured at build time
(default 100,000). Raise it there and rebuild for a longer program. Ctrl+C
cancels execution. Exit codes are 0 for success, 1 for program/package errors,
and 130 for cancellation. `--licenses --no-pause` prints the embedded Python and
PyInstaller and Qt notices without running the program.

## What is included

The EXE contains the runtime, your complete source snapshot, its source filename
(basename only in package metadata), the step limit, and an integrity digest.
The `.dt` file can stay on your own computer, but embedded source is inspectable;
this feature does not encrypt code or protect secrets. Literal paths or private
data written in your source remain part of that source.

Programs remain interpreted inside the executable. All implemented 0.4 language features and game2d are available. Relative .dt imports within the main program folder are recursively included without executing any instructions; nested imports and function-local imports are included. Keep modules inside that folder for portable exports; absolute imports and dependencies outside it receive a build explanation. Source runs still support absolute imports. The combined encoded source/module bundle must fit in 5 MB. Data files, images, and sounds remain separate. A module function uses its corresponding subfolder beside the EXE for relative assets. Qt is bundled, so recipients do not install it. Export sizes are larger because graphics/audio support is included. Studio debugging still works on your
source program; exported programs use ordinary console execution.

## Developer setup and tests

Prepare the environment from `studio-guide.md`. From this source checkout:

```powershell
python -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m unittest discover -s studio_tests -v
.\.venv\Scripts\python.exe build_program_runtime.py
python -m deltatext.bundler examples/shareable-program.dt "dist\Shareable Program.exe"
.\.venv\Scripts\python.exe build_studio.py --output-directory dist\studio-0.4.0
```

`build_program_runtime.py` is a developer-only prerequisite for exporting from
source. The finished Studio EXE includes this runtime, so its users do not run
that command or install PyInstaller. A full Studio build prepares and verifies
the runtime automatically. Rebuilding the runtime requires pinned PyInstaller
6.22.3 and Python from `studio-requirements.txt`; a mismatched or damaged template
fails with a build explanation instead of creating an unverified output.

The release builder uses PyInstaller's own archive reader to locate two fixed,
uncompressed data slots. Export copies the verified template, fills those slots,
and atomically publishes the copy. Studio never modifies its original runtime
template or rewrites archive indexes. The packaged runtime validates source
length, version, limit, and digest before executing. This detects accidental
corruption; it is not a signature or an authenticity guarantee.

The underlying [PyInstaller runtime documentation](https://pyinstaller.org/en/stable/runtime-information.html)
distinguishes extracted bundle data from the executable's location. DeltaText
uses extracted data for its embedded program and the executable's folder for
user data paths. No online service participates in the build.

## Git fallback

The original pre-build-feature save is `454d463`, tagged
`fallback-before-build-executable`. The new work has additional stage commits.
Save current changes before inspecting that version on a new branch:

```powershell
git switch -c inspect-before-build fallback-before-build-executable
```

Return to the current development branch with `git switch codex/intelligent-studio`
after saving any inspection edits. Git restores source, tests, and guides;
ignored build artifacts are separate. The older executable remains in
`dist/studio-0.2.1` when using this workspace. Rebuilding an older source revision
is another way to recover its application. No remote or online publishing is used.
