# Conformance examples

Each file in this directory is a small JavaScript program that asks one
question about the compiler. The first lines of the file state the
expected answer. The examples are the reference for what `osnovajs` and
Osnova must do with JavaScript. They do not describe what the tools do
today.

The owner of the project writes and changes the expectations. A change
to the compiler never changes an expectation. When an example and the
compiler disagree, report the example and the reason, and leave the
header as it is.

## Two principles

1. An accepted program prints exactly what Node.js prints for the same
   file.
2. A program is rejected when it reads something that is not there, or
   when Osnova cannot prove one of its axioms. JavaScript often defines
   a result for such a program, for example `undefined` or `NaN`. The
   compiler still rejects it.

The second principle is a decision of the project, and some of its
cases are still open. Each open case has a `decision:` line.

## Header

```text
// aspect: arrays
// expect: run
// stdout: 20
// stdout: 3
```

| Line | Meaning |
|---|---|
| `aspect:` | The part of the compiler that the example tests. |
| `expect: run` | `osnovajs` writes a package, `osnova build` accepts it, and the program prints the `stdout:` lines. |
| `expect: accept` | `osnovajs` writes a package and `osnova check` accepts it. The file exports functions and has no output. |
| `expect: reject TOOL CODE` | No program is produced. `TOOL` names who reports the error. `CODE` names the kind of error. |
| `stdout:` | One line of output. The lines come from Node.js. |
| `args:` | The command-line arguments of the compiled program. The compiler never sees them. |
| `env:` | The contract of the environment that the example needs: `gl`, `timers`, `clock`, `random` or `args`. |
| `rights:` | Everything the program may ask of the system, as `osnova trust` reports it. |
| `note:` | Why the expectation holds. |
| `decision: open` | The expectation is a recommendation. The owner has not decided yet. |

For a rejection, the line that must appear in the diagnostic ends with
`//!`. The diagnostic names the JavaScript file and that line.

`TOOL` is one of three words:

- `osnovajs`: the compiler cannot infer a type or a fact, or the
  construct is not supported. `CODE` is `infer`, `unsupported` or
  `syntax`.
- `osnova`: an axiom does not hold. `CODE` is the axiom: `A1` for a
  value that must be used exactly once, `A3` for a failure that nobody
  handles, `A4` for bounds, memory and work.
- `either`: both tools can reasonably report the error. `CODE` is the
  axiom when the error is one, and `-` otherwise.

`osnovajs` infers and translates. Osnova checks. An example with
`osnova` fails when `osnovajs` reports the axiom by itself.

## Input at run time

A closed program has no input, so a compiler can evaluate it completely
and emit only the output. Such a compiler passes every closed `run`
example and still cannot translate a program. The examples in the
directories from `16-input` to `22-patterns` read `process.argv`, and
the `accept` examples export functions with unknown arguments. They
pass only when the compiler emits code that computes at run time.

The runner compiles each example that has `args` in its `env:` line
once, without the arguments, and then runs the program with the
`args:` line.

The report gives two totals: all examples, and the examples that need
code at run time. The second total is the `accept` examples together
with every example that has `args` in its `env:` line.

| Directory | What it asks |
|---|---|
| `16-input` | The basic forms with one or two arguments. |
| `17-math` | The functions of `Math` and the integer conversions. Every result matches Node.js bit for bit. |
| `18-vectors` | Vector, matrix and quaternion code in the style of a 3D library. |
| `19-text` | Formatting of numbers and the methods of strings. |
| `20-collections` | Arrays of records, maps, sets, a ring buffer, a queue and a binary search. |
| `21-simulation` | Fixed-step integration, an accumulator, a state machine and table lookup. |
| `22-patterns` | Event handlers, entities, an object pool, options with defaults and timers. |

## Twins

Most rejected examples have a twin that differs in one line and is
accepted. Some examples have a twin with every name changed. A compiler
that recognises a name or a single shape passes one of them and fails
the other.

## Check the expectations

```sh
python3 tests/conformance/verify_node.py
```

The script parses every file with Node.js, runs every `expect: run`
file, and compares the output with the `stdout:` lines. It does not run
the compiler. Examples with `env: gl` define functions only and are not
executed.

## Report

A runner for the compiler prints one line for each aspect with four
numbers: examples, passed, failed, and not yet supported. It prints the
failed examples by path. The total of passed examples is the measure of
progress of the compiler.

## Open decisions

| Example | Question |
|---|---|
| `03-control/optional-result-used` | Is arithmetic on a value that can be `undefined` rejected? |
| `05-records/missing-field` | Is a read of a field that the record never has rejected? |
| `07-arrays/constant-index-outside` | Is a constant index outside the array rejected? |
| `09-missing-values/map-get-unchecked` | Same question as `optional-result-used`, for `Map.get`. |
| `13-ownership/buffer-not-released` | Does the contract of the environment use `end(...)`, so that Osnova releases the buffer by itself? |
| `13-ownership/released-on-one-path` | Same question as `buffer-not-released`. |
| `13-ownership/stored-and-still-used` | How does the translation represent one object that is kept in several places? |
| `14-budget/work-follows-the-input` | Can a suspension point inside a loop run another JavaScript callback? |
| `15-dynamic/delete-field` | Is `delete` rejected? |
| `15-dynamic/arguments-object` | Is `arguments` accepted when it does not escape? |
