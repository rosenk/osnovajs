#!/usr/bin/env bash
# prepare.sh [--check|--update]: generate the runtime sections in target/,
# then compare them with the checked-in files or replace those files.
set -eu
mode="${1-}"
case "$mode" in ""|--check|--update) ;; *) echo "usage: bash runtime/prepare.sh [--check|--update]" >&2; exit 2;; esac
release="${OSNOVA_RELEASE:-../osnova/target/release}"
mkdir -p target
rm -f target/io.osnc target/io-busy.osnc target/io.[0-9]* target/runtime_image.osn
"$release/osnova" core -o target/io.osnc runtime/io.osn runtime/math.osn runtime/text.osn src/numbers/number_text.osn src/numbers/number_bytes.osn src/numbers/expm1.osn
# Ask Osnova to propagate Busy through the generated host handlers.
sed 's/{Div, HostIO, HostWait/{Div, Busy, HostIO, HostWait/' runtime/io.osn >target/io.osn
"$release/osnova" core -o target/io-busy.osnc target/io.osn runtime/math.osn runtime/text.osn src/numbers/number_text.osn src/numbers/number_bytes.osn src/numbers/expm1.osn
rustc --edition 2024 runtime/pack.rs --extern osnova="$release/libosnova.rlib" -L "dependency=$release/deps" -o target/pack-io
target/pack-io

if [ "$mode" = --update ]; then
    rm -f runtime/io.[0-9]*
    cp target/io.[0-9]* runtime/
    cp target/runtime_image.osn src/lower/runtime_image.osn
elif [ "$mode" = --check ]; then
    # Compare the names too: a section that is no longer needed is stale.
    diff <(cd target && ls io.[0-9]*) <(cd runtime && ls io.[0-9]*)
    for file in target/io.[0-9]*; do cmp "$file" "runtime/${file##*/}"; done
    cmp target/runtime_image.osn src/lower/runtime_image.osn
    echo "runtime sections are current"
fi
