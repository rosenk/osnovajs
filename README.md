# osnovajs

A static, strict-only JavaScript compiler targeting Osnova Core packages
(`.osnc`). The compiler is written in Osnova. It currently accepts one
`console.log(...)` statement containing a sum of nonnegative decimal
integers in the JavaScript safe integer range. Input is limited to 4096
bytes and paths to 256 bytes. ES modules and general expressions are
future work.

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

## License

[MIT](LICENSE)
