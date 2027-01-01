# Compiler reports

The [compiler manual](../README.md) describes the supported JavaScript subset.
The inventories below measure static analysis coverage. A known type alone
does not establish that a function can be compiled.

| Question | Report |
| --- | --- |
| What bounds did Osnova verify for the compiler? | [Trust certificate](trust.json) |
| Do syntax nodes match OXC? | [Node counts](reports/nodes.txt) and [reference checksums](reports/oxc.sha256) |
| How many functions have known parameters and results? | [Counts per module](reports/types.txt) |
| Where does inference stop? | [Initial counts](reports/blockers-before.tsv), [current counts](reports/blockers.tsv), [diagnostics](reports/reasons.tsv) |
| What remains in the game modules? | [Call arguments](reports/game-arguments.tsv), [blockers](reports/game-blockers.tsv), [diagnostics](reports/game-reasons.tsv) |
| How does inference compare with independent evidence? | [Function comparisons over time](reports/type-reference.txt) and [expression counts](reports/expressions.txt) |

See the [syntax checks](../README.md#reproduce-the-syntax-checks),
[function diagnostics](../README.md#diagnose-unknown-functions) and
[optional type comparison](../README.md#optional-type-reference) for reproduction.
The [historical notes in Bulgarian](history.bg.md) record earlier milestones.

## JavaScript conformance

Run `python3 tests/conformance.py` from the repository root with the
compiler in `target/osnovajs` and Osnova on PATH. The runner builds and
executes native programs for output cases. It checks acceptance and
diagnostic ownership, code and marked source line for the other cases.
The `runtime` subtotal includes all `accept` cases and the entire
`16-input` directory. For executable input cases the runner blanks the
`args` and `stdout` lines before compilation, preserving line numbers.
It passes the arguments only to the native program. An `accept` case
checks the package without invoking its functions. A right in
a fixture header names a contract in `contracts/`. The runner expands it
into the system calls on the `host` line of the contract and compares
them with `osnova trust`. The separate
`python3 tests/exports.py` test calls an exported function with both
boolean arguments through a Core test entry.

`python3 tests/input.py` removes the fixture headers, compiles each input
program once and runs it with different arguments after deleting both
the source and the package. It also checks missing arguments, UTF-16
lengths, signed zero, non-decimal integers and rounding ties.
The optional `python3 tests/input_reference.py` compares a single compiled
program against Node on 54 input pairs.

A frontend limitation on a positive example counts as unsupported.
An incorrect rejection diagnostic counts as failed. The report groups
each rejection by the first mismatch in tool, code or source location.
Execution failures and output differences appear under `wrong output`.
Unsupported cases are grouped by diagnostic in descending frequency. Open decisions are
included in the total and shown separately. Only decided cases affect
the exit status. See the [fixtures](../tests/conformance/README.md),
[baseline](reports/conformance-before.txt) and [current report](reports/conformance.txt).

`python3 tests/programs.py` runs closed programs that the compiler evaluates
before Core, and checks invalid texts and the packages that Osnova refuses.
`python3 tests/functions.py` calls exported functions through a Core entry
and compares the bits of each result. Node gave the expected values of
both files. A package can be valid and still fail in Osnova: a constant
index outside an array gives A4, and an uncaught exception gives A3.

Use `python3 tests/scalars.py` for direct checks of binary64 output,
lexical scope, function hoisting and invalid inputs. The optional
`python3 tests/number_reference.py` compares 600 reproducibly generated
decimal literals with Node. Neither comparison is part of compilation.
