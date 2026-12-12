# DeltaText 0.8.1 language specification

This document describes implemented behavior. It is the normative reference for
this release. The roadmap lists features outside this version.

## Source and tokens

Source files are UTF-8, optionally with a byte-order mark when loaded by the CLI.
The conventional extension is `.dt`. LF and CRLF line endings are supported.
Locations use one-based lines and columns; columns count Unicode characters,
not display cells. A tab occupies one column for error reporting.

Outside text literals, spaces separate tokens. A period explicitly ends an instruction, block header, or block ending. In the optional-period form, LF/CRLF newlines and EOF can end complete instructions. Newlines inside groups, required clauses, and continued expressions do not terminate them. A successfully parsed legacy program always keeps its original tree. See `optional-terminators.md` for the normative boundary rules. The EBNF below shows the explicit-period form; its terminators also accept these implicit boundaries. Commas separate printed expressions and the destination
clause of `ask` and `read`. Empty instructions are invalid.

Keywords are ASCII English words matched without regard to case. A name matches
`[A-Za-z_][A-Za-z0-9_]*`, is case-sensitive, and must not be a reserved word in
any capitalization. Names cannot contain spaces or punctuation. A maximal
matching word is one token: `health1` is a name, not `health` followed by `1`.

Numeric literals match `[0-9]+(?:\.[0-9]+)?`. A decimal point belongs to a number
only if digits follow it immediately. Thus `12.50.` is a decimal followed by an
instruction terminator, and `12.` is an integer followed by a terminator. Forms
such as `.5`, `1e3`, and `1_000` are not supported. Negative values use the unary
word `minus` or symbol `-`. Numeric tokens may contain at most 256 characters, including a
decimal point.

`=`, `==`, `!=`, `>`, `<`, `>=`, `<=`, `+`, `-`, `*`, `/`, `%`, and `**` are symbolic operators. Square brackets delimit lists/indexes. Adjacent dots access named properties. Parentheses group expressions and
may enclose the whole argument list of `print`. Double quotes delimit text.
Other punctuation is invalid outside a text literal. `#!` starts a comment anywhere outside a literal and
continues to the next LF or end of source. A comment cannot supply missing
punctuation.

## Text literals

The lexer treats a standalone word `text` as an opening delimiter, except immediately after a property dot (as in `game2d.text`). It then
scans raw content, including punctuation, newlines, comments, and keywords.
The case-insensitive sequence `end` followed by whitespace and `text` closes
the literal. These words must have ASCII identifier boundaries; `weekend text`
does not close a literal.

Inside a literal, a standalone `end` followed by whitespace and `end` is an
escape. It emits the second word `end` as literal content, preserving its case,
and scanning resumes after that word. Consequently `end end text` emits the
literal words `end text`. Escapes consume their internal whitespace. For an
exact literal pair of `end` words, escape each of them. Other content remains
unchanged. Backslashes have no escape meaning.

After escape processing, remove one leading whitespace character and one
trailing whitespace character, when present. A CRLF pair counts as one
character for this framing rule. Remaining whitespace is content. This gives:

| Source literal | Value |
| --- | --- |
| `text Hello end text` | `Hello` |
| `text end text` | Empty text |
| `text  Hello  end text` | One space, `Hello`, one space |
| `text end end text end text` | `end text` |
| `text the end end end text` | `the end` |

The lexer produces a single TEXT token for an entire literal, located at its
opening `text`. A missing closer is an error, not implicit end-of-file text.

Double-quoted strings are an optional alternative and produce the same TEXT
token. They preserve all content whitespace without the English framing rule.
Periods, commas, keywords, and `#!` inside quotes remain content. Supported
escapes are `\"` (quote), `\\` (backslash), `\n` (LF), `\r` (CR), and `\t` (tab).
Other backslash escapes are errors. Actual newlines are also allowed inside
quotes. An escaped quote does not close a string. A missing quote is incomplete
syntax. For a quoted Windows path, double its backslashes, for example
`"C:\\Data\\notes.txt"`; the original `text C:\Data\notes.txt end text` keeps
backslashes literally. These two literal styles may be mixed freely.

## Formal grammar

The following EBNF describes tokens after comment removal and text tokenization.
Quoted words denote case-insensitive keyword tokens. Uppercase terminals are
lexer tokens. Braces mean repetition, brackets mean an optional part, and a
vertical bar means alternatives. They are grammar notation, not source syntax.

```ebnf
program        = { statement }, EOF ;
block          = { statement } ;
statement      = print | assignment | ask | conditional | repeat | while | file
               | function | flow | foreach | attempt | managed | import | call | table | continuation | check ;

print          = "print", ( arguments | "(", arguments, ")" ), "." ;
arguments      = expression, { ",", expression } ;
assignment     = [ "global" | "local" ], ("set" | "let" | "pset" | "plet"), NAME, ("to" | "="), expression, "." ;
ask            = "ask", expression, ",", "store", "in", NAME, "." ;
conditional    = IF_OR_WHEN, condition, ".", block,
                 { "else", IF_OR_WHEN, condition, ".", block },
                 [ "else", ".", block ], "end", IF_OR_WHEN, "." ;
IF_OR_WHEN     = "if" | "when" ;
repeat         = "repeat", expression, "times", ".", block, "end", "repeat", "." ;
while          = "while", condition, ".", block, "end", "while", "." ;
file           = "create", "file", expression, "."
               | ("write" | "append"), expression, "to", "file", expression, "."
               | "read", "file", expression, ",", "store", "in", NAME, "." ;

expression     = conjunction, { "or", conjunction } ;
conjunction    = negation, { "and", negation } ;
negation       = { "not" }, comparison ;
comparison     = sum, [ comparison_op, sum | "was", [ "not" ], ACTION ] ;
ACTION         = "printed" | "changed" | "called" | "created"
               | "played" | "paused" | "stopped" | "completed" | "started" ;
condition      = expression, [ "then" ] ;
continuation   = "then", "if", condition, ".", block, "end", "then", "if", "."
               | "then", "do", ".", block, "end", "then", "do", "." ;
check          = "check", "if", condition, ",", "store", "in", NAME, "." ;
comparison_op  = ">" | "<" | ">=" | "<=" | "is" | "equals" | "=" | "==" | "is", "not" | "!="
               | "is", ("greater" | "less"), "than", [ "or", "equal", "to" ] ;
sum            = product, { ("plus" | "minus" | "+" | "-"), product } ;
product        = unary, { ("multiply" | "divide" | "modulo" | "*" | "/" | "%"), unary } ;
unary          = { "plus" | "minus" | "+" | "-" }, power ;
power          = postfix, [ ("power" | "**"), unary ] ;
postfix        = atom, { "(", [ arguments ], ")" | "[", expression, "]" | ".", NAME } ;
atom           = NUMBER | TEXT | "true" | "false" | "null" | NAME
               | "(", expression, ")" | "[", [ arguments ], "]" ;
function       = "function", NAME, "(", [ NAME, { ",", NAME } ], ")", ".", block, "end", "function", "." ;
flow           = "return", [ expression ], "." | ("break" | "continue"), "." ;
foreach        = "for", "each", NAME, "in", expression, ".", block, "end", "for", "." ;
attempt        = "try", ".", block, "catch", NAME, ".", block, "end", "try", "." ;
managed        = "with", "open", expression, "for", MODE, "as", NAME, ".", block, "end", "with", "." ;
import         = "import", (NAME | TEXT), [ "as", NAME ], "." ;
call           = "call", expression, "." ;
table          = "create", "table", "named", NAME, "." ;
```

Assignments also accept an index/property destination for mutable set/let. Managed reads use `read [line] from alias, store in name.`; writes use `write/append expression to alias.`. MODE is reading/writing/appending/creating or r/w/a/x (optionally quoted); the managed alias may also be the reserved word `file`. Property names are adjacent to dots and exclude established instruction keywords; bracket notation accepts arbitrary text keys. The call statement must contain a call expression. Return is function-only; break/continue are loop-only.

Each block ends at its matching `else`, `catch`, or `end` phrase. Endings must match the
innermost open block. Indentation has no meaning. A program may have empty
blocks, but cannot have stray endings or multiple final `else` branches.
Comparison chaining is rejected; write `a is less than b and b is less than c`.
Grouping parentheses override precedence and may nest up to 64 levels.
When `print` is followed by `(`, that pair encloses the entire argument list.
Use `print((1 plus 2) multiply 3).` for grouped math inside that list, or store
the result in a variable first. Whitespace between `print` and `(` does not
change this rule. Empty `print()` is invalid; `print("").` prints a blank line.

## Values and arithmetic

Supported types are text (Python `str`), integer (`int`, excluding `bool`),
decimal (`Decimal`), Boolean (`bool`), null (`None`), lists, tables, functions, modules, and explicit file/image/audio/animation handles. There is no automatic
conversion between text, numbers, Booleans, or null. Arithmetic and ordering
comparisons require numbers. Text concatenation is not an arithmetic operation.

Precedence, from highest to lowest:

1. Calls, indexes, properties, grouping; then right-associative `power`/`**`; then unary `plus`/`minus` or `+`/`-`.
2. `multiply`, `divide`, `modulo` and their symbols.
3. Binary `plus` and `minus`.
4. A comparison.
5. `not`.
6. `and`.
7. `or`.

Binary arithmetic at the same level associates left to right, except power associates right to left. Modulo uses the divisor's sign. Exponents must be integers between -1000 and 1000. Integer addition,
subtraction, and multiplication produce exact integers. Division always produces
a decimal. Any arithmetic involving a decimal uses a fresh decimal context with
28 significant digits and round-half-even rounding. This context is independent
of the embedding Python application's decimal context. Numeric literals retain
their input precision, and unary signs do not round them.

Division by zero is an error. Integer results are limited to 3,322 bits in
magnitude (approximately 1,000 decimal digits). Decimal results must be finite
and have an adjusted exponent between -1000 and 1000, inclusive. Decimal
arithmetic errors are reported as language errors. These are implementation
limits for this release.

Printing uses lowercase `true`, `false`, and `null`. Decimals use ordinary
decimal notation with trailing fractional zeros removed. Decimal zero prints
as `0`, including negative decimal zero. `print` joins values with single spaces
and adds one newline; it preserves newlines already present in text.

## Comparisons and logic

In condition headers (IF/WHEN branches, WHILE, CHECK IF and THEN IF), equality
can take alternative values: `answer is "yes", "y"` or `answer is "yes" or "y"`.
The subject is evaluated once, and choices stop at the first match (maximum 256).
This is a condition-only extension to the expression grammar below; it does not
consume call/list/PRINT argument separators or CHECK's `, store in` clause.
Shorthand OR accepts non-Boolean text/number/null literals, optionally signed
or parenthesized; comma choices accept arbitrary additive expressions, including
parenthesized Boolean expressions. Full OR and AND retain their existing
precedence and Boolean semantics. Comma choices bind at comparison precedence;
shorthand OR binds at the existing OR precedence, below AND.
Only equality operators support choices; use explicit conditions for ordering
and inequality. See `condition-choices.md` for examples and compatibility rules.


`is`, `equals`, `=`, and `==` all become the same equality AST operation. `is not`
and `!=` become the same inequality operation. Primitive equality compares values. Collections/functions/modules compare identity. Integers and decimals can compare equal. Other different types compare
unequal: `true is 1` and `text 1 end text is 1` are false. Null equals only null.
Text equality compares exact, case-sensitive Unicode contents.

Grammatical context determines `=`: after an assignment's destination name it
separates the name and value; inside an expression it compares. A comparison
never updates a name. For example, `set same = health = 100.` stores a Boolean
in `same`, leaving `health` unchanged. All aliases preserve permanent protection.

The four English ordering phrases and their symbolic alternatives compare numeric values. Text ordering is not supported. All comparisons return Booleans.

`not`, `and`, `or`, `if`, and `while` require Boolean operands or conditions.
There is no implicit truthiness. `and` and `or` evaluate left to right and
short-circuit; a skipped right operand is not type-checked or evaluated at
runtime. The entire source is still checked for syntax before execution.

## Names, mutability, and scope

`set` and `let` normalize to the same mutable assignment node. They create a
variable if needed or update an existing mutable variable. A variable can change
its type when assigned a new value. Reading an uncreated variable is an error.

`pset` and `plet` normalize to the same permanent assignment node. They require
a new name. All assignments, input destinations, and file-read destinations
respect permanent bindings. A constant destination is rejected before a new
value, prompt, or file read is evaluated. Permanent declarations do not upgrade
existing mutable names.

The interpreter has a program root, lexical function scopes, separate source module
roots, and explicit-local block scopes. Plain assignments retain their former
lookup and creation behavior; only explicit local assignments create block-local
variables. Parameters shadow parents. Permanent lists/tables recursively freeze
their shared graph. The normative scope, previous-result, history lifetime,
identity and bounded-storage rules are specified in `scopes-history-guide.md`.
New words are contextual; old variable/property names remain valid. Only executed
assignments create names. The interactive
console reuses that scope until `:reset` or exit. Independent script runs start
with an empty scope. No variables are saved automatically.

## Control flow and execution limits

An `if` selects the first branch whose condition is true, or its optional
`else`. It does not evaluate later conditions after a match.

A repeat count is evaluated once, must have integer type, and must be
nonnegative. Decimal `3.0` is not an integer count. A while condition is checked
before every iteration, including its first check. Repeat and while do not
introduce implicit counter variables. Both support `break` and `continue` for
the nearest enclosing loop, as does `for each`.

By default, each run has a 100,000 step budget. Executing a statement costs one
step. Each repeat iteration and each while condition check costs an additional
step. Empty loops therefore still consume steps. The limit can be raised with
`--max-steps`; it must be a positive integer and resets for every console
submission. Blocks can nest up to 64 levels. Expression ASTs can be up to 128
levels deep. These limits yield source-aware errors rather than host tracebacks.

## Console input and files

`ask` requires a text prompt, displays it without an automatic newline or added
space, and reads one line as text without its terminal newline. End-of-input
produces a language error. A destination may be new or mutable.

The standard-library file service implements these operations:

| Operation | Behavior |
| --- | --- |
| `create file` | Create an empty file exclusively; fail if the path exists. |
| `write ... to file` | Create or truncate the file, then write the supplied text. |
| `append ... to file` | Create or append the supplied text without extra separators. |
| `read file ..., store in ...` | Read the complete file as text into a new or mutable binding. |

Paths and write/append contents must be text. Empty paths and null characters
in paths are rejected. File contents use UTF-8 without newline translation.
Parent directories are not created automatically. Relative paths use the script
directory in the CLI, or the startup working directory in the console. The
embedding API can choose a base directory. Absolute paths and parent-directory
components are allowed; normal OS permissions apply.

File failures and invalid UTF-8 are language errors. Encoding is checked before
opening an output file, but file writes are not transactional: an OS write
failure can leave partial contents. The step budget does not bound memory use,
time waiting for input, or filesystem operations. The interpreter is not an OS
sandbox, and file operations run with the user's permissions.

## Errors, scripts, and interactive execution

Lexing and parsing finish for the entire source before execution begins. Syntax
errors cause no language side effects. Runtime errors stop further execution;
earlier output, variable updates, and file operations remain. Recoverable runtime language errors can be handled with try/catch; syntax errors, execution limits, and cancellation cannot. Earlier side effects remain.

Errors include a stable identification code, title, filename, line, column,
description, and suggestion. Unknown
instruction words use spelling similarity to suggest a supported instruction
when possible. Missing block errors identify their opening instruction.

`python -m deltatext file.dt` executes a file. Exit codes are 0 for success,
1 for source, runtime, or I/O errors, 2 for incorrect CLI arguments, and 130 for
an interrupted script. `--check` parses without execution and therefore cannot
validate runtime names or types. `--version` and `--help` provide CLI information.

With no file, the console accepts multiline instructions and retains variables.
Incomplete syntax waits for another line; a definite syntax error discards the
pending submission and leaves the console available. EOF during unfinished
code reports the pending error and exits with status 1. EOF at a fresh prompt
exits successfully. Ctrl+C at the prompt clears unfinished code; Ctrl+C during
execution cancels the current submission.

At a fresh prompt, `:help`, `:reset`, and `:quit` are console commands. An exact
line `:abort` discards pending code at any prompt, including inside pending text.
These are console controls, not DeltaText language keywords.

The parser and AST are explicit Python objects. DeltaText source is never
passed to Python `eval` or `exec`. The normative extension rules and all implemented built-in/library interfaces are documented in `expansion-guide.md` and `game2d-guide.md`. Calendar dates, selective imports, and unrestricted host imports are outside this release.

Studio 0.4 can package this interpreter with the main source and relative .dt modules as a Windows
console executable. Packaging adds no language syntax or native-code compilation.
Standalone relative file paths use the executable's directory, and the execution
budget is captured at build time. See `program-builds.md` for the package format
and distribution behavior.

## Authorized WHEN alias

WHEN follows the same ordinary conditional rules as IF, including optional THEN,
ELSE WHEN/IF, strict Booleans, branch locals, history and saved previous results.
The closing word must match the opener (END WHEN or END IF); EBNF choices at the
ending are constrained accordingly. WHEN remains contextual, so variable and
property names named when stay valid. WHEN does not wait for events.

## Development libraries and resource history (0.8.0)

Graphics, Audio, GUI and Animation use ordinary import/member-call syntax; no
new natural-language instruction grammar replaces existing statements. Their
normative public commands, dependencies and coordinate rules are documented in
`development-libraries.md` and `development-expansion.md`. Game retains its
existing API and adds scenes, opt-in velocity/gravity, IDs and basic collision
separation. GUI elements and rendered entities are mutable property tables;
permanent collections remain protected. Native objects are not exposed to source.

Named Audio handles support WAS played/paused/stopped/completed where their
backend supports the action. Named Animation handles support WAS started/paused/
stopped/completed. Facts are sticky bounded flags, not logs. A current-state
completed(handle) query can become false on replay even though WAS completed
remains true. Checking history never plays, starts, calls, waits or clears facts.
Unsupported subject/action combinations report DT2404. Callback events are
separate, ordinary DeltaText functions with checked parameter counts.

Animation depends on shared Graphics; Game never automatically depends on
Animation. GUI and Applications reuse the same graphics/event foundation. Audio
needs no window. Native event loops run in Studio's program worker, preserving
the editor process. Existing execution/resource limits remain; normal programs
retain their documented file permissions. Academy uses a separate restricted
worker described in `academy.md`, not a changed normal-language security model.

## MAKE creation

make table named NAME aliases create table named NAME.
make file [named] EXPRESSION reuses exclusive CREATE FILE.
make KIND [named NAME] using CONSTRUCTOR_CALL invokes matching existing Builtin
constructors listed in make-guide.md. Global/local prefixes are allowed for named
results. Game/Graphics windows have no result handle. MAKE remains contextual;
existing make variable/function/member names remain valid. No terminator, resource,
filesystem, history or CREATE rules are removed. There is no separate creation log.

## Restored OPEN instruction

`open file expression` uses a text path to open an existing file in its Windows associated application. Executable paths launch that application. It returns no value, creates no file and performs no file write. Failures use catchable DT3001 errors. Managed WITH OPEN is unchanged. OPEN remains a contextual name and property. Academy exercises prohibit external launches. See open-files.md.
