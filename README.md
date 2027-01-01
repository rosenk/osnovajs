# osnovajs

A static, strict-only JavaScript compiler targeting Osnova Core packages
(`.osnc`). The compiler is written in Osnova. It currently accepts one
`console.log(...)` statement containing a sum of nonnegative decimal
integers in the JavaScript safe integer range. Parentheses, comments
and whitespace between tokens are supported. Compilation accepts 4096
source bytes and paths up to 256 bytes.

The compiler folds the sum and formats it with a trailing newline.
It writes a self-contained Core v1 program with a checked byte count
and a direct write to standard output. The package uses no standard
library functions or imports. The compiler itself uses the standard
library for its own file and command-line operations.

## Build and run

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
context, identifiers are ASCII, and automatic semicolon insertion is
unsupported. Inspection accepts 2 MiB of source, 262144 tokens, 65536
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
Compilation still accepts only the constant sum subset described above.

Records are four little-endian u32 values in postorder. The fields are
kind, start byte, exclusive end byte and first descendant record index.
A leaf stores its own index. Starting immediately before a parent, walk
backwards to the preceding sibling by subtracting one from each child's
first descendant index. Stop at the parent's subtree boundary.

| ID | Kind | ID | Kind |
|---:|---|---:|---|
| 1 | Program | 14 | ArrayExpression |
| 2 | IdentifierReference | 15 | NewExpression |
| 3 | IdentifierName | 16 | ObjectExpression |
| 4 | ThisExpression | 17 | FunctionBody |
| 5 | BooleanLiteral | 18 | BlockStatement |
| 6 | NullLiteral | 19 | FormalParameters |
| 7 | Super | 20 | RegExpLiteral |
| 8 | BindingIdentifier | 21 | StaticMemberExpression |
| 9 | NumericLiteral | 22 | FormalParameter |
| 10 | StringLiteral | 23 | VariableDeclaration |
| 11 | ParenthesizedExpression | 24 | VariableDeclarator |
| 12 | CallExpression | 25 | ReturnStatement |
| 13 | ComputedMemberExpression | | |

On three.core.js 0.186.0 the first implementation matched 111580 of
142369 OXC visitor nodes by kind and byte range, with 827 extra records.
This comparison does not certify parent relationships. Binary operators,
function declarations, control flow and templates still lack complete
nodes. The scan took 0.08 seconds with 8448 KiB peak RSS on Linux x86-64.
The node buffer holds 262144 records including the root. A file above
2097152 bytes fails with sourceBytes. Exhausting nodeCount fails before
any records are printed.

The [compiler trust report](docs/trust.json) gives a stack bound of
3872 bytes, no Grow or Busy, and an unknown region payload for ring.
RSS is a measurement on this input, not a proven total memory bound.

## License

[MIT](LICENSE)
