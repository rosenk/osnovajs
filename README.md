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
| 1 | Program | 31 | ConditionalExpression |
| 2 | IdentifierReference | 32 | ExpressionStatement |
| 3 | IdentifierName | 33 | Function |
| 4 | ThisExpression | 34 | Class |
| 5 | BooleanLiteral | 35 | ClassBody |
| 6 | NullLiteral | 36 | MethodDefinition |
| 7 | Super | 37 | ArrowFunctionExpression |
| 8 | BindingIdentifier | 38 | ObjectProperty |
| 9 | NumericLiteral | 39 | ImportDeclaration |
| 10 | StringLiteral | 40 | ExportNamedDeclaration |
| 11 | ParenthesizedExpression | 41 | ImportSpecifier |
| 12 | CallExpression | 42 | ExportSpecifier |
| 13 | ComputedMemberExpression | 43 | ObjectPattern |
| 14 | ArrayExpression | 44 | BindingProperty |
| 15 | NewExpression | 45 | StaticBlock |
| 16 | ObjectExpression | 46 | ArrayPattern |
| 17 | FunctionBody | 47 | IfStatement |
| 18 | BlockStatement | 48 | ForStatement |
| 19 | FormalParameters | 49 | ForInStatement |
| 20 | RegExpLiteral | 50 | ForOfStatement |
| 21 | StaticMemberExpression | 51 | WhileStatement |
| 22 | FormalParameter | 52 | BreakStatement |
| 23 | VariableDeclaration | 53 | ContinueStatement |
| 24 | VariableDeclarator | 54 | ThrowStatement |
| 25 | ReturnStatement | 55 | SequenceExpression |
| 26 | BinaryExpression | 56 | TemplateElement |
| 27 | AssignmentExpression | 57 | TemplateLiteral |
| 28 | LogicalExpression | 58 | SwitchStatement |
| 29 | UnaryExpression | 59 | SwitchCase |
| 30 | UpdateExpression |  | |

The node buffer holds 262144 records including the root. The nesting and
operator stacks each hold 1024 entries. Input above 2097152 bytes fails
with sourceBytes. Exhausting nodeCount fails before any records are printed.

## Reproduce the syntax checks

The optional development tests require Python 3.10+ and a Rust toolchain
compatible with the locked OXC 0.137.0 dependencies. The compiler in
`src/` uses neither. From the repository root with Osnova on PATH, run

```sh
mkdir -p target
osnova build --forbid-busy -o target/osnovajs src
osnova test src
python3 tests/edges.py
cargo build --locked --manifest-path tests/oxc/Cargo.toml --target-dir target
python3 tests/compare.py --strict tests/operators.js tests/pattern.js tests/templates.js
```

For a larger comparison supply local ES modules with distinct basenames.
The inputs below are external fixtures. Use Three.js 0.186.0 and set
`GAME` to the directory containing the game sources and node_modules.

```sh
python3 tests/compare.py "$GAME"/src/*.js \
  "$GAME"/node_modules/three/build/three.core.js \
  "$GAME"/node_modules/three/build/three.module.js
osnova trust --json src
```

Each run regenerates OXC visitor records under `target/refs`, checks
subtree boundaries, compares multisets of (kind, start, end), and writes
differences with byte columns to `target/mismatches.tsv`. Use `--strict`
to fail on missing or extra nodes. Matching spans alone do not prove
that parent relationships or JavaScript semantics agree.

On three.core.js the current tree matches 141994 of 142369 records with
246 extras. A Linux x86-64 run took 0.13 seconds with 8708 KiB peak RSS.
The [compiler trust report](docs/trust.json) gives a stack bound of
6624 bytes, zero Grow and Busy, and an unknown region payload for
`ring`. RSS is a measurement on this input, not a proven total bound.

## License

[MIT](LICENSE)
