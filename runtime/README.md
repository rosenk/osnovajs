# Command-line runtime

Build the compiler from the repository root. Osnova embeds the
checked-in sections `io.0`, `io.1` and so on in the compiler. JavaScript
compilation never opens the sections or starts another program.

[runtime_image.osn](../src/lower/runtime_image.osn) is generated together
with the sections. It states the exact size of the library and the exact
range of each section, and the compiler allocates that many bytes. Osnova
proves that the sections fill the image. A section of another length, a
missing section or an image of another size stops the build.

The generator derives the section count from the library size.
A section has at most 65536 bytes because a copy costs one
call per byte in Osnova's analysis of work between suspension points.

The helpers in [io.osn](io.osn) and [math.osn](math.osn) share the decimal reader,
the formatter and [Math.expm1](../src/numbers/expm1.osn) with the compiler. The support code uses Osnova's argument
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

After successful runtime lowering, [the package writer](../src/lower/packet.osn)
checks the full layout and prepares the source labels before opening the
output file. It writes the sections in order, without allocating a second
copy of the package. The first pass over the syntax tree measures both the
entry body and the standalone functions. A function temporarily occupies
the tail of the body before its bytes move to the function section. The
compiler records the highest offset before each rewind and allocates that
peak on the second pass. Only the final body length goes into the file.
The two passes must agree on peak space, final lengths, function count
and runtime flags. Neither pass runs JavaScript.

The working body can use up to 15 MiB. Initializing this array takes at
most 983040 steps at 16 bytes per step. The compiler pauses before and
after allocation. Functions, labels and the runtime have separate storage.
Other compilation paths have separate limits. Run `osnova test src` to
check the peak with an exact buffer and a buffer one byte too short.
Run `python3 tests/function_size.py` to check exact fits, short buffers
and the size bound for standalone functions.
Run `python3 tests/package_size.py` to check the writer and execute real
programs on both sides of the former 917504-byte package limit.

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
bash runtime/prepare.sh --check
```

This generates the sections in `target/` and fails if a checked-in file
differs, is missing or is no longer needed. To replace the checked-in
files after a change in the helpers, run

```sh
bash runtime/prepare.sh --update
python3 tests/runtime_sections.py --generate
```

Then rebuild the compiler and run `python3 tests/input.py`. Commit all
changed, new and deleted sections together with `runtime_image.osn`.
Without `--generate`, `tests/runtime_sections.py` needs no Rust and only
compares the sections with the loader.
