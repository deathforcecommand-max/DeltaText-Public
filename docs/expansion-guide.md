# DeltaText 0.4 — functions, data, and libraries

All earlier DeltaText syntax still works. As of 0.5, instructions and block headers may end at a suitable newline without a period. Periods remain valid; use them between instructions on one line. See the optional-periods guide for continuation rules. The new words are contextual: an older variable named
`input` or `function` remains legal. Names and library member names are case
sensitive; instruction keywords are case insensitive.

## Input and conversion

`input()` returns text, including an empty answer. `input(prompt)` displays a
text prompt. In Studio, type the answer in Output's input box and press Enter.
The program waits in its separate worker; Studio remains responsive. Stop
cancels a waiting program. The original `ask` instruction remains available.

```dt
let name = input("Your name: ").
plet age = integer(input("Age: ")).
let price = decimal("12.50").
print name, age, price.
```

`integer(value)` accepts a whole number or signed whole-number text, such as
`"-12"`; it refuses `"2.5"` and `2.5` rather than silently discarding a fraction.
`decimal(value)` accepts numeric text such as `"12.5"` or a number. Neither
conversion accepts Booleans, empty text, or exponent notation. Bad conversions
report DT2010. `string(value)` returns the value's displayed text. Input in
loops, conditions, and functions uses the same mechanism. A permanent
destination is checked before a replacement input prompt is displayed.

## Mathematics and loops

| English | Symbol | Meaning |
| --- | --- | --- |
| `plus` | `+` | Addition |
| `minus` | `-` | Subtraction or unary sign |
| `multiply` | `*` | Multiplication |
| `divide` | `/` | Decimal division |
| `modulo` | `%` | Remainder, with the divisor's sign |
| `power` | `**` | Whole-number exponent |
| `is greater than`, `is less than` | `>`, `<` | Numeric ordering |
| `is greater than or equal to`, `is less than or equal to` | `>=`, `<=` | Inclusive ordering |

Precedence is calls/indexes/properties and parentheses, power, unary numeric
signs, multiply/divide/modulo, plus/minus, comparison, not, and, or. Power
associates right to left; the other arithmetic levels associate left to right.
`-2**2` is -4, `(minus 2)**2` is 4, and `2**3**2` is 512. Exponents must be
integers between -1000 and 1000, and existing numeric result limits still apply.
Division or modulo by zero is an error. Use `join()` for text concatenation.
`=` separates a declaration name and value, and means equality inside an
expression. `is`, `equals`, `==`, `is not`, and `!=` retain their meanings.

```dt
let total = 0.
for each number in range(1, 6).
    if number is 2. continue. end if.
    if number > 4. break. end if.
    set total = total + number.
end for.
print total.
```

`range(stop)`, `range(start, stop)`, and `range(start, stop, step)` create
integer lists. Stop is excluded; a negative step counts down; zero step is an
error. `for each` visits list items, table property names, or text characters.
It snapshots the iteration order, so changes to a collection do not change the
current traversal. The loop variable is mutable and remains visible afterward
if an iteration ran. `break` leaves the nearest loop; `continue` starts its next
iteration. Both also work in existing repeat/while loops. A function cannot
break a caller's loop. Studio Stop remains available for infinite loops.

## Functions and scope

```dt
function damage(health, amount).
    import math.
    return math.max(0, health - amount).
end function.
print damage(100, 25).
```

Parameters are positional and local to each call. New names created inside a
function are local. Reading an outer name is allowed; `set`/`let` updates an
existing outer mutable name, preserving the original scope lookup behavior.
Parameters shadow outer names of the same spelling. Permanent outer names
remain protected. Conditions and loops do not add scopes. Functions capture
their defining scope, including module scope. A function definition creates a
permanent name; define it once before calling it. Calls require exactly one
argument per parameter, with at most 64 parameters and 64 active function calls.

`return expression.` finishes the current function immediately, including from
a nested loop or managed file block. `return.` and falling off the end return
`null`. Null means no value; it differs from false, zero, and empty text.
For a call whose result you do not need, use `call greet(name).`. A misspelled
bare instruction still receives an unknown-instruction diagnostic. Functions
must exist before the call executes. Default/keyword arguments are not supported.

## Lists and tables

```dt
create table named soldier.
set soldier.name = "Marcus".
set soldier.health = 100.
set soldier.inventory = ["radio", "medkit"].
set soldier.stats = table().
set soldier.stats.speed = 200.
call push(soldier.inventory, "ammo").
print soldier.inventory[0], soldier.stats.speed.
for each property in soldier.
    print property, soldier[property].
end for.
```

Indexes start at **zero**. Negative indexes are rejected. Text can be indexed
but cannot be modified. Lists and tables can contain numbers, text, Booleans,
null, other collections, and functions. Table keys must be text. Dot notation
requires adjacent dots: `soldier.health`. Use `soldier["health"]` for calculated
keys and `soldier["print"]` for a key that is also an established instruction
word. This keeps instruction periods unambiguous in older programs.

Assigning a collection shares that collection; it does not copy it. Passing it
to a function also shares it. Equality of collections compares their identity:
two separately created `[1]` lists are different. A permanent declaration freezes
the entire reachable collection graph, including through old aliases. This
prevents changing a permanent collection indirectly. Cyclic structures are
allowed; printing and debugger displays stop at safe depth/item limits.

| Built-in function | Result or effect |
| --- | --- |
| `list(values...)`, `[values...]` | A new list, including an empty list |
| `table()` | A new empty table; `create table named name.` is its English form |
| `length(value)` | Text characters, list items, or table properties |
| `push(items, value)` | Append a value; return null |
| `remove(items, index)` | Remove and return a list item; following indexes shift |
| `remove(record, key)` | Remove and return a table property |
| `keys(record)`, `values(record)` | New lists in property insertion order |
| `contains(container, value)` | Membership in a list, a text substring, or a table key |
| `split(text[, separator])` | Text list; omitted separator splits whitespace |
| `join(separator, items)` | Join a list of text; no automatic conversion |
| `replace(text, old, new)` | Replace all occurrences |
| `upper(text)`, `lower(text)` | Unicode case conversion |

Collections are limited to 100,000 items. Built-in text results are limited to
5 MB of characters. A list constructor call has at most 256 arguments; larger
lists can be built using loops. Display shows at most 100 collection entries
per level and 20 levels, with a shared budget of 512 displayed values and
256 characters per nested text value. This also bounds repeated shared aliases.
The program step limit and Python garbage collector
remain in use; this is not a hard operating-system memory sandbox.

## Managed files

```dt
with open "example-data.txt" for writing as file.
    write "First line\nSecond line" to file.
end with.
with open "example-data.txt" for reading as file.
    read line from file, store in first.
    read from file, store in rest.
    print first, rest.
end with.
```

| Mode | Alias | Behavior |
| --- | --- | --- |
| `reading` | `"r"` or `r` | Existing file, read only |
| `writing` | `"w"` or `w` | **Replace existing contents** or create a file |
| `appending` | `"a"` or `a` | Add at the end or create a file |
| `creating` | `"x"` or `x` | Create; refuse to replace an existing file |

The alias can be `file` or another name. `read from alias, store in contents.`
reads the remaining contents; `read line from alias, store in row.` reads one
line, retaining its line ending. End of file returns empty text. `write text
... end text to alias.` writes exact text; `append` seeks to the end. No
separator or newline is added automatically. Operations must be inside a
matching open block. A handle remains visible after the block but is closed;
using it reports a closed-file error. Closing also happens on return, break,
continue, and errors. Stop kills the worker; the OS closes its handles.

Paths use UTF-8 text, allow relative and Windows absolute paths, and follow
normal OS permissions. Double backslashes in quoted Windows paths, or use the
original English text literal. Parent folders must already exist. Studio's
source protection also covers managed writes, library writes, and imported
source files. Writing mode truncates when opened; completed writes are not
undone by an error. The original create/read/write/append file commands remain
supported. Save valuable data before experimenting with replacement writes.

## Recoverable errors

```dt
try.
    let number = integer(input("Whole number: ")).
    print number * 2.
catch problem.
    print problem.code, problem.message.
end try.
```

The catch value is a frozen table with `code`, `title`, `message`, `line`,
`column`, and `file`. Catch handles runtime language errors, including nested
function and file errors. It does not roll back earlier changes. Parsing still
checks the whole source before execution, so catch cannot repair invalid syntax.
Execution/call/collection limits (DT4001), Studio Stop, and Ctrl+C cannot be
bypassed by catch. Error locations in imported files refer to those files;
Studio opens a diagnostic snapshot rather than marking the main program's line.

## Imports and module locations

```dt
import math as numbers.
import random.
call random.seed(42).
print numbers.sqrt(81), random.integer(1, 6).
```

`import "support/health.dt" as health_tools.` loads a user module. Without an
alias, its filename stem is the module name; filenames such as `my-tools.dt`
need `as tools`. Its top-level names become exports, accessed with a dot.
Modules have their own scope. Relative imports start beside the importing file;
module functions keep that module's directory for their own relative data files.
At most 128 modules are loaded per interpreter. Imports are cached by resolved
path; repeated imports do not rerun top-level code. Circular imports report
DT2203. Naming conflicts are errors. Selective imports are not implemented.

Only the six libraries below and explicit `.dt` files are importable. DeltaText
never gives source code Python imports, `eval`, `exec`, or Python attributes.
Studio member completion reads user-module declarations without executing them.
Help's Modules example uses its bundled support file; if you Save As elsewhere,
copy the support folder beside your own file. Build embeds relative `.dt`
dependencies inside the EXE; see the build/share guide for portable-path rules.

| Module | Every available member |
| --- | --- |
| `math` | `abs(n)`, `min(numbers...)`, `max(numbers...)`, `round(n[, places])` (half even), `sqrt(n)` (nonnegative), `sin(n)`, `cos(n)`, `tan(n)` (radians), constants `pi`, `e` |
| `random` | `seed(integer)`, `integer(low, high)` (both inclusive), `number()` (0 inclusive to 1 exclusive), `choice(nonempty_list)` |
| `time` | `now()` (monotonic seconds, not a calendar date), `sleep(seconds)` (0 to 10 per call) |
| `strings` | `length`, `split`, `join`, `replace`, `upper`, `lower`, `contains` with the same arguments as the built-ins |
| `files` | `exists(path)`, `read_text(path)`, `read_lines(path)` (retains line endings), `write_text(path, contents)`, `append_text(path, contents)` |
| `game2d` | Real windows, graphics, entities, events, input, timers, collisions, and audio; see the 2D game guide |

Math uses the interpreter's own decimal context. Trigonometry and `pi`/`e` have
ordinary floating-point precision. Seeded random generators reproduce sequences
within the same release; this is not a cryptographic random generator.

## Studio and examples

Use Ctrl+Space for completion, including `math.` members and known properties
declared with `set soldier.health`. Hover shows explanations. Function argument
hints appear in the status bar as you type a call. Optional block completion
also supports function/for/with/try; try includes a catch clause. The existing
parentheses setting now also controls square-bracket pairing. All D.F.U colors
and previous settings are preserved. Live analysis does not run code. Ambiguous
repairs remain recommendations; unambiguous syntax repairs have an undoable
preview. Debug stepping enters function bodies and shows parameters, locals,
enclosing values, and a call stack. Imported-file stops show their filename in
the debugger; source navigation does not incorrectly jump in the main editor.

Try calculator, functions-and-health, inventory, managed-files, dfu-database,
modules, movement-2d, collision-2d, and dfu-2d-game in Help → Open Example.
The database is a small text-record example; no SQL service is included.
