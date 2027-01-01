"""Call-site field reads and statically shaped sequences with runtime values."""
from pathlib import Path
import subprocess
import tempfile

def check(source, expected, method=None):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        folder = Path(tmp)
        src, packet, exe = folder / "test.js", folder / "test.osnc", folder / "test"
        src.write_text("const a = Number(process.argv[2]);\n" + source)
        compiled = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""}, capture_output=True)
        if expected is None:
            assert compiled.returncode > 0 and not packet.exists(), source
            return
        assert compiled.returncode == 0, compiled.stderr
        if method:
            core = subprocess.check_output(["osnova", "print", packet], text=True)
            assert core.count(f"fn {method}(") == 1
            assert core.count(f"{method}(") == 4
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        for arg, value in expected.items():
            got = subprocess.check_output([exe, arg], text=True, timeout=5)
            assert got == value, (arg, got, value)

check("""
class Point {
  constructor(x) { this.x = x; }
  product(q) { return this.x * q.x; }
}
const p = new Point(a);
const q = new Point(2);
console.log(p.product(q));
p.x = 5;
console.log(q.product(p));
console.log(p.product(p));
""", {"3": "6\n10\n25\n", "-1": "-2\n10\n25\n"}, "product")
check("""
const xs = [a, a + 1];
console.log(xs.push(a * 2));
console.log(xs.shift());
console.log(xs.pop());
console.log(xs.length);
console.log(xs[0]);
""", {"3": "3\n3\n6\n1\n4\n", "-1": "3\n-1\n-2\n1\n0\n"})
check("""
const xs = [];
xs.push({x:a});
xs.push({x:a + 2});
let sum = 0;
for (const item of xs) sum += item.x;
const head = xs.shift();
console.log(head.x);
console.log(sum);
console.log(xs.length);
""", {"4": "4\n10\n1\n"})
check("const xs=[];console.log(xs.shift());", None)
check("const xs=[a];if(a>1)xs.push(1);console.log(xs.length);", None)
check("""
function pick(key) {
  switch (key) {
    case "one": return 1;
    case "one": return 2;
    case "": return 3;
    default: return 4;
  }
}
console.log(pick(process.argv[2]));
console.log(pick("one"));
console.log(pick(process.argv[3]));
""", {"one": "1\n1\n4\n", "": "3\n1\n4\n", "other": "4\n1\n4\n"})
check('function f(k){switch(k){case "a":return 1;}}console.log(f(process.argv[2]));', None)
check('function f(k){switch(k){case "a":case "b":return 1;default:return 2;}}console.log(f(process.argv[2]));', None)
print("Shared methods and sequence checks passed")

# A known method earlier in the file must not steal the diagnostic.
with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path(tmp) / "diagnostic.js"
    packet = src.with_suffix(".osnc")
    src.write_text("const x = Math.round(Number(process.argv[2]));\nconsole.log(x.toLocaleString());")
    result = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""}, capture_output=True)
    assert result.returncode > 0 and not packet.exists()
    assert b"diagnostic.js:2:15" in result.stderr, result.stderr
    assert b"toLocaleString()" in result.stderr.splitlines()[0], result.stderr
