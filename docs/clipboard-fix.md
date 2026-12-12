# Copying text — Studio 0.6.1

Select text with the mouse and press **Ctrl+C**. Click where you want to paste
it (inside Studio or in another application) and press **Ctrl+V**.
**Ctrl+A** selects all text in the text box you are using.

You can also use the Edit menu or the normal right-click menu in a text box.
For copying everything without selecting first:

- **Edit → Copy All Code** copies the current code tab.
- **Copy Output** copies all text currently shown in Output.
- **Copy Details** copies the displayed problem explanation and corrections.
- **Copy Conversation** copies the AI conversation currently displayed.

Copying does not change your source, run a program, or send anything online.
Empty copy buttons leave the clipboard unchanged. Read-only output and error
views cannot cut, paste, or undo changes in your source editor.

The bug was in Studio's window-wide Edit shortcuts: they always called the code
editor even when another text box had focus. Copy, Select All, Cut, Paste, Undo
and Redo now follow the text control you are actually using. Opening the Edit
menu remembers the text control you were using. Other controls do not fall back
to a stale selection in the source editor. Native copy handling in documentation
and read-only repair dialogs is preserved.

Changed files: `deltatext_studio/editing.py` (shared text actions), `window.py`
(focused editing, Copy All Code and Copy Output), `problems.py` (Copy Details),
`smoke.py`, `verify_studio_exe.py` and `studio_tests/test_clipboard.py`.
The central catalog and Studio guide link to these copying instructions.
No interpreter, grammar, runtime, project settings or AI backend was changed.

The regression suite covers code, Unicode and multiple lines; selected output,
AI responses and explanations; whole-panel buttons; empty selections; Edit menu
focus; read-only controls; source undo/redo; AI message pasting; non-text focus;
and copying from a repair preview. The packaged application additionally checks
all three panel-copy buttons. Before the fix, six of the initial nine clipboard
tests failed. Local fallback checkpoint: `fallback-before-copy-fix`.

Validation: all 407 automated tests pass (201 core/registry/AI, 171 Studio,
35 review). All 16 clipboard tests also pass on the actual Windows desktop,
and a separate Windows process can read the copied Unicode/multiline output.
The test restores the original clipboard afterward. Packaged release checks
include the clipboard buttons alongside the preserved hub, AI, debugger and
executable builder.
An additional exit-process regression prevents a Qt headless-test cleanup crash;
normal Windows copying uses the native clipboard rather than that test platform.

The final EXE passed all 22 isolated checks and all 22 native Windows checks;
the program runtime passed 17 exported-program checks. All 47 bundled Python
modules match the final source. The repaired EXE is installed at
`dist/DeltaText Studio.exe`. Its predecessor is preserved at
`dist/Fallback DeltaText.exe files/DeltaText Studio-before-0.6.1.exe`.
Release checkpoint: `studio-0.6.1-copy-fix`.

SHA-256: `b57cbe4970537ca93a621c0bffb0becc08f6a1f99abb0fa230cfd067efdcdd89`.
