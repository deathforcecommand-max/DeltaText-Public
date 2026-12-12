# Optional periods — DeltaText 0.5

You can leave off the final period when an instruction finishes on its own line.
Old programs with periods still work. Mix both styles if you like. Block endings
such as end if and end function are still required; their periods are optional.

```dt
create table named soldier
set soldier.health = 100
if soldier.health == 100
    print "Ready"
end if
```

Use a period between instructions on one line:

```dt
let health = 100. print health
```

An instruction must be complete before a newline can finish it. Parentheses and
square brackets keep expressions/lists together. A required value, operator
operand, comma-separated argument, or unfinished instruction clause can continue
on the next line. You can also put an operator at the beginning of a continuation
line. Parentheses make long calculations easiest to understand.

```dt
let total = (
    12.50 +
    2.50
)
print total
```

Decimal points, adjacent property dots (`soldier.health`), and periods/newlines
inside strings or text/end text literals keep their original meanings. Comments
and blank lines do not create empty instructions. Standard LF and Windows CRLF
line endings work. EOF finishes a complete instruction, but cannot close an
unfinished string, group, function, or other block. No period is physically
inserted into your source, and debugger locations use your original lines.

## Compatibility and potentially confusing layouts

The compiler first uses the old period-based grammar. If that accepts the whole
source, its exact tree wins, even if a newline-based reading seems possible.
Only a syntax failure enables the optional-boundary attempt. There are at most
two parsing attempts, never trial execution. Runtime errors do not trigger a
different interpretation. All existing numeric, nesting, collection, execution,
module, and export limits remain in force; a newline is not an executable step.

For example, an old function containing `return` on one line and `42.` on the
next returns 42. It is not changed to a no-value return. In new code, use
`return.` to make a no-value return explicit before a possible continuation.

For periodless branches, put `else if` on one line. An `else` on its own line
starts a fallback body; an if inside that body is nested and needs its own ending.
Old valid period-based programs with else/if split across lines keep their old
meaning. When the new layout leaves a block unclosed, Studio explains both
possibilities and does not guess an automatic repair. When mixing styles, use
an explicit period or grouping to clarify unusual layouts.

Function calls and indexes can continue onto the next line, as before. Property
dots and their names must stay adjacent. Managed writes to the alias `file`
work without periods; a filename after the keyword file can still continue on
the next line. Use an explicit period or a different handle alias if that
layout would otherwise be confusing.

## Interactive console

In the command-line console, Enter now runs a complete instruction immediately.
An unfinished expression, literal, or block still shows the continuation prompt.
Input questions, variable persistence, Ctrl+C, :abort, :reset, and :quit remain.
At a fresh prompt use:

```text
:mode legacy
:mode auto
```

Legacy mode waits for periods exactly as the previous console did. Auto mode
is the default and accepts optional periods. A complete line cannot both run
immediately and wait for a future continuation; use parentheses or leave a
trailing operator for an auto-mode continuation, or select legacy mode.
These are console controls, not new DeltaText instruction keywords.

## Studio and sharing

Run, syntax checking, live diagnostics, module/member completion, symbol scopes,
block completion, and debugger stepping use the updated compiler/boundary data.
Optional block completion follows the period style of the header you typed.
Existing snippets retain their valid period-based syntax. No theme/preferences
are reset. A missing separator between instructions on one line still receives
DT1002, with advice to add a period or move the next instruction to another line.
Safe repairs remain previewed and undoable; nothing is automatically removed.

Use the 0.5 Studio/runtime to build programs with the new syntax. Old exported
EXEs keep their embedded old runtime; rebuild them to include this update. The
version check rejects exporting with an old runtime template. Data assets still
belong beside the EXE. Try `examples/optional-terminators.dt` for a complete demo.

## Implementation and validation

The lexer retains period tokens and records compact source spans for real tokens;
it does not emit a token for every blank line. Parser boundary decisions preserve
original locations. Studio uses the same non-executing parser boundaries with a
tolerant prefix for unfinished edits, rather than splitting blindly at every dot
or newline. Imported module help still reads declarations without running code.

The regression suites cover legacy tree equality, periodless/mixed forms,
multiline clauses/literals/groups, decimals/properties, nested loops/functions,
managed files/modules, REPL modes/input, ambiguous layouts, unchanged limits,
source highlighting/repairs, editor completion, debugging, and Windows exports.
Final test counts and artifact checksums are recorded after the full build gate.

The completed release passes 179 core/game tests, 114 Studio tests with one
existing filesystem skip, all 35 review tests, all 19 shipped examples, 19
isolated and 19 native Windows Studio checks, and 17 exported-program checks.
The complete new example also runs as an EXE with no Python on PATH. Exact
checksums and build provenance are in `optional-terminators-validation.json`.

Source checkpoints: `b8b5c01` (language/console), `34fb9cd` (Studio/docs), and
`652cb94` (frozen verification). The original source fallback is tagged
`fallback-before-optional-terminators`; release binaries remain local.
