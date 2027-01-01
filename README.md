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

## License

[MIT](LICENSE)
