# Opening existing files and Notepad

OPEN is restored alongside MAKE and answer choices in DeltaText Studio 0.8.2.
`open file "notes.txt"` opens an existing file in its Windows default application.
It does not create, read, or overwrite that file. Paths may be text expressions,
variables, relative paths beside your program, or absolute paths. Missing files,
folders, unavailable platforms and failed associations produce catchable file errors.
`with open` still opens a managed UTF-8 file handle and always closes it afterward.
MAKE and CREATE keep their existing meanings.

Run this manually in the regular Studio editor to open only Notepad:

```text
if true
end if

then do
    open file "C:/Windows/System32/notepad.exe"
end then do
```

The empty IF saves a successful condition, which THEN DO needs. No printing,
file creation or file modification is performed by this program. This path is
verified on this Windows installation; use the correct path on another machine.
Run once to request one launch. Windows Notepad controls whether it uses a new
window or an existing process. The example is also in examples/make/Open Notepad.dt.

Studio's source-file overwrite protection still blocks writes but permits OPEN.
Academy exercises retain their resource restrictions and cannot launch external
applications. Use the regular editor for this example. Checking or building a
program never launches the application; only running OPEN does.
