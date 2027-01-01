"""Optional Node comparison of native programs with many input pairs."""
import json
from pathlib import Path
import random
import subprocess
import tempfile

rng = random.Random(44)
cases = [[str(rng.randrange(-12345, 1234567) / 100), str(rng.randrange(-23456, 23456))]
         for _ in range(48)]
cases.extend([["0", "0"], ["3", "-0"], [".1", "-2.00"], ["+000123", "0x40"], ["abc", "3"], ["0o100", "0b11"]])
records = """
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
loops = """
let count = Number(process.argv[2]);
if (count > 8) count = 6;
let product = 2;
for (let j = 2; j < count; j++) { product *= j; }
if (product > 30) product -= 2;
console.log(product);
"""
aliases = """
const {sin: sine, cos, tan, PI, max, min} = Math;
const x = Number(process.argv[2]);
const y = Number(process.argv[3]);
console.log(sine(x * PI));
console.log(max(cos(y), min(x, y)));
console.log(Math.PI);
console.log(tan(x));
console.log(Math.tan(y));
"""
math = """
const x = Number(process.argv[2]);
const y = Number(process.argv[3]);
console.log(Math.trunc(x));
console.log(Math.round(x));
console.log(Math.ceil(x));
console.log(Math.floor(x));
console.log(Math.sign(x));
console.log(Math.abs(x));
console.log(Math.sqrt(x));
console.log(Number.isFinite(x));
console.log(Math.max(x, y, -0));
console.log(Math.min(Math.max(x, y), 0));
console.log(Math.min());
console.log(Math.max());
"""
fields = """
const p = {x: Number(process.argv[2]), y: Number(process.argv[3])};
const q = p;
for (let i = 0; i < 3; i++) {
    q.x += p.y;
    p.y -= q.x;
}
console.log(p.x);
console.log(q.y);
"""
cases.extend([["-0", "0"], ["-0.5", "-0"], ["-1.5", "2"], ["0.49999999999999994", "0"],
              ["4503599627370496", "0"], ["Infinity", "-Infinity"]])
classes = """
class Pair {
    constructor(x = 0, y = 0) { this.x = x; this.y = y; }
    scale(k) { this.x *= k; this.y *= k; return this; }
    length() { return Math.sqrt(this.x * this.x + this.y * this.y); }
    normalize() {
        const d = this.length();
        return d > 0 ? this.scale(1 / d) : this;
    }
}
const p = new Pair(Number(process.argv[2]), Number(process.argv[3]));
const q = new Pair();
const alias = p;
console.log(p.length());
console.log(alias.normalize().x);
console.log(p.y);
console.log(q.normalize().length());
"""
functions = """
const offset = Number(process.argv[2]);
function shifted(x, bias = 1) { return x + bias + offset; }
function difference(a, b) { return shifted(a) - shifted(b, 2); }
const value = Number(process.argv[3]);
console.log(difference(value, offset));
console.log(difference(offset, value));
"""
direct = """
function identity(x) { return x; }
function product(x, y) { const result = x * y; return result + x; }
function positive(x) { return x > 0; }
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(identity(a));
console.log(identity(positive(b)));
console.log(identity(b));
console.log(product(a, b));
console.log(product(b, a));
"""
for source, lines in [(aliases, 5), (direct, 5), (functions, 2), (records, 7), (loops, 1), (math, 12), (fields, 2), (classes, 4)]:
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
        assert len(expected) == lines * len(cases)
        for i, args in enumerate(cases):
            want = b"".join(expected[lines * i:lines * (i + 1)])
            got = subprocess.check_output([exe, *args], timeout=5)
            assert got == want, (args, got, want)
print(len(cases), "runtime input pairs per program agree with Node")
