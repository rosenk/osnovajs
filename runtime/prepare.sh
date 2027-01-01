#!/usr/bin/env bash
set -eu
release="${OSNOVA_RELEASE:-../osnova/target/release}"
mkdir -p target
rm -f target/io.osnc target/io-busy.osnc
"$release/osnova" core -o target/io.osnc runtime/io.osn runtime/math.osn runtime/text.osn src/numbers/number_text.osn src/numbers/number_bytes.osn
# Ask Osnova to propagate Busy through the generated host handlers.
sed 's/{Div, HostIO, HostWait/{Div, Busy, HostIO, HostWait/' runtime/io.osn >target/io.osn
"$release/osnova" core -o target/io-busy.osnc target/io.osn runtime/math.osn runtime/text.osn src/numbers/number_text.osn src/numbers/number_bytes.osn
rustc --edition 2024 runtime/pack.rs --extern osnova="$release/libosnova.rlib" -L "dependency=$release/deps" -o target/pack-io
target/pack-io
