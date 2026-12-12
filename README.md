# DeltaText 0.8.2

DeltaText is an English-first programming language with a Windows desktop editor.
This public edition includes the interpreter and DeltaText Studio. DeltaText AI
is not included in this release.

```dt
make table named soldier
set soldier.health = 100
if soldier.health is 100
    print "Ready!"
end if
```

## Download and run

Download the portable Windows x64 application from
[Releases](https://github.com/deathforcecommand-max/DeltaText-Public/releases).
Extract the ZIP into a folder you own, then open **DeltaText Studio.exe**.
The portable application includes its runtime; Python is not required.
Keep your own `.dt` programs in a separate project folder when updating.
The desktop build is tested on Windows; macOS, Linux desktop builds and iPhone
support have not been verified.

[Official website](https://deathforcecommand-max.github.io/deltatext-website/)
provides documentation, examples and download links.

## Language and editor

- Mutable `let`/`set`, permanent `plet`/`pset`, numbers, text, lists and tables.
- Optional statement periods, nested IF/WHEN, loops, functions and source modules.
- Comparisons, `and`/`or`, alternative equality values, GLOBAL/LOCAL, WAS, THEN and CHECK.
- UTF-8 file operations, managed files, and Windows `open file`.
- Math, strings, random and time; Graphics, Game, Audio, GUI and Animation libraries.
- Studio editing, completion, syntax colors, diagnostics, previewed repairs,
  debugging, Academy lessons and standalone executable exports.

New development libraries retain their existing BETA statuses.
Read [the specification](docs/specification.md),
[the beginner guide](docs/beginners-guide.md),
[MAKE](docs/make-guide.md), [OPEN](docs/open-files.md), and
[answer choices](docs/condition-choices.md). Examples are in `examples/`.

## Run from source

The core interpreter requires Python 3.11 or newer:

```text
python -m deltatext examples/hello.dt
```

For Studio, install the pinned desktop dependencies in a virtual environment:

```text
python -m venv .venv
.venv\Scripts\python -m pip install -r studio-requirements.txt
.venv\Scripts\python -m deltatext_studio
```

The Windows release is built and verified using Python 3.15. Build it with
`python build_studio.py` after installing the desktop requirements.

## Tests

```text
python -m unittest discover -s tests -q
python -m unittest discover -s studio_tests -q
python -m unittest discover -s review_tests -q
```

Tests use isolated temporary files. Builds, private settings, model files,
credentials, local reports and personal programs are excluded from this repository.
Report reproducible problems through [GitHub Issues](https://github.com/deathforcecommand-max/DeltaText-Public/issues).
