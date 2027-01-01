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
