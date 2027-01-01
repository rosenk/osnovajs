"""Optional UTF-16 ordering comparisons against Node on Linux and Wine."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

inputs = [["ab-cd"], [""], ["a😀b"], ["😀😀😀"], ["Жßüﬃ"], ["--x--"], ["橋c-😀"], ["ab-cdcd"], ["𐐨"]]

pairs = [
    ["pear", "apple"], ["a", "ab"], ["ab", "a"], ["x", "x"], ["", ""],
    ["\U00010000", "\ue000"], ["\ue000", "\U00010000"], ["\ud7ff", "\U00010000"],
    ["x\U0010ffff", "x\uffff"], ["😀", "😃"], ["é", "e\u0301"], ["Ж", ""],
    ["a" * 254 + "x", "a" * 254 + "y"], [], ["a"],
]
with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    other = folder / "more.mjs"
    other.write_text("""
const x = process.argv[2]; const y = process.argv[3];
console.log(x <= y);
console.log(x > y);
console.log(x >= y);
console.log(x === y);
console.log([x, y, x].sort().join("|"));
console.log([y, x].join(""));
""")
    root = Path("tests/conformance/19-text")
    for source, cases in ((root / "comparison.mjs", pairs), (other, pairs), (root / "methods.mjs", inputs)):
        packet, exe = folder / "test.osnc", folder / "test"
        sp.run(["target/osnovajs", source, packet], check=True, env={"PATH": ""})
        sp.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        windows = exe.with_suffix(".exe")
        if "--wine" in sys.argv:
            sp.run(["osnova", "build", "--target", "windows", "--forbid-busy", "-o", windows, packet], check=True)
        for args in cases:
            want = sp.check_output(["node", source, *args])
            got = sp.check_output([exe, *args], timeout=5)
            assert got == want, (source, args, got, want)
            if "--wine" in sys.argv:
                win = sp.check_output(["wine", windows, *args], env={**os.environ,"WINEDEBUG":"-all"}, timeout=60)
                assert win == want, (source, args, win, want)
        print(source.name, len(cases), "text cases agree with Node")

    # Empty split needs a distinct UTF-16 implementation. Do not silently
    # substitute a byte split, especially inside a surrogate pair.
    other.write_text('const s = process.argv[2]; console.log(s.split("").join("-"));')
    bad = folder / "empty-split.osnc"
    rejected = sp.run(["target/osnovajs", other, bad], capture_output=True)
    assert rejected.returncode and not bad.exists()
    other.write_text('console.log("😀a".repeat(2.9).length); console.log("".repeat(3).length);')
    sp.run(["target/osnovajs", other, packet], check=True)
    sp.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    assert sp.check_output([exe]) == sp.check_output(["node", other])
