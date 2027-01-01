# Command-line runtime

Build the compiler from the repository root. Osnova embeds the eleven
checked-in sections `io.0` through `io.10` in the compiler. JavaScript
compilation never opens the sections or starts another program. The
sections keep the maximum size of a single static constant bounded for
Osnova's analysis of work between suspension points.

The helpers in [io.osn](io.osn) and [math.osn](math.osn) share the decimal reader and
formatter with the compiler. The support code uses Osnova's argument
reader and host operations. Those implementations are compiled into the
package. The emitted program has local function IDs and needs no source
library lookup. Osnova supplies the same argument interface on Linux and Windows.

[pack.rs](pack.rs) is a maintainer tool. It decodes a checked Core program,
finds the helper IDs and reserves local variable IDs. It removes the
empty entry body and a unique source label, then records section lengths
and IDs in a private header. The header also locates the function count
and the start of the variable table, so the compiler can append function
declarations while keeping all runtime IDs stable. [The lowering pass](../src/lower/lower.osn) emits the
new body from the JavaScript tree and supplies the source filename.
The result is a standalone OSNC v1 program. The private header never
appears in it.

[text.osn](text.osn) uses the checked-in [uppercase table](uppercase.bin).
To regenerate that table, run `python3 runtime/uppercase.py` with Unicode
17.0.0 data. Each sorted ten-byte entry contains a three-byte little-endian
scalar, one byte of output length and six bytes of padded UTF-8 output.
Ordinary builds use the packed runtime sections directly.

To reproduce the sections after changing the helpers or shared number
code, use a release build of Osnova with its matching Rust library.
The default directory is `../osnova/target/release`. Set `OSNOVA_RELEASE`
to use a different build. From the repository root, run

```sh
bash runtime/prepare.sh
for i in 0 1 2 3 4 5 6 7 8 9 10; do cmp "target/io.$i" "runtime/io.$i"; done
```

To update the sections, copy the eleven generated files into `runtime/`,
rebuild the compiler and run `python3 tests/input.py`. The tests use the
ordinary Core checker and native backend.
