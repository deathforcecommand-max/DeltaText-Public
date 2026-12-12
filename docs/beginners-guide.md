# A beginner's guide to DeltaText 0.5

DeltaText programs are instructions written in a text file. Save a file as
`main.dt`, open a terminal in the DeltaText project folder, and run
`python -m deltatext main.dt`. All examples marked as DeltaText below are
complete programs. They are also executed by the automated tests.

## Print your first message

```dt
#! This is a comment. DeltaText ignores it.
print text Hello World end text.
print text Welcome to DeltaText end text.
```

`print` displays values and adds a newline. Use `text` and `end text` around
literal words. A final period is optional when an instruction finishes on its own line. A comment starts with `#!`
and continues to the end of that line.

Commas separate values. `print` puts one space between them:

```dt
print text Health end text, 100, text points end text.
```

## Choose either writing style

The original English spelling still works. You can also use double quotes for
text, `=` instead of assignment `to`, and parentheses around printed values:

```dt
plet maximumhealth = 100.
let health to maximumhealth.
set name = "Marcus".
if health = 100 and name is "Marcus".
    print("Healthy", name).
end if.
print text Original text still works. end text.
print((2 plus 3) multiply 4).
```

Inside a condition, `=` means “are these equal?” It does not change a variable.
`is`, `equals`, and `==` mean the same thing. `is not` and `!=` test inequality.
Permanent variables stay protected with every spelling.

Quoted strings keep their spaces exactly. Use `\"` for a quotation mark inside
text, `\\` for a backslash, `\n` for a newline, `\r` for a carriage return,
and `\t` for a tab. An unknown escape is an error. Actual newlines inside quotes
also work. Punctuation and keywords inside either kind of literal stay text:

```dt
print("He said \"Ready\". if health = 100.").
print("First line\nSecond line").
let location = "C:\\Data\\notes.txt".
print(location).
```

English `text ... end text` keeps backslashes literally. Always finish an
instruction with an optional period, including after `print(...)`. The parentheses
immediately after `print` hold its whole list of values. To group math within
that list, use an inner pair as in `print((2 plus 3) multiply 4).`.

## Keep information in variables

A variable gives a name to a value. Both `set` and `let` create or update a
mutable variable. The word `to` separates its name from its value.

```dt
set health to 100.
let stamina to 75.
set health to 80.
let stamina to 50.
set name to text Marcus Vel end text.
print name, health, stamina.
```

Names are single words such as `health`, `maximumhealth`, or `player_name`.
Start with an English letter or underscore, then use letters, digits, or
underscores. Reserved keywords such as `print` cannot be variable names.
`health` and `Health` name different variables. Keywords themselves can use any
capitalization: `SET`, `Set`, and `set` mean the same thing.

Use `pset` or `plet` for a permanent variable:

```dt
pset maximumhealth to 100.
plet year to 4089.
pset faction to text Death Force end text.
print faction, maximumhealth, year.
```

Permanent variables cannot be updated with any declaration keyword, `ask`, or
`read`. They last for the current program or console session, and are not saved
automatically. A permanent declaration must use a name that does not exist yet.

The following program intentionally reports an error:

```text
pset year to 4089.
set year to 4090.
```

DeltaText tells you that `year` is permanent and points to the instruction that
tried to change it.

## Use different values

```dt
set score to 42.
set price to 12.50.
set ready to true.
set finished to false.
set missing to null.
print score, price, ready, finished, missing.
```

Integers are whole numbers. Decimals have digits on both sides of the decimal
point. `true` and `false` are Boolean values. `null` represents no value.
Printed decimals omit unnecessary trailing zeros, so `12.50` prints as `12.5`.

## Calculate

```dt
set number to 10.
set number to number plus 5.
set number to number minus 2.
set number to number multiply 3.
set number to number divide 2.
print number.
print minus 5, 0.1 plus 0.2.
```

The result is `19.5`, followed by `-5 0.3`. Use `minus` before a number for a
negative value. `plus` can also appear before a number.

Multiplication and division happen before addition and subtraction. Operations
at the same level run from left to right:

```dt
print 2 plus 3 multiply 4.
print 20 minus 3 minus 2.
set subtotal to 2 plus 3.
print subtotal multiply 4.
```

These print `14`, `15`, and `20`. Use intermediate variables to choose a
different calculation order, or use parentheses and optional symbols such as
`print((2+3)*4).`. Arithmetic requires numbers; it does not turn text into
numbers. Division by zero produces a readable error.

## Ask a question

```dt
ask text What is your name? end text, store in name.
print text Hello end text, name.
```

`ask` shows a text prompt and reads a line. `store in` names the variable that
receives the answer. An answer is always text, including an answer like `1`.
You can store it in a new variable or an existing mutable variable.

## Make decisions

```dt
ask text Enter a number: end text, store in answer.
if answer is text 1 end text.
    print text You selected option one end text.
else if answer == text 2 end text.
    print text You selected option two end text.
else.
    print text Invalid answer end text.
end if.
```

`if` runs a block when its condition is true. `else if` tries another condition.
`else` handles the remaining case. Finish the whole block with `end if.`.
You may have several `else if` branches and at most one final `else`.

`is`, `equals`, and `==` all compare values for equality. `is not` and `!=`
compare values for inequality. Number `1` equals decimal `1.0`; text `1` does
not equal number `1`. Text comparison is case-sensitive.

For numbers, the other comparisons are `is greater than`, `is less than`,
`is greater than or equal to`, and `is less than or equal to`.

```dt
set health to 75.
print health is not 100, health != 100.
print health equals 75, health is greater than 50.
print health is less than 100, health is greater than or equal to 75.
print health is less than or equal to 75.
```

## Combine conditions and nest blocks

Use `and` when both conditions must be true, `or` when either may be true, and
`not` to reverse a condition. Comparisons are evaluated before `not`, then
`and`, then `or`. Logical operations require Boolean values.

```dt
set health to 100.
set stamina to 75.
if health is 100 and stamina is greater than 50.
    print text Ready end text.
    if not stamina is less than 75.
        print text Full stamina end text.
    end if.
end if.
print false or true, true and not false.
```

`and` skips its right side when the left side is false. `or` skips its right
side when the left side is true. This is called short-circuit evaluation.

Indented code is easier to read, but indentation does not change how DeltaText
runs. Each nested block needs its own ending. Variables created or changed
inside a condition or loop belong to its enclosing scope. Functions create
local parameter scopes; the expansion guide explains outer-name updates.

## Repeat instructions

```dt
repeat 3 times.
    print text Hello World end text.
end repeat.

set health to 30.
while health is greater than 0.
    set health to health minus 10.
    print health.
end while.
```

`repeat` takes a nonnegative integer and runs its block that many times. The
count is calculated once. `0` skips the block. Decimal `3.0` is still a decimal
and is not accepted as a repeat count.

`while` checks its Boolean condition before each iteration. Change something
inside the block so the condition can eventually become false. The runner
stops programs at 100,000 execution steps by default. You can raise this with
`--max-steps` when needed. Loop checks count as steps even in empty loops.

## Work with files

```dt
create file text new-note.txt end text.
write text First line end text to file text new-note.txt end text.
append text , followed by more text. end text to file text new-note.txt end text.
read file text new-note.txt end text, store in contents.
print contents.
```

Run this example in a folder where `new-note.txt` does not exist. `create file`
makes an empty file and refuses to overwrite anything. `write` creates a file
or replaces its entire contents. `append` creates a file or adds text at the
end. It does not add spaces or line breaks. `read file` loads the contents as
text and uses `store in` to name the destination variable.

Paths and contents can also come from variables. Relative paths start in the
script's folder. In the interactive console they start in your current folder.
Parent folders must already exist. Files use UTF-8 encoding.

Instructions may continue across lines:

```dt
write text A message with a period. end text
to file text message.txt end text.
read file text message.txt end text, store in message.
print message.
```

## Put punctuation and keywords in text

```dt
print text if, else, while. #! These are all just words here. end text.
print text Write end end text to describe the closing words. end text.
print text First line
Second line end text.
print text  padded  end text.
print text end text.
```

Punctuation and keywords inside a literal are content. The only special text
sequence is the closing delimiter. Write `end end text` inside a literal to
include the words `end text`, and still add the actual closing `end text`.
Delimiter matching is case-insensitive. More generally, `end end` inside a
literal becomes one literal word `end`. To finish a message with that word,
write `text the end end end text`: the doubled pair becomes content and the
last `end text` closes the literal. Double each `end` when you need two such
words next to one another. Escaped words retain the capitalization of the
second `end`; whitespace between the escaped pair is removed.

One whitespace character immediately after `text` and one immediately before
the closing delimiter are framing and removed. All other whitespace remains.
CRLF counts as one framing character. This makes an ordinary literal print
without extra spaces, preserves deliberate padding, and supports multiline
text. Backslashes are ordinary text; `\n` does not create a newline. Use an
actual line break instead.

## Understand errors

Errors identify the source file, line, column, error code, problem, and a suggestion. Check
the first reported error, correct it, and run again. Common causes include a
missing period, an uncreated variable, a permanent variable update, or a
missing block ending.

Studio's Problems tab explains findings and lets you jump to their line.
Yellow warnings describe incomplete typing or possible runtime problems.
Preview Suggested Fix shows a proposed change before you accept it; Ctrl+Z
undoes an accepted repair. Live checking never runs your file instructions.
Use F6 for an explicit syntax check and F5 to run. The Studio guide explains
autocomplete, pairing, themes, settings, and F9 instruction debugging.

The complete file is parsed before any instruction runs. A syntax error
prevents execution. A runtime error stops at that instruction; earlier output,
variable changes, and file writes have already happened.

`python -m deltatext --check main.dt` checks syntax without executing a program.
The interactive console keeps working after a bad instruction. Use `:abort`
to discard unfinished code, `:reset` to clear variables, and `:quit` to leave.

Functions, collections, modules, conversions, and `try`/`catch` are available
in 0.4. See Help → Language expansion for runnable examples and all library
functions. Help → 2D game guide explains game2d. Calendar dates remain future work.

To share a program without asking the recipient to install Studio, use Build
Executable (Ctrl+Shift+B). The exported Windows EXE contains the interpreter.
The Studio guide and `program-builds.md` explain how to build it and include any
data files. Keep your source and rebuild when you change it.
