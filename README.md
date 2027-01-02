# osnovajs

[Compiler reports and development history](docs/README.md)

A static compiler for a subset of ECMAScript 2024 (strict mode, ES modules)
targeting Osnova Core packages (`.osnc`). Valid JavaScript must also satisfy
Osnova’s safety requirements. The [ten language decisions](tests/conformance/README.md#decisions)
define the target, including local use of `arguments`. The compiler is written in Osnova. The compiler can fold a sequence of single-argument `console.log` calls
with closed scalar expressions and simple initialized `let` and `const`
bindings in lexical blocks. The inputs are statically known. Output
bytes are stored in the package and written by its entry point.

A module with a single named function export can produce a Core library
without a program entry point. The function can take up to 16 simple
parameters documented as `boolean` or `number` with JSDoc. The emitted
signature uses `bool` and `f64`. Conditions on boolean parameters become
Core branches. Both paths can return values of the same type or assign
one local that the function then returns. The same translation handles
nested branches and conditional expressions with parameter or literal
operands. Run `python3 tests/exports.py` to exercise both outcomes of a
single compiled function.

## ES modules

The compiler loads static `import` and `export` declarations from relative
files that end in `.js` or `.mjs` and links them into one program.

```sh
target/osnovajs tests/conformance/11-modules/live-binding.mjs target/live.osnc
```

Dependencies run first and each module runs once. In a cycle a read of a
binding before its declaration raises `ReferenceError` in the module that
reads it. Imported names are live. When two modules declare the same name,
the linker renames one of them. Diagnostics and Core locations still name
the original file and line.

The linker supports named and default imports and exports, `as`, imports
for side effects and `export { a } from "./b.mjs"`. It rejects a missing
file, a missing or ambiguous export and a package name without a contract.
It does not support namespace imports, `export *`, import attributes,
string names and assignment to an import.

One program can contain 32 modules and 256 imported or exported names. The
linked source including file markers can occupy up to 2 MiB. Run
`python3 tests/modules.py` for the supported and rejected cases.

## GPU resources

An exported function with a `WebGL2RenderingContext` parameter produces a
Core library. JSDoc gives the types of its parameters: `number`, `boolean`,
`Float32Array` and the context. The types of other functions in the module
follow from their calls.

```sh
target/osnovajs tests/conformance/13-ownership/buffer-released.mjs target/buffer.osnc
osnova check target/buffer.osnc
```

[contracts/webgl2.txt](contracts/webgl2.txt) describes the environment. It lists
resources, constants and operations, and `move` marks a parameter that the
operation consumes. To support another operation of this kind, add a line to
the contract and rebuild the compiler.

Resources are linear: the program must release each one exactly once on every
path. A record that holds a resource is linear too. Osnova reports `A1`
for a missing release, a second release and a use after a release. The
compiler never adds a release. A second name for a resource, such as
`const n = m`, refers to the same owner.

Each operation is a part of the `GL` effect in the signature of the library.
A call to `push` on a module array moves the resource into a separate
effect with the name of this array. The caller of the library handles
both effects and then owns the pushed resource.

The functions support arithmetic, comparisons, `const` and `let` without
assignment, records, `if`, conditional expressions, `&&`, `||` and
early returns. They do not support loops, recursion, assignment, strings,
destructuring and a return in the second branch only. A module with
statements at the top level does not use this translation.

Run `python3 tests/ownership.py` to check the rejections and to compare the
recorded WebGL calls with the [calls from Node.js](tests/ownership.txt).
Add `--node` to record the calls in Node.js again.

## System services

A program can use the clock, random numbers and timers. Each service has a
contract in [contracts](contracts):

| Contract | JavaScript | System calls |
|---|---|---|
| [clock.txt](contracts/clock.txt) | `Date.now` | `wall_clock` |
| [random.txt](contracts/random.txt) | `Math.random` | `clock` |
| [timers.txt](contracts/timers.txt) | `setTimeout`, `clearTimeout` | `new_poll`, `wait`, `close` |

```sh
target/osnovajs tests/conformance/12-environment/clock.mjs target/clock.osnc
osnova build --forbid-busy -o target/clock target/clock.osnc
osnova trust --json target/clock.osnc
```

`osnova trust` lists only the calls of the services that the program uses.
A name without a contract, such as `window`, stops the translation.

`Math.random` uses the generator splitmix64. Osnova has no system call for
random bytes, so the monotonic clock gives the first state. Do not use these
numbers for keys or passwords.

A timer runs only after the rest of the program ends. Timers run in the
order of their due times. Timers with the same due time run in the order of
their `setTimeout` calls. A delay below 1 becomes 1, as in Node.js.

A program that reads `process.argv` keeps its timers until run time. The
callback must be the name of a function without parameters that the module
declares. The compiler must prove how often each call of `setTimeout` runs.
A function that starts its own timer again needs a module counter and a
fixed limit:

```js
let frame = 0;
function tick() {
  frame++;
  if (frame < 3) setTimeout(tick, 0);
}
setTimeout(tick, 0);
```

Every write must move the counter in one direction by a whole number. The
limit can be a literal, a `const`, a result of `Math.min` with a literal, or
a `let` with an earlier fixed clamp. Without such a proof the compiler
reports the call with `[infer]`. At most 65536 timers can wait together.
Run `python3 tests/timers.py` to compare with Node.

## Closed programs

A program without input runs during the translation, and its package contains
only the output and the calls of the services. This translation supports
functions, closures, records, arrays, `Map`, `Set`, `switch`, loops, optional
chaining, `??`, `||`, `&&` and template literals. It does not support
classes, `try`, `this`, `var` and destructuring.

A value of a service is known only at run time. The package can calculate
with such a number, compare it and choose a branch. It cannot print the
number, use it as an index or put it in a text. Each choice copies the rest
of the program, so a program can have at most 128 different paths.

The translation stops after about 120 million steps. It does not add
suspension points to the loops of the program. A program waits only
in a call of a service.

The compiler rejects a read of a missing property, and an operation on
`undefined`. Osnova reports `A3` for an exception that the program reaches
and `A4` for an index outside an array.

## Shared data

An exported function can read arrays and records of its caller. JSDoc gives
the types of its parameters: `number`, `boolean`, `string`, `number[]`,
`Float32Array` and arrays of records such as
`{id: number, name: string}[]`.

```sh
target/osnovajs tests/conformance/09-missing-values/find-checked.mjs target/find.osnc
osnova check target/find.osnc
```

The functions support `const` and `let`, assignment, arithmetic, `if`,
conditional expressions, `for (let i = 0; i < xs.length; i++)`, `for`-`of`,
`find`, `findIndex`, `some`, `every` and `hit?.field ?? other`. A loop over an
array has a bound that follows its length, and it has no suspension points.

Test the result of `find` before you read its fields. Without a test, the
read can throw `TypeError`, and Osnova reports `A3` at the read. An index
without a comparison gives `A4`.

Run `python3 tests/environment.py` to check the services, closed programs and
shared data. Add `--node` to compare the expected results with Node.js again.

## Command-line input

Build once and pass different values to the executable on Linux or Windows.

```sh
target/osnovajs tests/conformance/16-input/divide.mjs target/divide.osnc
osnova build --forbid-busy -o target/divide target/divide.osnc
target/divide 1 3
target/divide 12 4
osnova build --target windows -o target/divide.exe target/divide.osnc
```

The two runs print `0.3333333333333333` and `3`. Both targets use the
same package. Run `python3 tests/input.py --wine` on Linux to compare
the two executables with the same arguments. Input starts at
`process.argv[2]` in JavaScript and argument 1 of the native executable.
The compiler emits Core operations for binary64 arithmetic, comparisons,
`Number`, `Number.isNaN`, and selection between values in a log call.
Runtime numeric calls include `Number.isFinite`, `Math.min`, `Math.max`,
`Math.abs`, `Math.sqrt`, `Math.floor`, `Math.ceil`, `Math.trunc`,
`Math.round`, `Math.sign`, `Math.sin`, `Math.cos`, `Math.tan`, `Math.atan`,
`Math.asin`, `Math.acos`, `Math.atan2`, `Math.cbrt`, `Math.pow`, two-argument
`Math.hypot`, `Math.exp`, `Math.expm1`, `Math.log1p`, `Math.log`, `Math.log2`, `Math.log10`, `Math.imul`,
`Math.clz32` and `Math.fround`. The runtime also accepts `parseFloat`
and `parseInt` with literal radix 10. Run `python3 tests/math_reference.py`
for the optional Node comparison. Run `python3 tests/exp_reference.py`
to compare `Math.exp` on literals and runtime arguments, including values
near overflow and underflow. Run `python3 tests/log1p_reference.py` to check
`Math.log1p` near zero and the domain boundary at −1. Run
`python3 tests/expm1_reference.py` to check `Math.expm1` near zero, at
overflow and in constant expressions. The compiler and the runtime share
[its code](src/numbers/expm1.osn). Agreement on the fixtures does not guarantee
identical rounding on all inputs.
`Number.isSafeInteger` is true only for an integer from
`Number.MIN_SAFE_INTEGER` to `Number.MAX_SAFE_INTEGER`. The test never
converts its argument, so text, a Boolean, `null` and `undefined` give
`false`. With runtime input the call takes one argument, and the compiler
rejects an argument without a known primitive type. Like `Number.isInteger`,
the method can guard an array index or length when the same value also
passes the lower and upper bound checks. Run
`python3 tests/safe_integer.py` to compare with Node.
Runtime bitwise operations include `>>`, `>>>`, `<<`, `&`, `|` and `^`.
Shifts use the low five bits of the count. The signed right shift preserves
the sign of the 32-bit operand, so `-3 >> 1` yields `-2`.
All eight Math constants are available directly or through a `const`
object pattern, including aliases such as `const { LN2: logTwo } = Math`.
The same pattern can bind Math methods. Supported function and class
declarations take precedence over built-in names within their scope.
Run `python3 tests/tangent_reference.py` for the optional Node
comparison near poles, at large angles and at binary64 boundaries.
Numeric and boolean fields of plain
objects share updates through aliases inside loops.
String output supports direct arguments, unescaped literals and their
concatenation, including numeric operands and unescaped template literals.
Log calls support `String(x)`, `x.toString()` and literal radices 2, 10 and 16
for numeric values, with optional `.padStart(width, "0")` for literal
integer widths from 0 to 256. `String(x).length` counts decimal output
characters. Direct `x.toFixed(digits)` output rounds the exact binary value.
A literal precision from 0 to 100 or a conditional integer range guard
can establish that the call cannot raise a range error. An unchecked
precision requires an error effect and is rejected by Osnova.
String length and `charCodeAt(i)` on command-line arguments use UTF-16
code units for valid UTF-8. Run `python3 tests/text_reference.py` for
optional comparisons with Node.
Ordering and strict comparisons between arguments use UTF-16 order.
An array literal of argument values can be printed with `.join(",")`
or `.sort().join(",")`. Missing arguments sort last and join as empty fields.
Argument strings support `indexOf`, `includes`, `startsWith` and `endsWith`
with a single constant text operand. Direct output also supports Unicode 17
`toUpperCase()`, two-index `slice` and `split(nonemptyLiteral).join(separator)`.
Slicing through a surrogate pair prints the replacement character.
`substring(start, end)` on an argument accepts numeric indices known only
at run time, `undefined` and omitted indices. Both are truncated, clamped
to the length and swapped if the start exceeds the end. A `const` can hold
the result, a sole `console.log` argument prints it, and `length` and
`charCodeAt(i)` read its UTF-16 units without losing half of a pair. Other
uses of the result are rejected, including concatenation and comparison.
Run `python3 tests/substring.py` for comparisons with Node.
A missing argument raises the error before the operands of the method call
run. Inside `?:`, `&&` and `||`, `charCodeAt` and the four searches run only
when the program selects them. Run `python3 tests/text_effects.py` for
comparisons with Node.
A literal string's `repeat(n).length` uses checked length arithmetic.
Run `python3 tests/text_order.py --wine` to compare Linux and Windows
output with Node, including supplementary characters and missing inputs.

Missing arguments compare equal to `undefined`. Reading their length
raises `InputError::TypeError`.

Straight-line code can reassign initialized `let` bindings and existing
fields of plain object literals. Aliases share updates. Numeric assignments
support `+=`, `-=`, `*=` and `/=` as standalone statements.
A numeric `let` without an initializer can be read with `??` and a simple
numeric fallback. A separate presence bit preserves zero and NaN.
Assignments to numeric function parameters update local copies.

Programs with command-line input can allocate dense numeric array literals
and `Float32Array` instances from a numeric literal array or a literal length up to 65536.
They support `.length`, indexed reads and standalone indexed assignments.
A binary32 store rounds before the next read. Zero-based counted loops
can index these arrays with their counter, including a positive literal
stride. Nested counters support row-major indexing with a positive integer
literal width (for example `i * 3 + j`). Core checks array bounds at the
original JavaScript access. For lookup tables, a nonnegative guard that
excludes NaN, followed by `Math.floor` and an upper clamp, can prove an
index range. Literal positive offsets are checked against the same array
length. A top-level function can read a global numeric array constant
declared after the function if the array is initialized before the call.
`Float32Array.fill(value)` rounds once and fills the whole array.
A sole `console.log(xs.join(separator))` argument streams a numeric array
with a string separator. Empty arrays print just a newline.
Dense numeric arrays support `slice()`, `slice(start)` and
`slice(start, end)` with numeric bounds or `undefined`. The start and
end are truncated toward zero before resolving negative indices. The
copy has its own storage. `concat(other)` copies two numeric arrays and
`reverse()` reverses a numeric array in place.
`at(index)` reads a numeric array at a numeric index known only at run
time. The fraction of the index goes first, `NaN` and an omitted index
select position 0, and a negative index counts from the end. Outside the
array the result is `undefined` and nothing is loaded. Use `??` with a
number or a name, compare with `undefined` or print the result as a sole
`console.log` argument. Arithmetic on an unchecked result is rejected.
Run `python3 tests/array_at.py` for comparisons with Node.

Lists of records support shallow copies with omitted or literal numeric
bounds. Reversing the copy preserves the original order. Both lists
refer to the same records. A fresh copy can also be sorted by a scaled
numeric field difference, as in `items.slice().sort((p,q) => (p.h-q.h)*a)`.
The translator records the stable sort decisions and can apply them to
a text field projection such as `sorted.map((x) => x.name).join(",")`
in a log statement. The number of comparisons grows quadratically.
Run `python3 tests/array_slice.py` for comparisons with Node.

A `for` loop with a proven number of turns supports `break` and `continue`
without a label, at any depth of `if`, `else` and blocks. Each one belongs to
the closest loop. The counter update runs exactly once after `continue` and
never after `break`, and skipped code has no effects. The Core loop keeps its
bound, so the turns after a `break` still count toward the work limit of
Osnova. Jumps to labels, `break` and `continue` in `while` and `for...of`,
and their use in loops without a proven number of turns end with an
`[unsupported]` message. Counters can also go down with
`i--` or `i -= step`, as in `for (let i = 9; i >= 0; i--)`. The start is an
integer literal or a name with an upper clamp, and the end is a nonnegative
integer literal. A counter that starts at a literal can index arrays.
Use distinct names for nested loop counters. A shared name can prevent
the compiler from proving the bound. Write an empty first arm as `{}`
because the compiler rejects `if (condition) ; else ...`.
Run `python3 tests/loop_control.py` for comparisons with Node.

The [ring buffer](tests/conformance/20-collections/ring-buffer.mjs)
uses a cursor initialized to an integer in `[0, N)`. When every write is
`pos = (pos + step) % N` with a nonnegative integer literal step and
the same positive integer literal modulus, the compiler checks the sum
stays within the safe integer range and preserves the bound for indexing.
The array length must still cover the resulting index range.
A directly preceding guard of the form
`if (!(Number.isInteger(n) && n >= 0 && n <= 64)) n = 64;` can establish
a bound for `new Float32Array(n)`. The compiler retains the runtime length.
The same guard can bound a [square byte grid](tests/conformance/20-collections/grid.mjs)
allocated with `new Uint8Array(n * n)`. Both zero-based counters must stay
strictly below the unchanged dimension. The compiler supports row-major
stores of nonnegative numeric literals, reads of `.length` and iteration
with `for...of`. It checks the converted index against the actual length
before each store. Run `python3 tests/grid.py` for comparisons with Node
and examples where the index proof fails.
Numeric arrays support `reduce((s, x) => s + x, initial)` with a numeric
initial value and conditional reads guarded by
`Number.isInteger(i) && i >= 0 && i < xs.length ? xs[i] : fallback`.
Numeric arrays also support `for (const x of xs)` and the guarded last
element read `xs.length > 0 ? xs[xs.length - 1] : fallback`.

A fresh empty array immediately followed by a counted loop can receive
one numeric `push` per iteration. For example, after bounding `n`,

```js
const xs = [];
for (let i = 0; i < n; i++) xs.push(i * i);
```

The compiler allocates the final length before the loop. The expression
must have no side effects and cannot inspect the growing array. A fractional
bound of 2.5 gives three elements. A literal range can also collect
`Number(process.argv[i])` starting at index 2. An unbounded allocation
is checked by Osnova at the `push` site.
Run `python3 tests/dynamic_arrays.py` for boundary and rejection cases.
Run `python3 tests/arrays_reference.py` for an optional comparison with Node.

Three more optional suites compare the compiled executables with Node.
Run `python3 tests/lowering_differential.py` for individual operations,
`python3 tests/combinations_differential.py` for combinations and
`python3 tests/semantics_differential.py` for lexical scope, evaluation
order and collections. They compile each program once with an empty
`PATH` for the frontend and compare output and exit status across inputs.

Maps support up to 64 distinct literal string keys with numeric values.
Use `new Map()` or initialize from literal pairs such as `[["a", 1]]`.
A map can have up to 64 distinct literal keys of up to 256 UTF-8 bytes each.
A standalone `m.set("a", n)` can update a key conditionally. Reads with
`has` and `get` accept a string or command-line argument. Check a result
with `v === undefined ? fallback : v * 10` or use `m.get(key) ?? 0`.
An absent key and a stored zero are distinct. Replacing a value keeps
`size` unchanged. Queries scan the known keys in the generated code.

A numeric array literal of up to 32 elements can be printed with
`console.log([a, b, c].join(","))`. The literal may first be sorted with
a pure difference such as `(x, y) => x - y` or
`(x, y) => (x % n) - (y % n)`, including reversed operands.
The compiler emits stable insertion sort and computes each remainder once.
The generated comparisons grow quadratically. Named arrays, arbitrary
callbacks and saving the joined string are outside this subset.

Numeric sets support `new Set()`, a numeric array literal as initializer,
standalone `add(value)` statements, `has(value)` and `size`. Insertions must
be unconditional and outside loops and functions. Queries consider up to
64 insertions, including duplicates, within the translation budget.
Membership uses SameValueZero, so NaN matches itself and both zeros match.
Membership tests compare against each insertion. Size compares each pair.

Straight-line lists support single-element `push`, `pop`, `shift`, literal
indices and iteration over records. Membership must be known during
translation. Element values can depend on input. An unguarded removal
from an empty list is rejected.

A [guarded queue](tests/conformance/20-collections/queue-drained-by-time.mjs)
can consume a prefix of a private list of record literals at runtime.
The loop tests `queue.length && queue[0].at <= cutoff` and starts its body
with a single `const { at, key } = queue.shift()`. The compiler emits one
nested condition per record. The first failed test returns the remaining
length. An empty suffix returns zero without reading a record.
Only numeric shorthand fields and straight-line updates are supported
here. After the loop, only `.length` can observe the queue.
Run `python3 tests/drain.py` for empty, unordered and exhausted queues.

For a nonempty list of up to 64 records, pure expression arrows can
filter by a boolean, project a text field from the result for immediate
`join` output, or reduce the original records to a number with a numeric
literal seed. A filter stores one decision per source element and counts
the selected prefix. Reading its length and printing the projection reuse
those decisions and preserve the original order.

A counted `while (items.length > 0 && frames < limit)` can replace a fresh
instance list with `items.filter((item) => item.update())` before the
unconditional counter increment. The limit must be a positive integer
literal. The zero-argument method can update numeric fields on `this`
and return a boolean comparison. Each surviving position calls the method
once per pass in source order. Repeated references share the same fields
but have separate membership flags. Only the resulting length is exposed.
Run `python3 tests/entities.py` to compare with Node.

A counted `for` loop can fill an empty list with one record literal per turn,
as in the [object pool](tests/conformance/22-patterns/object-pool.mjs):

```js
const pool = [];
for (let i = 0; i < 4; i++) pool.push({ alive: false, x: 0 });
```

The loop bound gives the capacity. It can be a literal, the name of a `const`
literal or a variable below a guard such as `if (!(n >= 0 && n <= 8)) n = 8;`.
Each record has its own number and boolean fields, and all records have the
same fields. After the loop the length is fixed.

Use `for (const p of pool)`, `pool[i].x`, `const p = pool[i]` or a function
argument to reach a record. All names of a record share its fields. A function
can return a number or a boolean from a `for...of` loop over the list. The
turns after this return have no effect. Osnova reports `A4` for a field of
`pool[i]` when the index is not proven to be below the length.
Run `python3 tests/object_pool.py` to compare with Node and to check the
rejected programs.

Record searches support `some`, `every`, `findIndex` and a guarded text
read such as `hit ? hit.name : "none"` after `find`. The selectors can
evaluate all predicates, so calls and mutations inside these arrows are
rejected. Numeric literals in an array can be mixed with numeric
expressions for `includes` and `indexOf`. Only `includes` matches NaN.

`xs.lastIndexOf(value, start)` searches a dense numeric array from the end.
The value and the start can be known only at run time. The fraction of the
start goes first, and a negative start counts from the end. An omitted start
selects the last index, but an explicit `undefined` or NaN selects index 0.
Both zeros are equal and NaN matches nothing. Arrays of texts or records,
`Float32Array`, arrays with holes and arrays that grow after the literal
are rejected. Run `python3 tests/array_last_index.py` to compare with Node.

A nonempty array of up to 64 text literals also supports one checked
`splice(i, 1)` statement followed by `length` or direct `join` output.
The condition must check that the same index is an integer in range.

Run `python3 tests/runtime_arrays.py` and `python3 tests/runtime_sequences.py`
for the supported and rejected cases. The optional
`python3 tests/vectors_reference.py` compares the vector examples,
bike simulation and text switches with Node.

A top-level `const` arrow can take up to 16 simple parameters. Supported
bodies include a scalar expression, a log call, or a block with local
bindings and a final return. Call the arrow by name after initialization.
Recursion and `async` arrows are unsupported on this runtime path.
Run `python3 tests/arrow_calls.py` to compare with Node.

A direct function call can pass a final arrow argument to a parameter
used only in optional call statements such as `onDone?.(stars);`.
The caller can omit the callback or pass `undefined` or `null`. In each case
the arguments of the optional call are skipped. A supplied arrow can
assign to a captured numeric variable. The callback result is discarded.
Run `python3 tests/optional_callback.py` to check argument effects against Node.

An object can hold initially empty handler lists. An unconditional
top-level `listeners.start.push(() => state.x++)` registers a zero-argument
arrow. Dispatch can select a list with a chain of conditional expressions
ending in `[]`, then invoke the entries with `for (const f of list) f();`.
Each handler updates a captured numeric cell in registration order.
Registration itself leaves the cell untouched. Calls in later selection
predicates, calls inside handlers and
changes to a list during dispatch are unsupported.
Run `python3 tests/event_handlers.py` to compare with Node.

The runtime supports strict equality and inequality for numbers, booleans,
text and missing arguments. Both operands are evaluated once, in source
order. Run `python3 tests/strict_comparison.py` to compare with Node,
including NaN, signed zeros and missing values.

`Object.is(a, b)` compares proven numbers, booleans, text, `undefined` and
`null`. NaN equals NaN, and `0` differs from `-0`. Values of different types
are never converted. Both arguments are evaluated once, in source order. With
command-line input and in exported functions, the call needs exactly two
arguments, and objects, lists and functions are rejected because their
identity is not proven. `===` and `!==` keep their own rules. Run
`python3 tests/object_is.py` to compare with Node.

Functions may end in a string `switch` with literal cases, one numeric literal
or numeric record field returned per arm, and a final default.

For binary search on a fixed numeric array, the compiler recognizes
consecutive declarations of the array and the two endpoints, initialized
to zero and `array.length - 1`. The loop tests `high - low > 1`, computes
`const mid = (low + high) >> 1`, and replaces one endpoint with `mid`
in each branch. The maximum remaining distance halves, rounded up.
The [binary search example](tests/conformance/20-collections/binary-search.mjs)
needs at most three iterations for eight elements.

A function scanning a numeric array from index zero can return the first
matching index from a terminal `if` in the loop and return `-1` on a miss.
Only the prefix up to the first match evaluates the predicate. A caller
can use `i >= 0 ? xs[i] : fallback` with that result and the same array.
The runtime also supports mutable text states, strict equality with
string literals and comparison of a command-line argument's indexed
UTF-16 unit with an ASCII character in a length-bounded loop.

Runtime control flow supports blocks, `if` with optional `else`, `while`
and `for` with a postfix increment or a positive integer literal step (`i += 3`). Numeric and boolean mutable bindings
in control flow use Core cells. The loop tests its condition every turn
and performs the increment after the body. Counted loops with a proven
literal or clamped upper bound use a finite Core range. Other loops
declare Busy alongside Div and require explicit `--allow-busy` in Osnova.
Generated loops contain no synthetic suspension points.
A loop may also read `Number(process.argv[i])` when the counter is proven
to stay in the supported argument range. Standalone postfix increments
are supported on mutable numeric variables. A `while` loop with a fresh
zero-based guard, a literal upper bound in the final AND condition and an
unconditional final increment can use a bounded Core loop.
Boolean `&&` and `||` and numeric conditional expressions currently require
safe-to-evaluate operands or the text operations `charCodeAt`, `indexOf`,
`includes`, `startsWith` and `endsWith`. Branches with conditional argument
length reads are supported in statement form.

Runtime declarations can bind several names in one `let` or `const`
statement. Initializers run from left to right. A read before the local
declaration is initialized cannot fall through to an outer variable.
The contextual word `as` is available as a local name.

Named numeric functions can return early from branches when all paths
return a compatible result. The compiler emits the remaining statements
only on paths that continue. Calls that return records or assembled
text preserve their results across later calls. For numeric defaults,
a missing argument selects the default and an empty argument remains
a string. Ordering a defaulted value against another command-line
argument compares two strings when both are present. When the numeric
default applies, the comparison converts the other argument to a number.

A parameter can destructure a record, as in
`function configure({ speed = 1, name = "rider" } = {})`. Functions and class
methods support this form, and arrow functions do not. A default applies
to an absent field and to `undefined`. It does not replace `0`, an empty
string or `null`. Each default runs only when its field needs it, from left
to right, and it can read earlier fields and parameters. A field can have
another local name, as in `{ speed: pace = 1 }`.

The argument must be a record whose fields the compiler knows. When a
command-line argument can be missing in a field, its default must be a
number, a string literal or simple arithmetic. The compiler rejects `null`,
nested patterns, rest elements, array patterns, and computed or quoted keys.
A call that gives `undefined` to a pattern without a default throws
`TypeError` in JavaScript, so the compiler rejects it. Run
`python3 tests/options.py` to compare these programs with Node.

Run `python3 tests/declaration_lists.py`, `python3 tests/early_returns.py`
and `python3 tests/call_results.py` for optional comparisons against Node.
These cases cover a subset of JavaScript. In particular, the translator
can reject a function with mixed return types or a missing return path.

The [measurement monitor](examples/measurements/monitor.mjs) combines four
modules to calculate running statistics, a trend and alarms for up to
32 values. Run `python3 tests/measurements.py --wine` on Linux to compare
both native targets with Node. Omit `--wine` for Linux alone.

The runtime translator emits a separate Core function for eligible
named declarations with scalar parameters, local constants, and a final
scalar return. Calls with the same argument types share that body.
A numeric function can call itself directly with the same argument
types. In these functions the translator keeps each numeric conditional
arm inside its branch. Osnova checks the resulting call and reports
unbounded recursion at the original JavaScript call site.

For a nonnegative integer argument with a proven upper bound, a function
that decrements by one to zero and adds a numeric literal on each return
can use a bounded fold. The initial result must also be a numeric literal.
This preserves rounding at each addition. An intervening assignment or
call invalidates the guard. Run `python3 tests/recursive_calls.py` to
check the source positions and compare bounded results with Node.
Add `--decode` to inspect the branches before checking the package.
This optional test uses rustc and the Osnova library in `OSNOVA_RELEASE`
(default `../osnova/target/release`).

Arguments are evaluated in source order. The translator can still expand
calls with other signatures, captures, nested calls or numeric defaults
at the call site. For simple classes with an explicit constructor, a method
returning arithmetic over instance fields can share one Core function.
Each call reads the current fields of its receiver and arguments. Other
supported methods expand at the call site. Numeric instance
fields use separate cells per construction. Methods can return `this`
and call other methods. Object literals also support concise methods
such as `inc() { this.n++; return this.n; }`. A direct call binds `this`
to the receiver, so aliases observe the same field updates. Detached
object methods are unsupported. Recursive method expansion, inheritance, and
dynamic method lookup are unsupported. The 4096-node translation budget
includes expanded function and method bodies.

A factory can return a zero-argument arrow such as
`return () => (total += step);`. Each factory call creates a separate
numeric cell. Aliases of the returned arrow share it. The update may
use `+=`, `-=`, `*=` or `/=` with a numeric literal or immutable operand.
Calls must occur on an unconditional path.

For ordinary base classes with only instance methods, `new C()` can
use the implicit constructor. A conditional can select between two
nonempty array literals of these instances for a `for...of` loop.
The condition is evaluated once. Only the chosen loop body runs.

Exception handling is limited to a single logged call inside `try` and
a `catch` that logs the caught error's `message`. The called function
must have a conditional `throw new Error("literal")` followed by a pure
numeric return. The translator emits conditional output. Shadowing
`Error`, extra handler statements and `finally` are unsupported.

Run `python3 tests/call_size.py` to [measure package growth](docs/reports/call-size.txt)
for one and 100 calls. The test builds and runs both variants of each
function. It checks the number of Core declarations and calls and
requires identical growth for the two different function bodies.

Runtime translation uses the compile command's 4096-node tree storage
and constant argument indices from 2 through 4096. Osnova provides
the arguments on Linux and Windows. The reader examines the first 4096
bytes including the executable path and accepts up to 256 bytes per
argument. An argument outside these limits appears missing. Numeric input accepts ASCII
whitespace, a sign, bounded decimal literals, infinity and unsigned
binary, octal and hexadecimal integers. Decimal inputs outside the
[reader limits](#closed-expressions) may yield NaN. See the
[runtime notes](runtime/README.md) for the link step and regeneration.

## Closed expressions

The closed-expression evaluator follows control flow in the syntax tree.
It supports boolean branches, simple counted loops with literal bounds,
dense array iteration, `break`, `continue` and early function returns
across nested loops. Direct calls accept up to 16 simple parameters.
Functions may call one another and themselves. A recursive call saves the
local slots of the active call and restores them on return. The evaluator
allows 128 nested recursive calls and 4096 saved nodes.

For closed inputs the evaluator can construct instances, call ordinary
and static methods, and evaluate instance getters and setters. Method
calls keep their receiver. A detached method reading a property of
`this` can instead produce an unhandled `TypeError` at that read.
The subset includes named base classes, leading `super(...)` calls,
`instanceof`, shared prototype data and numeric private fields in base
classes without subclasses. Class lookup is bounded to 16 levels and
64 members per class. These operations are folded during compilation.

For dense arrays, the evaluator supports numeric and boolean `join`,
`map`, boolean predicates in `filter`, and numeric `reduce` with an
explicit initial value. Callbacks are expression arrows with one or
two simple parameters. Their arithmetic and comparisons use the same
evaluation budget as the surrounding code. Numeric `sort` accepts
`(a, b) => a - b` and the reverse difference and updates the array in place.

Closed `Uint8Array`, `Uint16Array` and `Float32Array` constructors
accept a bounded integer length or a dense numeric array to copy.
Integer writes truncate and wrap to the element width. Float writes
round to binary32. A `subarray` shares storage with its source, including
through nested views. The evaluator handles one-argument `fill` and
`set(source, offset)` with an optional integer offset and overlapping
views. These rules require known inputs during compilation.

Dense arrays and ordinary records retain identity across aliases. For
example, after `const b = a`, writing `b.v = 5` also changes `a.v`.
A single spread such as `const b = { ...a }` copies the fields while
sharing nested objects. The evaluator supports static named fields,
dot reads, and simple assignments through a name. Slots can hold numbers,
booleans, arrays and records. Object literal accessors, computed keys
and replacing an object's prototype are outside this subset. The evaluator
allows 128 allocations in total across arrays, views, records, class instances
and prototype objects, 128 slots per object and 65,536 node visits.
These limits apply to compile-time evaluation. See the [conformance
report](docs/reports/conformance.txt) for unsupported cases.

Decimal literals use binary64 with ties to even. The bounded reader accepts
at most 64 bytes per literal and covers the binary64 exponent range,
including subnormal values. Underflow rounds to signed zero and overflow
to signed infinity.
The printer selects the shortest decimal in the rounding interval.
It preserves negative zero for console output. String concatenation
converts either zero to `0`. String literals with escapes are unsupported.
The scalar path handles addition, subtraction, multiplication, division,
strict numeric equality, less-than, unary minus and the Math functions
`round`, `floor` and `trunc`. Remainder accepts safe integers. Bitwise OR
and unsigned right shift require magnitudes below 2^53. Exponentiation
accepts integer bases and exponents from 0 to 64 when intermediate
products stay exact. Output must fit in 4095 bytes.

For simple straight-line lexical declarations, a direct read before
initialization or an assignment of a literal to a constant can establish
an unconditional JavaScript exception. The compiler emits the corresponding
`ReferenceError` or `TypeError` effect at the original use site. Osnova
checks that the effect is handled. The current module entry has no handler,
so checking and building these packages fail before execution. See
[scalar tests](tests/scalars.py) for the supported boundaries.

A separate integer subset accepts one function declaration followed by
a direct call inside `console.log`.

```js
function twice(x) { return x * 2; }
console.log(twice(21));
```

The declaration can precede or follow the call. The function can have up to 16 distinct simple parameters and one
return expression. Each parameter requires one argument. Defaults,
rest parameters, nested calls and captures are unsupported.
Arguments may be closed expressions built from nonnegative decimal
integers, addition, multiplication and parentheses. A parameter may also
receive a nested record of nonnegative decimal integer literals.

```js
function score(point, scale) {
    return (point.pos.x + point.pos.y) * scale;
}
console.log(score({pos: {x: 5, y: 2}}, 6));
```

Record keys must be distinct simple binding names within each record.
The compiler rejects `__proto__`, computed keys, empty records, missing
fields and nonnumeric leaves. Up to 256 total fields and 32 nesting levels
are supported. The compiler resolves each dot access during folding.
Only the resulting output and the Core program survive in the package.

Array arguments may be dense nonnegative decimal integer literals,
`new Uint16Array(...)` or `new Float32Array(...)`. A typed constructor
takes either a literal array or a zero-filled length up to 4095.
The closed grammar assumes standard constructors, rejects shadowing,
reduces unsigned 16-bit values modulo 65536 and limits float input to
integers up to 16777216 inclusive. Reads require a constant in-range
index or `.length`. See `tests/typed_score.js`.

The return expression can refer to any parameter multiple times. All arguments are evaluated
in source order, including unused ones. Every intermediate result must
be an exact JavaScript safe integer.
Compilation accepts up to 2 MiB of linked source and paths up to 256
bytes. The compiler folds the closed call before writing the package.
The function does not survive as a runtime function in this subset.
The compiler writes a self-contained Core v1 program with a checked byte count
and a direct write to standard output. The package uses no standard
library functions or imports. The compiler itself uses the standard
library for its own file and command-line operations.

## Runtime record projections

Two statement forms preserve the record in Core v1. The expression
statement discards its result, as in the original JavaScript.

```js
const point = {x: 40, y: 2};
point.y;
```

```js
function project(point) { return point.y; }
project({x: 40, y: 2});
```

The second form emits a separate function taking the record by value.
The frontend uses the existing Core struct representation, constructor,
field projection and direct call. No standard library or host operation
is required. The record must have 1 to 32 distinct simple keys and
nonnegative decimal safe integer literals. Nested runtime records,
mutation, multiple calls and returning the whole object are unsupported.
The `console.log` subset above still folds closed expressions.

```sh
target/osnovajs tests/projection.js target/projection.osnc
osnova print target/projection.osnc
osnova run target/projection.osnc
python3 tests/core_records.py
```

## Runtime record comparisons

A single arrow function can compare one field against a nonnegative
decimal safe integer literal. Predicate calls accept flat records with
1 to 32 fields. Each value must be a nonnegative decimal safe integer
literal or a boolean literal.

```js
const ok = (f) => f.sun >= 18;
console.log(ok({sun: 18}));
```

The supported numeric comparisons are `===`, `<`, `<=`, `>` and `>=`. The last two
reverse the operands of the existing Core v1 less-than operations.
The operators `&&` and `||` accept two boolean fields from the same
parameter. The conditional reads the right field only when needed.
The compiler checks both field types even if the left value is known.

```js
const ok = (f) => f.ferry && f.caught;
console.log(ok({ferry: true, caught: false}));
```

For a constant result, the arrow may take zero or one unused parameter.
Its body can be `true`, `false`, or `!` applied to a boolean or nonnegative
decimal safe integer literal. The call accepts no argument or one closed
record. The compiler validates even unused fields before folding the
call. Nested literal records are allowed here because the record does
not escape into the package.

```js
const always = () => !0;
console.log(always({enabled: true}));
```

The function returns a boolean. The entry wrapper uses an existing
conditional and host write to print `true` or `false` with a newline.
The package contains no standard library reference. The declaration
requires a parenthesized parameter and a terminating semicolon.

```sh
target/osnovajs tests/predicate.js target/predicate.osnc
osnova print target/predicate.osnc
osnova run target/predicate.osnc
python3 tests/predicates.py
python3 tests/logical.py
python3 tests/fixed.py
```

## Who checks a package?

1. `osnovajs input.js output.osnc` infers types, refinements, bounds and
   ownership facts where supported. It translates them into Core terms
   and explicit claims with source locations. It may fold closed, pure,
   terminating expressions with known inputs. Unsupported syntax, unknown
   facts, loss of numeric precision and compiler storage limits are
   frontend diagnostics.
2. `osnova check output.osnc` checks the claims. Osnova owns the axiom
   checks, including memory bounds, ownership, permissions and the
   execution budget. The frontend has no second interval solver or budget
   calculator. A well-formed package can fail verification. This is a
   normal outcome. Run `osnova build` for the chosen target only after
   checking the package. The commands remain separate.

Three additional standalone statement forms exercise this boundary. Each program
discards its result. A constant-sized `Uint8Array`, `Uint16Array` or `Float32Array` requires a valid index
in this strict subset. A synchronous empty counted loop has a literal
upper bound. A property read from a binding initialized to `null` requires
handling the absent case, for example with optional chaining. These are
narrow translations, with no general object or loop support yet.

```sh
./target/osnovajs tests/diagnostics/index.js target/index.osnc
osnova check target/index.osnc
```

The example intentionally fails in Osnova at `index.js:2:8`.
`check` and `build` reject over-budget work. For a finite bound above
the execution limit, `trust` reports the package diagnostic on stderr
while still issuing the certificate on stdout. Source paths in Core
are diagnostic labels and never grant permission to read source files.

## Compiler packages

[main.osn](src/main.osn) handles the CLI and coordinates compilation.
Build or test from the repository root with `src` as the package root.
Each subdirectory is an Osnova package. Its `pub` declarations are the
interface used by other packages through explicit `use` lists.

`osnova test src` includes the package tests. For the compiler certificate,
use `osnova trust --json src/main.osn`. Its test section covers only
the entry package. The lexer, syntax and OSNC tests live in their own
packages.

| Package | Responsibility |
|---|---|
| [numbers](src/numbers/number_text.osn) | Decimal parsing, formatting and bounded byte operations shared with the runtime |
| [diagnostics](src/diagnostics/diagnostics.osn) | Compile errors, source locations and messages |
| [lexer](src/lexer/lexer.osn) | Tokens, operators and module outlines |
| [syntax](src/syntax/nodes.osn) | Syntax nodes and shared tree traversal |
| [analysis](src/analysis/types.osn) | Bindings, types, calls, ownership constraints and module analysis |
| [fold](src/fold/fold.osn) | Evaluation of closed expressions and control flow |
| [modules](src/modules/link.osn) | Loading and linking of static ES modules |
| [resources](src/resources/library.osn) | Translation of GPU resources to linear Core values and effects |
| [lower](src/lower/lower.osn) | Translation of runtime expressions, statements and exports to Core |
| [osnc](src/osnc/package.osn) | Binary encoding of Core values and packages |
| [core](src/core/code.osn) | Typed construction of Core steps: names, blocks, loops and positions of a fragment |

## Build and run

Use an Osnova compiler that includes the nested return fix from
`6d84cf6`. Earlier parsers can continue past a successful return in
an `if … else if` chain and reject a valid constant predicate.

```sh
osnova test src
osnova build --forbid-busy -o osnovajs src
./osnovajs tests/add.js example.osnc
osnova trust --json example.osnc
osnova build --target linux -o example example.osnc
osnova build --target windows -o example.exe example.osnc
./example
```

Both builds use the same package. The expected output is `3` followed
by a newline. The current example issues one write and does not retry
a short write. The frontend runs no JavaScript and starts no subprocesses.
Osnova checks the package independently before building the executable.

## Inspect a module

Run `./osnovajs --sizes main.mjs` to measure the entry file, linked text,
token table and syntax tree in bytes. The last two measurements describe
the linked text. A token takes 8 bytes and a syntax node takes 16.
`./osnovajs --linked main.mjs` writes the exact linked text, including
source markers. For a single file without imports or re-exports it writes
the original bytes. The other inspectors below read a single file.

The compiler measures files before reading them into buffers and rejects
a size change between passes. It uses the same lexer, parser and linker
operations to count bytes and write data. The entry file and linked text
each have a 2 MiB limit. Translation accepts up to 4096 syntax nodes.
Older translations that read the token table directly also have a
4096-token limit. The diagnostic reports the required count and points
to the first item over the limit.
Run `python3 tests/source_sizes.py` to check the measurements against
the emitted data, including UTF-8 and multi-module inputs.

```sh
./osnovajs --tokens tests/module.js > tokens.bin
./osnovajs --outline tests/module.js > statements.bin
od -An -tu4 statements.bin
```

Each record contains two little-endian u32 byte offsets in the original
source. The first is inclusive and the second exclusive. Tokens exclude
comments and whitespace. The outline groups top-level statements with
explicit semicolons and block declarations. It does not check statement
grammar or produce a full AST. Regular expression detection uses lexical
context and identifiers are ASCII. The outline requires explicit
terminators. The node inspector handles a subset of automatic semicolon
insertion, including line breaks inside comments and restricted returns. Inspection accepts 2 MiB of source, 262144 tokens, 65536
statements and 1024 nested delimiters.

The optional reference in `tests/three.core.sha256` uses the unmodified
`build/three.core.js` from three 0.186.0. OXC 0.137.0 parsed it as an ES
module with TokensParserConfig. The reference records are the spans of
170996 nonempty tokens and 856 nodes in program.body. To check a local
copy, place it in the current directory as `three.core.js` and run

```sh
./osnovajs --tokens three.core.js > tokens.bin
./osnovajs --outline three.core.js > statements.bin
sha256sum -c tests/three.core.sha256
```

## Experimental syntax nodes

Run `./osnovajs --nodes tests/module.js > nodes.bin` to inspect the
partial tree. The command does not validate all JavaScript syntax.
The compiler supports a subset of the syntax recognized by this command.

Records are four little-endian u32 values in postorder. The fields are
kind, start byte, exclusive end byte and first descendant record index.
A leaf stores its own index. Starting immediately before a parent, walk
backwards to the preceding sibling by subtracting one from each child's
first descendant index. Stop at the parent's subtree boundary.

| ID | Kind | ID | Kind |
|---:|---|---:|---|
| 1 | Program | 40 | ExportNamedDeclaration |
| 2 | IdentifierReference | 41 | ImportSpecifier |
| 3 | IdentifierName | 42 | ExportSpecifier |
| 4 | ThisExpression | 43 | ObjectPattern |
| 5 | BooleanLiteral | 44 | BindingProperty |
| 6 | NullLiteral | 45 | StaticBlock |
| 7 | Super | 46 | ArrayPattern |
| 8 | BindingIdentifier | 47 | IfStatement |
| 9 | NumericLiteral | 48 | ForStatement |
| 10 | StringLiteral | 49 | ForInStatement |
| 11 | ParenthesizedExpression | 50 | ForOfStatement |
| 12 | CallExpression | 51 | WhileStatement |
| 13 | ComputedMemberExpression | 52 | BreakStatement |
| 14 | ArrayExpression | 53 | ContinueStatement |
| 15 | NewExpression | 54 | ThrowStatement |
| 16 | ObjectExpression | 55 | SequenceExpression |
| 17 | FunctionBody | 56 | TemplateElement |
| 18 | BlockStatement | 57 | TemplateLiteral |
| 19 | FormalParameters | 58 | SwitchStatement |
| 20 | RegExpLiteral | 59 | SwitchCase |
| 21 | StaticMemberExpression | 60 | TryStatement |
| 22 | FormalParameter | 61 | CatchClause |
| 23 | VariableDeclaration | 62 | DoWhileStatement |
| 24 | VariableDeclarator | 63 | SpreadElement |
| 25 | ReturnStatement | 64 | CatchParameter |
| 26 | BinaryExpression | 65 | ChainExpression |
| 27 | AssignmentExpression | 66 | AwaitExpression |
| 28 | LogicalExpression | 67 | YieldExpression |
| 29 | UnaryExpression | 68 | AssignmentPattern |
| 30 | UpdateExpression | 69 | BindingRestElement |
| 31 | ConditionalExpression | 70 | FormalParameterRest |
| 32 | ExpressionStatement | 71 | PropertyDefinition |
| 33 | Function | 72 | ArrayAssignmentTarget |
| 34 | Class | 73 | ObjectAssignmentTarget |
| 35 | ClassBody | 74 | AssignmentTargetPropertyProperty |
| 36 | MethodDefinition | 75 | ImportNamespaceSpecifier |
| 37 | ArrowFunctionExpression | 76 | MetaProperty |
| 38 | ObjectProperty | 77 | LabelIdentifier |
| 39 | ImportDeclaration | 78 | LabeledStatement |
| | | 79 | ExportDefaultDeclaration |
| | | 80 | BigIntLiteral |
| | | 81 | Elision |
| | | 82 | PrivateIdentifier |
| | | 83 | PrivateFieldExpression |

The node buffer holds 262144 records including the root. The nesting and
operator stacks each hold 1024 entries. Input above 2097152 bytes fails
with sourceBytes. Exhausting nodeCount fails before any records are printed.

## Compare math functions from local sources

Set `GAME` to a trusted local game checkout with Three.js 0.186.0 installed.
Run this optional developer test with the compiler built in `target/osnovajs`
and Osnova on PATH. Omit `--game` to test only Three.js.

```sh
python3 tests/real_math.py --three "$GAME/node_modules/three" \
  --game "$GAME/src" --out target/real-math
```

The test extracts functions into the output directory, compiles each program
once with an empty PATH for osnovajs, and compares native results with Node.
For named exports it also checks the extraction against the original module.
The report in `target/real-math/results.json` lists unsupported programs
separately. Use `--minimum` to require a minimum number of exact matches
across programs. Differences fail the test by default, including rounding
differences in transcendental functions.

## Reproduce the syntax checks

The optional development tests require Python 3.10+ and a Rust toolchain
compatible with the locked OXC 0.137.0 dependencies. The compiler in
`src/` uses neither. From the repository root with Osnova on PATH, run

```sh
mkdir -p target
osnova build --forbid-busy -o target/osnovajs src
osnova test src
python3 tests/edges.py
python3 tests/modules.py
python3 tests/ownership.py
python3 tests/environment.py
python3 tests/folding.py
python3 tests/diagnostics.py
python3 tests/core_builder.py
cargo build --locked --manifest-path tests/oxc/Cargo.toml --target-dir target
python3 tests/compare.py --strict tests/operators.js tests/pattern.js tests/templates.js \
  tests/control.js tests/names.js tests/functions.js tests/targets.js tests/asi.js tests/slashes.js tests/exports.js tests/receivers.js tests/locals.js tests/flow.js tests/results.js tests/parameters.js tests/weighted.js tests/score.js tests/typed_score.js tests/typed_arrays.js tests/arrows.js tests/independent.js tests/record_shapes.js tests/record_bindings.js tests/numeric_results.js tests/fields.js tests/mixed.js tests/field_read.js tests/projection.js tests/predicate.js tests/logical.js tests/fixed.js
```

For a larger comparison supply local ES modules with distinct basenames.
The inputs below are external fixtures. Use Three.js 0.186.0 and set
`GAME` to the directory containing the game sources and node_modules.

```sh
python3 tests/compare.py --strict "$GAME"/src/*.js \
  "$GAME"/node_modules/three/build/three.core.js \
  "$GAME"/node_modules/three/build/three.module.js
osnova trust --json src/main.osn
```

Each run regenerates OXC visitor records under `target/refs`, checks
subtree boundaries, compares multisets of (kind, start, end), and writes
differences with byte columns to `target/mismatches.tsv`. The test also compares parent-child
edges by the kind and span of each endpoint and writes any differences
to `target/parent-mismatches.tsv`. Use `--strict` to fail on missing or
extra nodes or edges. The comparison does not check sibling order,
operator values or JavaScript semantics.

On three.core.js the current tree matches 142369 of 142369 records with
0 extras. A Linux x86-64 run took 0.19 seconds with 8860 KiB peak RSS.
The [compiler trust report](docs/trust.json) gives a Linux x86-64 stack
bound of 3225056 bytes, zero Grow and Busy, and finite per-region bounds.
The Windows x86-64 bound is 3225056 bytes. The closed program evaluator
and export translator each allow up to 2048 nested traversal steps.
The code generator for programs with system effects measures each subtree
before emitting instructions. It allows up to 1024 nested generation steps
and reports `[capacity]` at the first node beyond that limit. A block and
its enclosing `if` each take one step. Siblings reuse the same stack space.
The following check keeps both compiler bounds below the 4 MiB reserved
in the Windows executable.

```sh
osnova trust --json src/main.osn > target/linux.json
osnova trust --json --target windows src/main.osn > target/windows.json
python3 tests/compiler_stack.py target/linux.json target/windows.json
```

RSS is a measurement on this input, not a proven total bound.

## Expression inventory

`--expression-types file.js ...` accepts the same explicit file list as
`--project-types`. It emits one binary byte per node, in the postorder
of `--nodes` for each input in argument order. Use the corresponding
node's UTF-8 byte interval to identify a position.

| Byte | Kind |
| --- | --- |
| 0 | Unknown or non-expression |
| 1–5 | Number, string, boolean, null, undefined respectively |
| 23, 24 | Array, record |
| 25, 26 | Function, class |

The solver builds parent links from the subtree boundaries. It links
reads to earlier initializers through up to 32 enclosing lexical scopes
and feeds initializer evidence into direct calls. Shadowing, writes
(including parenthesized targets in closures), collisions and dynamic
evaluation limit this inference. A nested `var` declaration blocks lookup
of an outer name throughout the containing function. The expression report also follows
assignment values, property names, member accesses, parentheses and
sequence results for up to 32 rounds. A callee must be callable on
successful invocation. This gives no guarantee that invocation succeeds.

The inventory also reads adjacent JSDoc comments. It recognizes a single
`number`, `string` or `boolean` in `@param`, `@return` and `@type` on a
direct assignment to `this.name` in an instance method. Optional parameter
annotations require a default. A `Function` annotation can contribute an
expression kind. Unions and array representations remain unresolved.
The solver checks independent evidence first, including individual
exact-arity calls to unambiguous top-level functions. Detected conflicts
produce a warning and disable the disputed annotation. Arbitrary writes
through aliases are outside this check. These annotations inform the
inventory only and do not authorize code generation.

The type of a function expression is distinct from its return type.
A noncomputed property declaration name denotes the initialized value,
as in TypeScript. Computed keys are expressions in their own right.
An object passed as a descriptor to `Object.defineProperties` does not
establish the type of the corresponding property.

## Function result inventory

```sh
./target/osnovajs --types tests/scalars.js
./target/osnovajs --project-types src/a.js src/b.js
python3 tests/type_report.py
python3 tests/project_types.py
python3 tests/project_parameters.py
python3 tests/number_facts.py
```

Project mode reads only the listed files and prints one group per file
in argument order. Named imports such as `import {count as size} from
"./a.js"` use an exact path and export name. A function declaration can
be exported directly or via a named alias. Return facts flow to the
importing files. Argument facts flow back to the exported functions.
Missing files in the import graph, unsupported imports and unseeded cycles
provide no evidence. The rounds continue until no fact changes. Each round
reads only the facts of the preceding round, so the order of the files
does not change the result. The limits are 32 paths of up to 255 bytes each,
2 MiB per file, 4 MiB of source and 8 MiB of node data in total.
The compiler does not resolve packages or follow imports on disk.
The import index compares both the module and the full export name
when two entries hash to the same slot.

An exported function gets parameter types from all its direct calls in the
listed files. The scan follows the aliases of imports and exports and
respects local names that shadow an import. Each argument position joins
separately. These cases leave the affected function without parameter types:

- An argument is missing, extra or spread.
- A file uses the function as a value or exports it again.
- No listed file imports one of its public names.
- A file loads the whole module: a default or namespace import, `export *`,
  a mixed import, a worker or a dynamic import.
- An import that matches no listed path uses the same public name.

A computed dynamic import or `eval` in any file has this effect on all
exported functions. The same restriction applies when a module specifier
contains a percent sign, backslash, ASCII space or C0 control character.
String decoding and URL normalization can change the file name. The types hold for the listed files only. List every
file that imports a module. The scan does not read import maps.
These facts do not extend the set of programs that the compiler accepts.

Each tab-separated row gives the source path, start and exclusive end
byte offsets, return type and classification. An unknown result has a
diagnostic in column five. Project mode appends one `offset=kind` column
for each inferred simple parameter, using the UTF-8 start of its name.
Missing positions remain unknown. For example, calls `f(1, false)` and
`f("x", true)` agree on a boolean second parameter. This agreement is
useful even when the first parameter prevents full body analysis.
A known result is marked `fully-typed`
only when the parameters, local bindings and body operands have type
evidence. The conservative scan can leave nested scopes, calls and control
flow in `result-only` even when their return types are known. The summary
counts both groups separately and includes the total across all functions.
Only `fully-typed` counts toward full type coverage. Neither classification
authorizes code generation.

This conservative inventory
handles closed scalar expressions and empty bodies. It also checks
module-local function declarations and top-level variable bindings of arrows
or anonymous function expressions with up to 16 simple parameters.
Expression-bodied arrows return the expression. A block that reaches
its end returns `undefined`. Exported bindings cannot rely on local calls alone.
For example, `--types tests/twice.js` reports `number` because the only
call supplies a numeric argument and the body multiplies it by two.

Straight-line bodies support one simple binding per `let` or `const`
declaration, assignment to a mutable local, scalar expressions, and early
return. The inventory visits direct statements in source order. It stops
at the first unsupported statement or unconditional return. It uses up
to 1024 statements per body and 256 local slots. Shadowing, collisions,
unresolved reads, compound assignments and unsupported control flow can
leave a result unknown. This analysis does not extend the compilation
grammar.

At one level of control flow, `if` and `else` start from the same
bindings. Only paths that continue contribute to the local types after
the branch. Return types must agree, including an implicit `undefined`
on fallthrough. A `while` loop or a counted `for` loop with a local
numeric counter and an increment or decrement must preserve the types
of the outer bindings at the back edge. This accounts for zero
iterations. Nested control flow, `break` and `continue` remain unresolved.
The inventory reports incompatible scalar results separately from an
unknown binding, including in conditional and logical expressions.

For standard `Float32Array` and `Uint16Array` constructors, the inventory
tracks lengths from small decimal literals or dense numeric arrays.
Imports, assignments, updates, shadowing, direct global access and
`eval` disable this inference for the module. This conservative subset
assumes unmodified standard globals. See `tests/typed_arrays.js`.

A function can receive up to 16 fresh record, array and scalar literals
in any order. It can also read a record or array bound in a single
declaration before its return. Every
direct call must agree on ordered field names, nested shapes, primitive
types and array lengths. For example, `p => p.pos.x + p.pos.y` can infer
a Number from `{pos:{x:1,y:2}}`. Each record supports up to 32 unique
identifier keys. Nonempty dense arrays support one primitive type,
constant decimal indices within bounds and `.length`. The literal and
return expression each have a 256-node limit. The record analysis rejects
calls, writes, computed field names, duplicate keys, `__proto__` and
returning the aggregate. Exports and escaping functions cannot use this
argument evidence. A local `const` literal can also be forwarded by an
immediate `return f(binding)` when these are the only two statements.
The callee must satisfy the same direct-call constraints. See
`tests/record_shapes.js` and `tests/record_bindings.js` for examples.

Scalar body analysis requires compatible argument types and arity
at each direct call and each recognized callback use. The
inventory propagates local arguments and return types through calls in
either declaration order. It stops when the index and known results stop
changing, with a limit of 129 passes including the first scan. Unknown
arguments, recursive cycles without evidence and longer chains may leave
the result unknown. Exports, escaping references, duplicate
bindings, hash collisions and reassignment disable direct argument inference.
The project inventory checks argument positions independently when the
callers agree on arity and use no spread arguments. The index has 65536 slots and compares up to 64 bytes
per name. A reference to `eval` disables this inference for the module.

For nested function declarations and locally bound arrows, the inventory
groups direct calls by lexical declaration. Two blocks can each declare
`f` and supply different argument types. This pass uses scalar arguments
from the first solve, with up to 16 simple parameters. It can keep one
position when another disagrees. A reference before the declaration,
an unresolved use of the same name, a write, an escape, spread arguments
or different argument counts can prevent inference. The resulting evidence
is used in the next solve. A known parameter and result alone do not prove
that all statements in the body are typed.

Callback evidence covers `map`, `forEach`, `filter` and `sort` on fresh
arrays of up to 256 homogeneous primitive literals. The first three
supply an element and a numeric index. Sort supplies two elements.
An unshadowed browser `requestAnimationFrame` supplies a numeric
timestamp. Callbacks can ignore trailing arguments. A conflicting direct
call or an escape to unknown code prevents a complete signature.

The inventory assumes standard, unmodified JavaScript intrinsics and browser APIs.
Recognized direct calls such as `Math.min` and `Math.exp` return a Number
on normal completion. Shadowing, writes to these methods or unrecognized
uses of the Math object disable this inference for the module. Imported
code is assumed to respect this contract. Direct object patterns such as
`const { sin: wave, max, PI: pi } = Math` supply the same evidence for
`wave(x)`, `max(a, b)` and the numeric constant `pi`. Lookup follows lexical
bindings and examines up to 32 properties from the end of each pattern.
A reassigned alias loses this evidence. No Math call is evaluated here.

Direct calls of `Number.isFinite`, `Number.isInteger`, `Number.isNaN` and
`Number.isSafeInteger` return a Boolean on normal completion.
`Number.MAX_SAFE_INTEGER` and `Number.MIN_SAFE_INTEGER` are Numbers.
A binding named `Number` disables these facts for its module. A possible
change of the global value disables them for every supplied module, before
or after the use. This covers a write or `delete` of one of these six names
on any object, a write to `Number`, a computed member and a reference that
escapes, such as `const N = Number` or `consume(Number)`. The same rules
apply to an escaping `globalThis`, `window`, `self`, `global` or
`x.constructor`, to `eval` and `Function`, and to a string literal with one
of the names. The module order has no effect. Calls of `Number`,
comparisons with it, `Number.EPSILON` and passing `Number.isInteger` as a
callback keep the facts. Object patterns such as
`const { isInteger } = Number` keep them too, but the alias has no fact.
A local `let` or `const` may hold `x.constructor` when its only reads
are strict comparisons and calls with `new`. The binding must be declared
directly in the function body. An assignment must discard its result.
Passing the binding to another function, returning it or accessing its
properties prevents this proof. The scan considers up to 16 aliases per
module and up to 4096 nodes per function body.
Code outside the supplied modules and names computed at run time are
outside this check.

A numeric literal in a `for` initializer can retain its Number kind across
direct increments and decrements. Other writes, including writes from
closures, invalidate that evidence. This does not establish a bound on
the iteration count. A reference to global `undefined` contributes its
own kind only if the module contains no binding named `undefined` and
no direct reference to `eval`.

Some operators determine a result type on normal completion even with
an unresolved operand. For example, `"item: " + render()` returns a
string if it completes. A comparison or logical negation yields a
Boolean. Numeric operations such as `x / 100` also produce a Number on
normal completion. Addition can concatenate strings and remains uncertain
in `x + 1`. The inventory can use these facts in a return expression
without inferring the type of `render` or authorizing its execution.
The report joins explicit returns across branches and includes
`undefined` when execution can reach the end. A throw closes a path.
A loop body can contribute returns even if the loop may run zero times.
An expression-bodied arrow contributes the type of its expression.
The categories `array` and `record` describe the outer kind only. They do
not establish lengths, element types or field layouts.
For example, `export function equal(a,b) { return a === b; }` reports
`boolean`. Callers can reuse this result without assuming types for the parameters.

For a fresh instance of a uniquely bound module-local class, the inventory
accepts declarations and class expressions directly assigned in top-level
variable declarations. A named expression keeps its inner name private.
The inventory can resolve primitive instance field initializers, up to 32 straight-line
constructor assignments from primitive literals or up to 16 simple
parameters supplied with literal arguments, and inherited fields through
default constructors. A no-argument method returning `this.field` is checked
at the fresh receiver call site. The method itself can still have other
receivers.

For a method with a scalar return expression reading `this` fields,
the analyzer can combine fresh receiver calls such as
`new Point(3).scale(2)`. Every construction must call that same method
immediately with compatible literal arguments. Extracting a method or
passing the receiver elsewhere invalidates that inference. A function
with one parameter can also receive `class:Point` when every call passes
a fresh instance from the same local declaration. In `return p.x`,
different constructor argument types can leave the field unresolved
while preserving the shared class identity.

The scan limits each class to 32 members and follows at most
eight classes. Static and computed fields, complex constructors, class
escapes, name collisions and shadowing can leave the result unknown.
These facts are local to the report. See `tests/fields.js`.

A field read such as `this.radius` requires a receiver contract. For
plain class methods with no parameters, a comparison with a Number has
a Boolean result on normal completion. Likewise, successful arithmetic
such as `this.time / 1000` yields a Number. Addition may concatenate
strings and arithmetic on two unknown fields may involve BigInts.
The inventory makes no claim that a field access or conversion is pure,
that it cannot throw, or that the field has a fixed layout. It is
experimental and never authorizes code generation.

After the corpus comparison, pass the same paths to
`python3 tests/type_report.py` to validate all function ranges against
OXC. The optional `--baseline FILE` checks for regressions in typed counts
and unknown function lines against a previous `types --json` inventory. On the two
Three.js modules the baseline is 22/1944 for core and 1/544 for module.
The current inventory reports 22 fully typed and 39 result-only functions
in core, and 1 fully typed and 4 result-only functions in module.
The legacy baseline compares the sum of the two groups.

## License

[MIT](LICENSE)

## Diagnose unknown functions

After building the compiler, run the optional inventory analysis on the
same sources. This tool consumes only `--nodes` and `--types` output.

```sh
python3 tests/blockers.py "$GAME"/src/*.js \
  "$GAME"/node_modules/three/build/three.core.js \
  "$GAME"/node_modules/three/build/three.module.js
```

Run `python3 tests/argument_sites.py "$GAME"/src/*.js` to count bare calls
and inspect single-argument syntax. An identifier can hold any value.
These counts do not establish binding identity or the type of the argument.

Add `--reasons` to group by the actual reason reported by the compiler
instead of the syntax categories below. This groups receiver field names
together and shows three sample file locations per diagnostic when available.

For a game-only report omit the two library paths. The report lists
the number of unresolved multi-statement bodies separately because the
number of statements is no longer itself a reason to stop.

The first column partitions unknown functions by the first obstacle in
a preorder walk of the body, excluding nested bodies. Parameter and bare
receiver requirements follow the body scan. The second counts functions
with only one detected category. It is an upper estimate of candidates,
since a field access can require a separate contract for the receiver.
The third counts every function containing the category. Examples give
up to three matching source locations per row.

## Optional type reference

Run from the repository root with a built `target/osnovajs`. The test
uses TypeScript 5.8.2 and optionally Playwright 1.53.2 with Chromium.
Install the test dependencies under the ignored target directory.

```sh
npm install --prefix target/reference-tools typescript@5.8.2 playwright@1.53.2
target/reference-tools/node_modules/.bin/playwright install chromium
NODE_PATH="$PWD/target/reference-tools/node_modules" node tests/type_reference.cjs "$GAME" --observe
```

To compare individual expressions after producing the reference, run

```sh
python3 tests/type_report.py --expressions target/type-reference \
  "$GAME"/src/*.js "$GAME"/node_modules/three/build/three.{core,module}.js
```

The test checks source hashes and joins exact byte ranges within each
file. Every reference entry counts, including ranges with no matching
node. Unmatched and ambiguous ranges are subsets of the unresolved
positions. `unverified` counts inferred kinds without a reference kind.
The comparison uses outer kinds for arrays, records and classes.
A disagreement fails the test. The [expression report](docs/reports/expressions.txt)
breaks down missing kinds by syntax and reference type for game and library
modules separately. The optional browser test reports array annotations
that also receive typed arrays. Observations never feed compiler inference.

Set `GAME` to the game checkout with installed Three.js. Omit
`--observe` for static analysis only. The optional browser pass uses
local files, starts a scenic ride and holds the accelerator for at
least 30 simulation ticks. It does not change the checkout.

The test writes expression triples (UTF-8 start, exclusive end, type)
and a function inventory under `target/type-reference/`. The comparison
joins each emitted function span to a TypeScript signature. Methods may
start at the opening parenthesis. Any unmatched span fails the test.
The report separates function results from parameter evidence.
`inferred-all` counts all statically inferred parameters. `inferred-observed`
counts those also sampled by the browser. The last two columns partition
that intersection by agreement with every observed category. To track
previously unresolved game functions with a single observed kind for
each parameter, pass `--baseline=PATH` with a saved comparison.json from
an earlier observation of the same sources.

An agreement requires the inferred result to match every known
reference kind. Array and record comparisons use the outer category only. A conflict requires a known result and a different
reference. A result or parameter conflict makes the comparison exit with
status 1 after writing the report. An array annotation warning alone does
not change the exit status. Missing means only the reference knows. No-reference rows
are excluded from all three counts. TypeScript any, void and ambiguous
unions do not establish a result. The browser samples up to 128
entries and explicit result values per function. It records bound
identifier parameters after defaults, skips destructured arguments,
and samples at most 16 elements per array on first inspection. Object
shapes use own enumerable names. Observations are evidence for tests,
never assumptions for compilation. The exact coverage can vary by run.
