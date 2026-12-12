# Accepting more than one answer (0.8.2)

In a condition, commas can list alternative values for one equality comparison:

```dt
ask "Are you a robot?", store in answer
if lower(answer) is "yes", "y"
    print "You answered yes."
else if lower(answer) is "no" or "n"
    print "You answered no."
end if
```

`lower` changes the input to lowercase, so write lowercase choices too.
Both forms accept either choice. You can mix commas and shorthand `or`.
Equality spellings `is`, `equals`, `=` and `==` all work. This works in IF,
ELSE IF, WHEN, ELSE WHEN, WHILE, CHECK IF and THEN IF, including nested groups.
Periods remain optional wherever they were already optional.

The compared value runs once. Choices run from left to right and stop at the
first match. There can be at most 256 choices in a comparison. Equality uses
the same value and type rules as an ordinary comparison.

```dt
let answer = "No"
let alternative = "n"
check if lower(answer) is "no", alternative, store in declined
if declined and length(answer) > 0
    print "A nonempty no answer."
end if
```

`and` still joins two complete Boolean conditions and binds more tightly than
`or`. For example, `x is "a" or "b" and ready` means `x is "a" or
(x is "b" and ready)`. To require `ready` for either value, write
`(x is "a" or "b") and ready`, or `x is "a", "b" and ready`.
Commas group choices within one equality comparison.

Ordinary `or` still joins
complete conditions too: `answer is "yes" or answer is "no"` keeps working.
For compatibility, shorthand `or` accepts text, number or null literals
(including negative numbers and parenthesized literals). Use commas for
variable values, calls, arithmetic, lists or Boolean choices. Thus
`answer is true or false` retains its old Boolean OR meaning; to accept both
Boolean values explicitly, write `answer is true, false`.

Commas in calls, lists, PRINT, ASK and CHECK destinations keep their existing
roles. Inside function arguments, wrap a condition needing choices in its own
parentheses. Choices do not extend assignment or PRINT expression syntax.

Choices require equality. For excluding several values, write
`not (answer is "yes", "y")`, or write each full inequality joined by `and`.
For ordering comparisons, write complete comparisons, such as
`health < 10 or health > 90`. DeltaText will explain incomplete or ambiguous
choice lists; it will not guess a correction or remove your code.
