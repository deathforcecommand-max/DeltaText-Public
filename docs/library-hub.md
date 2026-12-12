# Library Hub — Studio 0.6

Studio 0.6 starts at the Library Hub. The DeltaText language remains 0.5: this
update does not change how your programs are written or run.

## Open and create work

Double-click **dist/DeltaText Studio.exe**. The hub uses your existing theme and
editor settings. Choose **General** for all implemented features, or search for
a more focused environment. **Open Editor** starts an unsaved workspace using
that environment. **New Project** lets you choose a folder and a starter program.
Browse can create a folder; use an empty one to keep projects easy to recognize.

Studio creates `main.dt` and `deltatext-project.json`. It refuses to replace an
existing `main.dt` or project configuration. Run the starter with **F5** in the
existing editor. Core features, debugging, executable building, diagnostics,
syntax colors, file protection and resource limits continue to work.

**Open Project** opens a folder. Configured projects restore their environment,
optional libraries and entry file. Old folders with no configuration use General
and are not automatically changed. **Open File** opens an existing `.dt` file in
General. Recent projects and files are saved locally; double-click one to reopen
it. A moved or missing path produces an explanation; Studio does not delete it.

The **Home / Library Hub** toolbar button and File menu command return here.
Before returning or changing projects, Studio offers Save, Discard and Cancel
for changed tabs. Cancel leaves all tabs available. If a program or build is
running, Studio separately asks whether to stop it. Saying No keeps it running.
Stopping cannot undo file writes that the program already completed.

## DeltaText development statuses

These are DeltaText's own definitions. ALPHA deliberately describes a more
established library than BETA.

| Status | Color | Meaning |
| --- | --- | --- |
| IN DEVELOPMENT | Gray | Planned, incomplete, or unavailable for normal use. Information is viewable; project creation and opening that environment are disabled. |
| BETA | Yellow | Newly implemented. Basic functionality works and is still undergoing development and testing. |
| ALPHA | Green | Substantially developed. Core functionality is established and sufficiently tested for normal use. |

The initial classifications come from the implementation and existing automated
tests, not from the presence of documentation or a planned name.

| Environment | Initial status | Why |
| --- | --- | --- |
| General | ALPHA | Existing editor and core language. Includes all available libraries; each included library keeps its own status. |
| Core | ALPHA | Variables, text, arithmetic, conditions, loops, functions, collections, file instructions, input and errors have language and regression coverage. |
| Mathematics | ALPHA | Existing tested `math` module. |
| Random | ALPHA | Existing tested `random` module with reproducible seeds. |
| Time | ALPHA | Existing tested `time` module. It measures elapsed time, not calendar dates. |
| Strings | ALPHA | Existing tested `strings` module, discovered in addition to the requested categories. |
| File Management | ALPHA | Existing tested `files` module and managed file blocks. |
| Game Development | BETA | Existing newer `game2d` foundation with real rendering, input, entity, collision, timer, resource and native tests. |
| Graphics | BETA | A focused entry using existing `game2d` graphics; shares the same runtime. |
| Audio | BETA | A focused entry using existing `game2d` sound/music and `files`; shares the same runtime. |
| Input | ALPHA | Existing core console input and conversions. There is no separate input module to import. |
| Debugging | ALPHA | Existing Studio breakpoints, steps, variables and call stack. There is no separate debugging module. |
| GUI / UI | IN DEVELOPMENT | No DeltaText UI toolkit exists; Studio's own UI is not a language library. |
| Application Development | IN DEVELOPMENT | No dedicated application framework exists. General already supports console programs. |
| Animation | IN DEVELOPMENT | No dedicated animation library exists. Basic sprite rotation remains in game2d. |
| Physics | IN DEVELOPMENT | No physics engine exists. Simple collision checks remain in game2d. |
| Networking | IN DEVELOPMENT | No usable networking API exists. |
| Database | IN DEVELOPMENT | No database API exists. The existing text-file database example is not a SQL module. |
| System | IN DEVELOPMENT | No dedicated system API exists. Python/OS execution is not exposed. |
| Security | IN DEVELOPMENT | No dedicated security library exists. Existing language safety limits remain active. |

## Project libraries and suggestions

Use **File → Project Libraries** in the editor to add or remove optional
implemented libraries. Core and required dependencies stay enabled. General
automatically includes every available registered library; choose Core when
you want to build a smaller selection yourself. Accepting this dialog saves
the local configuration, including for a previously unconfigured folder.

Try a Mathematics project and type `import `: suggestions focus on `math`.
Add Strings and the list includes `strings` too. After an explicit import,
typing `math.` or `strings.` shows its supported members and explanations.
General offers all six implemented runtime modules. Unimplemented module names
are never offered as functional imports. Help menus focus guides and examples
on the selected environment and its dependencies.

These choices focus editor assistance and project templates. They are not a
security sandbox and do not prohibit existing explicit imports in your source.
An explicitly imported library still has member completion even if it was not
selected in project settings. Core syntax and built-ins remain available in
every functional environment. Some guides cover several libraries in one file.

## Local project format

Example `deltatext-project.json`:

```json
{
  "format": 1,
  "environment": "math",
  "enabled_libraries": ["strings"],
  "entry": "main.dt"
}
```

Paths in `entry` must name a `.dt` file inside the project. Required dependencies
are resolved automatically rather than copied into every configuration. Unknown,
unavailable and circular dependencies produce clear errors before a project is
opened. Unsupported formats, invalid types, oversized files and paths escaping
the project are rejected. Saving uses atomic replacement; a failed save keeps
the previous configuration. No Python code, commands or factory paths are loaded
from project JSON.

The recent list lives in `hub-state.json` next to your existing preferences in
Studio's local application settings folder. It keeps at most 12 paths and does
not store source code. A damaged recent list does not reset editor preferences.
Custom colors and hidden explorer files use the existing settings system.

## Architecture and future libraries

`deltatext/catalog.py` is the lightweight registry. It owns library identities,
descriptions, custom statuses, versions, availability, supported instruction
documentation, dependencies, guide/example paths, templates and tool metadata.
Studio hub, project validation, module import completion and Help menus use it.
The existing language runtimes re-export their documentation for compatibility.

General resolves every available registry entry at use time. To add a real
library, implement and test its runtime, then register one `Library` entry with
its factory and documentation in the catalog. Runtime members, hub metadata and
import suggestions no longer need separate registration lists. Functional
runtime entries require supported members and a factory; duplicate IDs and
module names are rejected. Registering something as available is a trusted
developer action and still requires actual tests and release review.

Runtime factories load only when a DeltaText program imports the library.
Packaging automatically includes registered factory modules. Displaying the
hub does not instantiate the editor or import library runtimes, Qt Multimedia,
or AI models. Graphics and Audio point to game2d rather than duplicating it.
The existing game2d runtime remains responsible for its own lazy resource setup.

`projects.py` handles project manifests and recent paths. `hub.py` handles the
startup UI, project creation, library selection and navigation into the existing
`StudioWindow`. The editor retains its original execution/debug/build paths.
There are no new third-party dependencies, network services or AI backend.
The existing local AI repair from the coordinated 0.5 update is included: the
streaming, diagnostic explanations and explicit source-context controls remain.
only when the user opens its tab or explicitly requests it, as before.

For future AI integration, `StudioWindow.assistant_context` and the
`environment_changed` signal expose environment, effective library IDs and
runtime module names. A future conversation owner can register a navigation
guard to cancel Home or project changes before any work is stopped. The existing
assistant now receives environment/library metadata without automatically
attaching editor source. Returning Home keeps the panel and conversation; a
running AI request requires an explicit Stop approval. If either the AI prompt
or program-stop prompt is declined, neither request is stopped.

## Test this update

1. Launch the main EXE. Verify General is selected, then search for Mathematics.
2. Create a project in a new folder. Run its starter: it prints `9`.
3. Type `import ` and check that Mathematics suggestions include `math`.
4. Add Strings through File → Project Libraries; verify its import appears.
5. Change a program, press Home, and try Cancel before testing Save or Discard.
6. Open Project and reopen the same folder. Check the environment and starter.
7. Search for Artificial Intelligence: information is visible, creation disabled.
8. Open an old `.dt` file and run it; periods and optional periods still work.

Automated coverage includes registry metadata/lazy loading, custom statuses,
dependency resolution and new-library discovery, template parsing and execution,
project/recent-list persistence and failure cases, specialization and completion,
existing-file compatibility, Home, Save/Discard/Cancel, running-work protection,
and a source/frozen startup-to-editor smoke check. Full release results and the
changed-file list are recorded below after validation.

## Remaining limits and recommended next steps

This update adds organization and entry points, not the planned libraries.
Projects use one folder and one optional entry file; there is no package manager,
per-library version installer, remote project sync or automatic asset downloader.
The Audio starter expects a compatible PCM WAV named `sound.wav`; without it,
the starter explains what to supply. Game and Graphics starters open a window
until closed or stopped. The hub does not scan disk to find arbitrary projects.

Future libraries should add actual runtime behavior, tests and examples before
their status becomes BETA. Future AI integration should consume the provided
context and navigation guards without loading models at startup. Add explicit
compatibility/version negotiation only when multiple installed library versions
exist; do not advertise an installer or dependency download that does not exist.

## Release validation and changed files — December 6, 2026

Before edits, the original suites ran: 179 core/game tests passed, 114 Studio
tests passed with one filesystem-permission skip, and 35 review tests passed.
Git checkpoint `d6d20ea` and tag `fallback-before-library-hub` preserve that point.
Checkpoint `0ad030f` saves the implemented hub and coordinated AI integration.

The release suites contain **391 tests**: 201 language/registry/AI tests, 155
Studio tests, and 35 review tests. They pass on the prepared Windows environment,
including its real Qt rendering/audio checks. The filesystem test also passes
when run with the release permissions. The core suite also works without Qt:
193 pass and eight optional Qt/game tests are skipped in that environment.
Temporary localhost test servers verify AI streaming and cancellation without

The Windows package is checked in isolation with Python removed from PATH:
**21 Studio checks** cover hub startup/selection/project reopening, documentation,
AI initialization and streaming, editor assistance, interpreter/input, files,
source imports, game2d, Stop, diagnostics, optional periods, debugger and export.
**17 exported-program checks** verify the packaged runtime. The bundled source
verification compares all 46 bundled DeltaText, Studio and AI Python modules
to current source, including the final project-context fix. Release reports
and checksums are saved beside the release in `dist/studio-0.6.0` and the main
executable in `dist`.

The visual review caught toolbar overflow hiding the restored AI shortcut; its
action now appears near the beginning of the toolbar. The new Home controls use
green selection colors. Another regression check ensures large optional source
attachments cannot push the small project-environment context out of the AI
prompt. The Windows recent-path test compares paths without assuming the OS
will preserve capitalization. Navigation tests verify that Cancel on a later tab
does not discard tabs previously marked Discard in the same navigation attempt.

New files:

- `deltatext/catalog.py`: shared library and instruction metadata, resolution and lazy factories.
- `deltatext_studio/projects.py`: atomic local manifests and recent paths.
- `deltatext_studio/hub.py`: startup UI, creation and optional-library dialogs.
- `deltatext_studio/hub_smoke.py`: source/frozen startup-to-editor checks.
- `tests/test_catalog.py`, `studio_tests/test_hub.py`: registry/project/hub regressions.
- `docs/library-hub.md`: guide, implementation decisions and this report.
  `tests/test_ai.py`, `studio_tests/test_ai.py`, `docs/deltatext-ai.md`.

Modified files:

- `deltatext/stdlib/libraries.py`, `game2d.py`: re-export catalog docs; dispatch registered factories without changing existing runtime APIs.
- `deltatext_studio/intelligence.py`, `editor.py`: use the catalog and selected-library import suggestions.
- `deltatext_studio/dialogs.py`: registry-backed local guide list.
- `deltatext_studio/window.py`: existing editor integration, Home, environment context, library settings and transactional navigation protection; preserve AI.
- `deltatext_studio/app.py`: normal lazy hub startup and CLI `.dt` compatibility.
- `deltatext_studio/__init__.py`: Studio version 0.6.0; language remains 0.5.0.
- `deltatext_studio/smoke.py`, `verify_studio_exe.py`: preserve AI checks and verify the new hub route.
- `build_studio.py`, `build_program_runtime.py`: collect registered factories and preserve the AI evaluation asset.
- `pyproject.toml`: preserve the AI package and its evaluation data in source installations.
- `README.md`, `docs/studio-guide.md`, `docs/studio-validation.md`: opening/navigating the new hub and recording current release validation.

No lexer, parser, language grammar, debugger implementation, resource limits,
or executable export format was changed. Generated EXEs, test logs and private
preferences remain ignored by Git. Nothing is published online.

The final package also passed all **21 checks using the native Windows UI**.
Both the hub and editor were visually inspected, including the restored AI
toolbar entry and tab. The installed main EXE matches the verified versioned
build. The previous AI-enabled 0.5 executable is preserved as
`dist/Fallback DeltaText.exe files/DeltaText Studio-before-0.6.exe`; the repaired
`dist/studio-0.5.0/DeltaText Studio.exe` is also unchanged. Save any current work
and reopen the main `dist/DeltaText Studio.exe` to see the new startup screen.

Final executable SHA-256:

```text
7a601c4096841a7f14a097f7c35d67de36e8e3ee8be94825acb2235f53c39d8e
```
