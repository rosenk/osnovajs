#!/usr/bin/env bash
set -eu
release="${OSNOVA_RELEASE:-../osnova/target/release}"
mkdir -p target
rm -f target/io.osnc
"$release/osnova" core -o target/io.osnc runtime/io.osn src/numbers/number_text.osn src/numbers/number_bytes.osn
rustc --edition 2024 runtime/pack.rs --extern osnova="$release/libosnova.rlib" -L "dependency=$release/deps" -o target/pack-io
target/pack-io
