"""Optional Node comparison of one native program with many input pairs."""
import json
from pathlib import Path
import random
import subprocess
import tempfile

rng = random.Random(44)
cases = [[str(rng.randrange(-12345, 1234567) / 100), str(rng.randrange(-23456, 23456))]
         for _ in range(48)]
cases.extend([["0", "0"], ["3", "-0"], [".1", "-2.00"], ["+000123", "0x40"], ["abc", "3"], ["0o100", "0b11"]])
source = """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log((a + b) * 2);
console.log(a / b);
let n = a;
const item = {value: n, other: b};
let alias = item;
const saved = alias.value;
alias.value *= b;
n += item.value;
alias = {value: b};
alias.value -= a;
item.other = n;
item.other /= 2;
console.log(saved);
console.log(item.value);
console.log(item.other);
console.log(alias.value);
console.log(a > b ? "left" : "right");
"""
with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    src, packet, exe = folder / "example.js", folder / "example.osnc", folder / "example"
    src.write_text(source)
    subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    reference = """
    const pairs = JSON.parse(process.argv[1]);
    for (const pair of pairs) {
        process.argv = [process.execPath, "example.js", ...pair];
    """ + source + "}"
    expected = subprocess.check_output(["node", "-e", reference, json.dumps(cases)]).splitlines(keepends=True)
    assert len(expected) == 7 * len(cases)
    for i, args in enumerate(cases):
        want = b"".join(expected[7 * i:7 * i + 7])
        got = subprocess.check_output([exe, *args], timeout=5)
        assert got == want, (args, got, want)
print(len(cases), "runtime input pairs agree with Node")
