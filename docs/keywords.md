# DeltaText 0.5 keyword directory

Keywords are case-insensitive and cannot be used as variable names. Multiword
phrases consist of separate keyword tokens; whitespace, including newlines,
may separate them. The text-literal lexer interprets content separately.

| Keyword or phrase | Meaning |
| --- | --- |
| `print` | Print one or more comma-separated expressions. |
| `text` | Begin a literal text value. |
| `end text` | Close a literal. Inside a literal, `end end` emits one literal `end`. |
| `set` | Create or update a mutable variable. |
| `let` | Exact alias for `set`. |
| `pset` | Create a new permanent variable. |
| `plet` | Exact alias for `pset`. |
| `to` | Separate a declaration's name/value, or file content/destination. |
| `ask` | Display a text prompt and read one line of text. |
| `store in` | Specify the destination variable for `ask` or `read file`. |
| `true` | The true Boolean value. |
| `false` | The false Boolean value. |
| `null` | The null value. |
| `plus` | Add numbers, or an optional unary positive sign. |
| `minus` | Subtract numbers, or a unary negative sign. |
| `multiply` | Multiply numbers. |
| `divide` | Divide numbers; the result is a decimal. |
| `is` | Compare value equality. |
| `equals` | Exact equality alias for `is`. |
| `is not` | Compare value inequality. |
| `is greater than` | Numeric greater-than comparison. |
| `is less than` | Numeric less-than comparison. |
| `is greater than or equal to` | Numeric greater-than-or-equal comparison. |
| `is less than or equal to` | Numeric less-than-or-equal comparison. |
| `and` | Boolean conjunction, with short-circuit evaluation. |
| `or` | Boolean disjunction, also part of inclusive comparison phrases. |
| `not` | Boolean negation, also part of `is not`. |
| `if` | Begin a conditional block. |
| `else if` | Add a conditional branch. |
| `else` | Add a final fallback branch. |
| `end if` | Close a conditional block. |
| `repeat` | Begin a counted loop. |
| `times` | Finish the count in a repeat header. |
| `end repeat` | Close a repeat loop. |
| `while` | Begin a loop with a Boolean condition. |
| `end while` | Close a while loop. |
| `create file` | Create a new empty UTF-8 file without replacing an existing path. |
| `write ... to file` | Create or replace a UTF-8 file's contents. |
| `append ... to file` | Add text to a UTF-8 file, creating it if needed. |
| `read file` | Read a UTF-8 file, followed by a destination clause. |
| `file` | Introduce a file path in a file operation. |
| `end` | Part of block endings and text delimiters; not a standalone instruction. |
| `greater`, `less`, `than`, `equal` | Components of the comparison phrases above. |
| `store`, `in` | Components of the destination phrase above. |

Complete reserved-word set:

```text
and append ask create divide else end equal equals false file greater if in
is less let minus multiply not null or plet plus print pset read repeat set
store text than times to true while write
```

`=` may replace assignment `to` after the destination name. Within an expression,
`=` and `==` are equality aliases. `!=` is an inequality alias. Parentheses group
expressions or enclose a print argument list: `print("Hello", 100).`.
Double quotes delimit a text value; supported escapes are listed in the
specification. Periods terminate instructions, commas separate values, and
`#!` introduces a comment. Arithmetic supports both English words and the 0.4 symbols below.


## Contextual additions in 0.4

The established reserved list above is unchanged. New contextual words are:
`function return call for each break continue try catch with open reading writing appending creating as import table named modulo power`. These words retain their old use as variable names where unambiguous. The original reserved word `file` is additionally accepted as the managed resource alias.

Functions and built-ins, their parameters, aliases, operators, and library members are fully explained in the [expansion guide](expansion-guide.md) and [game guide](game2d-guide.md). Call built-ins with parentheses; use `call` when their result is not needed. Symbols `+ - * / % ** > < >= <=` now supplement the original English operators. New endings are `end function.`, `end for.`, `end with.`, and `end try.`.

## Explicit scopes and historical conditions (0.6)

`global` and `local` prefix let/set/plet/pset. `then if` and `then do` use
matching three-word endings. `previous` reads the applicable saved ordinary
condition. `was [not] printed/changed/called/created` asks about successful past
actions. `check if condition, store in name` stores a Boolean, without an end
check. Optional trailing then is accepted in supported condition headers. See
[the full rules and runnable examples](scopes-history-guide.md).

## 0.6.1 editor colors

global/local are purple; historical expressions are orange, conditional words
red and Booleans light purple. Existing theme slots and custom colors are retained.
WHEN was subsequently authorized and implemented as an IF alias; otherwise/increase/decrease remain unsupported. See
syntax-highlighting-0.6.1.md for implemented forms and context rules.

WHEN ... END WHEN is an ordinary IF alias, with optional THEN, ELSE and ELSE WHEN/IF.
It records the ordinary result for THEN just like IF. See syntax-highlighting-0.6.1.md.

`open file` opens an existing file or executable using Windows. See open-files.md.
