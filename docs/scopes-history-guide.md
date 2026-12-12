# Scopes, history, THEN and CHECK

DeltaText 0.6 adds these features; periods remain optional at suitable newlines.
`let` and `set` are the same mutable assignment. `plet` and `pset` are the same
permanent assignment. Permanent means protected in memory, not saved to disk.

## GLOBAL and LOCAL

Prefix any of the four assignment words with `global` or `local`. Global targets
the current program or imported source module's root, even when a local variable
has the same name. It does not cross module boundaries. The right side still
reads the nearest visible variable. Local targets the current block or function.

```dt
global let Health = 100.
if Health is 100.
    local let damage = 25.
    global set Health = Health minus damage.
    print(damage).
end if.
print(Health).
```

This prints 25, then 75. `damage` ends with the block. Each branch, loop iteration,
THEN block, try/catch body and managed-file body has a separate local scope.
Function parameters live in their function call. Nested blocks can read parents.
Each loop iteration starts fresh explicit locals. Closures keep locals they need.
Top-level local lasts for the whole program or module; it is not private/export
control. Console variables persist until `:reset`. Independent runs start fresh.

Plain assignments preserve the old behavior: update the nearest existing binding,
or create in the enclosing function/program if absent. They do not become
block-local automatically. A new local may temporarily hide a parent, including a
permanent parent. Studio warns, but allows this. Neither modifier can change a
permanent binding in the scope it targets, or turn a mutable binding permanent.

## THEN and previous

An ordinary completed `if` records true when its if or an else-if condition
matched. It records false if none matched, including when only else ran. Nested
body conditions have their own result and do not replace the enclosing result.

```dt
if 25 is less than 50 then.
    print("Soldier wounded").
end if.
then do.
    local let message = "Requesting a medic".
    print(message).
end then do.
then if previous is false.
    print("No medic needed").
end then if.
```

`then do` runs after a successful saved condition. `then if` can test previous,
WAS or any existing Boolean condition. Consecutive THEN blocks do not replace
the ordinary saved result. A THEN IF using a different condition does not require
a previous result. Asking for previous without one reports an error. Functions
do not inherit another call's saved result; imported modules have their own root.
Body blocks may read an applicable parent result. Optional trailing `then` is
accepted on if, else-if, while, THEN IF and CHECK conditions. It is not a new
inline block syntax. Existing variables named previous remain usable; in the
new THEN/CHECK condition contexts, `previous` means the saved result.

## WAS: history, not waiting for events

| Condition | Meaning |
| --- | --- |
| `"ready" was printed` | One successful print produced exactly this text. |
| `Health was changed` | This binding has successfully changed since creation. |
| `HealSoldier was called` | This callable has completed a successful call. |
| `soldier was created` | This binding or table property was successfully created. |

Insert `not` after `was` to ask the opposite. All four work in if, else-if,
THEN IF and CHECK, as well as Boolean expressions. Checks do not clear history.
There are no background monitors or waits. Clicked, moved, damaged and other
future library actions are **not implemented**.

Printed matching uses one actual formatted print payload, including internal
newlines, excluding the automatic final terminal newline. It is exact and case
sensitive, not a substring search. Prompts, diagnostics, debugger and AI messages
do not count. The subject must be text, not an implicit Boolean.

Creation, failed assignments and assigning the same value do not count as a
change. Whole collections also observe successful content changes through aliases.
Tables support individual property history. Individual list-index history is
not supported; check the list variable instead. Binding identity distinguishes
shadowed names. Mutable collection equality remains identity-based as before.
Permanent values remain protected. Successful deletion counts as a property
change; a removed property still remembers its creation while its table lives.
Unknown valid names return false for created; unknown changed/called targets
and expired locals receive helpful errors. A hidden expired local is not exposed
by history. Named bindings and table/module member references are accepted;
computed values and function calls are not changed/called/created targets.
Checking a callable never calls it. Aliases share callable history; failed and
skipped calls do not count. A successful recursive call counts independently.

## CHECK

```dt
global let Health = 25.
check if Health is less than 50, store in injured.
print(injured).
global set Health = 20.
check if Health was changed, store in changed.
print(changed).
```

This prints true twice. CHECK evaluates once and stores a real Boolean. The
destination follows ordinary variable lookup and permanent restrictions; it is
a variable name, not a property. It needs no end check. It does not replace the
ordinary saved condition. No code is automatically removed by a diagnostic.
Unambiguous repairs use Studio's existing preview and need your approval.

## Lifetime and limits

A fresh interpreter/run starts fresh history. Reusing an interpreter, as the
console does, retains it; :reset creates a fresh interpreter. Successful prints
are visible throughout that execution, including module/function prints.
Bindings/callables retain only flags and collection versions, not old values,
arguments or results. Scope-local previous results are single Booleans. Table
facts use weak ownership so discarded tables can be collected. Expired-name
diagnostics retain only bounded names (4096 / 1 Mi characters).

Output tracking permits 4096 distinct strings / 2 Mi characters. Property facts
permit 100000 distinct keys / 8 Mi characters. When a tracking cap is exceeded,
ordinary old programs continue, but affected history queries report DT4001
instead of silently guessing. Existing instruction, nesting, file, game and
security limits remain active. An escaping closure intentionally keeps the
scope it uses. These limits do not make arbitrary programs an OS sandbox.

Open `examples/scopes-history-discount.dt` for the combined purchase example.
