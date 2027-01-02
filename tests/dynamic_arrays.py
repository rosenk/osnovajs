"""Proven lengths, conditional loads, and numeric reductions in standalone OSNC."""
from pathlib import Path
import subprocess
import tempfile


def check(body, cases=None, *, reject=None):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        folder = Path(tmp)
        src, packet, exe = folder / "test.js", folder / "test.osnc", folder / "test"
        src.write_text("let n = Number(process.argv[2]);\n" + body)
        compiled = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""}, capture_output=True)
        if reject == "frontend":
            assert compiled.returncode and not packet.exists(), body
            return
        assert compiled.returncode == 0, compiled.stderr
        built = subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], capture_output=True)
        if reject == "A4":
            assert built.returncode and b"error[A4]" in built.stderr and not exe.exists(), built.stderr
            return
        assert built.returncode == 0, built.stderr
        for arg, expected in cases.items():
            got = subprocess.check_output([exe, arg], text=True, timeout=5)
            assert got == expected, (arg, got, expected)


check("console.log(Number.isInteger(n));", {
    "-0": "true\n", "-2": "true\n", "1e25": "true\n", "NaN": "false\n",
    "Infinity": "false\n", "-Infinity": "false\n", "0.5": "false\n",
})
check("""
if (!(Number.isInteger(n) && n >= 0 && n <= 7)) n = 3;
const xs = new Float32Array(n);
xs.fill(0.5);
console.log(xs.length);
console.log(xs.reduce((total, value) => total + value, 2));
""", {"0": "0\n2\n", "7": "7\n5.5\n", "8": "3\n3.5\n", "NaN": "3\n3.5\n", "-1": "3\n3.5\n", "1.5": "3\n3.5\n"})
check("const xs=[n,1,-1];console.log(xs.reduce((s,x)=>s+x,0));", {"1": "1\n", "1e-20": "0\n"})
for array in ["[1,2,3]", "new Float32Array([1,2,3])"]:
    check("const xs=" + array + ";console.log(Number.isInteger(n) && n>=0 && n<xs.length ? xs[n] : -1);",
          {"-0": "1\n", "2": "3\n", "3": "-1\n", "0.5": "-1\n", "NaN": "-1\n", "-1": "-1\n"})
check("""
if (!(Number.isSafeInteger(n) && n >= 0 && n <= 7)) n = 3;
const xs = new Float32Array(n);
console.log(xs.length);
""", {"-0": "0\n", "7": "7\n", "8": "3\n", "NaN": "3\n", "-1": "3\n", "1.5": "3\n"})
for guard in ["Number.isSafeInteger(n) && n >= 0", "Number.isSafeInteger(n) && n < xs.length",
              "Number.isSafeInteger(n) && n >= 0 && n < ys.length", "n >= 0 && n < xs.length"]:
    check("const xs=[1]; const ys=[2,3]; console.log(" + guard + " ? xs[n] : -1);", reject="A4")
check("const xs=new Float32Array(n);console.log(xs.length);", reject="A4")
check("const xs=[1,2];console.log(xs.reduce((a,b)=>a-b,0));", reject="frontend")
check("const xs=[1,2];console.log(xs.reduce((a,b)=>a+a,0));", reject="frontend")
check("""
if (!(Number.isInteger(n) && n >= 0 && n <= 7)) n = 3;
const xs = new Float32Array(n);
xs.fill(1);
console.log(Number.isInteger(n) && n >= 0 && n < xs.length ? xs[n] : -1);
""", {"0": "-1\n", "5": "-1\n"})
check("const xs=[1];const ys=[2,3];console.log(Number.isInteger(n)&&n>=0&&n<ys.length?xs[n]:-1);", reject="A4")
check("if(n>5)n=5;const xs=new Float32Array(n);console.log(xs.length);", reject="A4")
check("""
if (!(n >= 0 && n <= 8)) n = 8;
const xs = [];
for (let i = 0; i < n; i++) xs.push(i * i);
let sum = 0;
for (const value of xs) sum += value;
console.log(sum);
console.log(xs.length > 0 ? xs[xs.length - 1] : -1);
console.log(xs.length);
""", {"0": "0\n-1\n0\n", "2.5": "5\n4\n3\n", "5": "30\n16\n5\n", "NaN": "140\n49\n8\n"})
check("const xs=[];for(let i=0;i<n;i++)xs.push(i);console.log(xs.length);", reject="A4")
check("const xs=new Float32Array([1,n,2]);let s=0;for(const x of xs)s+=x;console.log(s);", {"2": "5\n"})
check("const xs=[];for(let i=0;i<n;i++)xs.push(xs.length);console.log(xs.length);", reject="frontend")
check("const xs=[];for(let i=1;i<4;i++)xs.push(n+i);console.log(xs[2]);", {"1": "4\n"})
check("const xs=[];for(let i=0;i<0;i++)xs.push(i);console.log(xs.length);console.log(n);", {"2": "0\n2\n"})
check("const xs=[];for(let i=2;i<3;i++)xs.push(Number(process.argv[i]));console.log(xs[0]);", {"4.5": "4.5\n"})
check("n++;console.log(n);", {"2": "3\n"})
check("let s=0;for(let i=2;i<3;i++)s+=Number(process.argv[i]);console.log(s);", {"4": "4\n"})
check("let s=0;for(let i=1;i<3;i++)s+=Number(process.argv[i]);console.log(s);", reject="frontend")
print("Dynamic lengths, push loops, guarded reads and reductions passed")

check("""
function read(x) {
  if (!(x >= 0)) x = 0;
  let i = Math.floor(x);
  if (i > 2) i = 2;
  return xs[i + 1];
}
const xs = [1,2,3,4];
console.log(read(n));
console.log(n);
""", {"-1": "2\n-1\n", "1.5": "3\n1.5\n", "100": "4\n100\n"})
check("""
const xs = [1,2,3,4];
if (!(n >= 0)) n = 0;
let i = Math.floor(n);
if (i > 2) i = 2;
console.log(xs[i + 2]);
""", reject="A4")
check("""
let score;
console.log(score ?? 7);
if (n >= 0) score = n;
console.log(score ?? 7);
""", {"0": "7\n0\n", "-1": "7\n7\n", "10": "7\n10\n"})
print("Optional numbers, local parameter writes and clamped offsets passed")
check("function get(){return xs[0];}console.log(get());const xs=[n];", reject="frontend")

check("""
const xs = [4, 9, 2, 9];
function first(x) {
  for (let j = 0; j < xs.length; j++) {
    if (xs[j] === x) return j;
  }
  return -1;
}
let hit = first(n);
console.log(hit);
console.log(first(4));
console.log(first(7));
""", {"9": "1\n0\n-1\n", "3": "-1\n0\n-1\n"})

check("""
const keys = new Set([0, -0, n, n]);
console.log(keys.size);
console.log(keys.has(n));
keys.add(-n);
console.log(keys.size);
""", {"-0": "1\ntrue\n1\n", "NaN": "2\ntrue\n2\n", "2": "2\ntrue\n3\n"})
check("""
const keys = new Set();
console.log(keys.has(n));
keys.add(n);
console.log(keys.size);
console.log(keys.has(n));
""", {"NaN": "false\n1\ntrue\n", "2": "false\n1\ntrue\n"})
check("const s = new Set([1]); if (n > 0) s.add(n); console.log(s.size);", reject="frontend")
check("const s = new Set([{x:n}]); console.log(s.size);", reject="frontend")
for count in (64, 65):
    items = ",".join(str(i % 7) for i in range(count))
    check(f"const s = new Set([{items}]); console.log(s.size);",
          {"0": "7\n"}, reject="frontend" if count > 64 else None)
print("Numeric Set membership, duplicate keys and insertion limits passed")

check("""
const m = new Map([["x", 1], ["x", 0]]);
const old = m.get("x");
m.set("x", n);
if (n > 0) m.set("new", 0);
const v = m.get("new");
const now = m.get("x");
console.log(old === undefined ? -1 : old);
console.log(now === undefined ? -1 : now);
console.log(v === undefined ? -1 : v);
console.log(m.has("new"));
console.log(m.size);
""", {"2": "0\n2\n0\ntrue\n2\n", "-3": "0\n-3\n-1\nfalse\n1\n"})
check('const m = new Map(); const v = m.get("x"); console.log(v + n);', reject="frontend")
check('const m = new Map(); m.set(process.argv[2], n); console.log(m.size);', reject="frontend")
check("""
const m = new Map();
console.log(m.get("x") ?? 7);
m.set("x", n);
console.log(m.get("x") ?? 7);
console.log(m.get("y") ?? n);
""", {"0": "7\n0\n0\n", "5": "7\n5\n5\n"})
for count in (64, 65):
    pairs = ",".join(f'["k{i}",{i}]' for i in range(count))
    check(f'const keys = new Map([{pairs}]); console.log(keys.size); console.log(keys.get("k63") ?? 7);',
          {"0": "64\n63\n"}, reject="frontend" if count > 64 else None)
print("Map reads, conditional writes, missing keys and snapshots passed")

with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path("tests/conformance/09-missing-values/map-get-unchecked.mjs")
    packet = Path(tmp) / "unchecked.osnc"
    rejected = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""}, capture_output=True)
    assert rejected.returncode and not packet.exists()
    assert b"map-get-unchecked.mjs:7:12" in rejected.stderr, rejected.stderr
    assert b"Map.get may return undefined" in rejected.stderr, rejected.stderr

check('console.log([n, 4, -2, 4].sort((a,b) => b - a).join("|"));',
      {"5": "5|4|4|-2\n", "-4": "4|4|-2|-4\n"})
check('console.log([11,3,7,9].sort((a,b) => (a % n) - (b % n)).join(","));',
      {"4": "9,11,3,7\n", "0": "11,3,7,9\n"})
check('console.log([n,1].join("")); console.log([].join(","));', {"2": "21\n\n"})
check('console.log([1,2].sort((a,b) => (a % n) - (b % a)).join(","));', reject="frontend")
check('console.log([1,2].sort((a,b) => n++).join(","));', reject="frontend")
check('console.log([1,2].sort((a,b) => (a % b) - (b % b)).join(","));', reject="frontend")
for count in (32, 33):
    items = ",".join(map(str, range(count)))
    expected = ",".join(map(str, sorted(range(count), key=lambda x: x % 7)))
    check(f'console.log([{items}].sort((x,y) => (x % n) - (y % n)).join(","));',
          {"7": expected + "\n"}, reject="frontend" if count > 32 else None)
print("Stable numeric sorts, joins and unsupported comparator checks passed")
check("""
function counter(step) {
  let total = 2;
  return () => (total += step);
}
const left = counter(n);
const right = counter(3);
const alias = left;
left();
console.log(right());
console.log(alias());
console.log(right());
""", {"5": "5\n12\n8\n", "-2": "5\n-2\n8\n"})
check("""
function grow(factor) {
  let value = 2;
  return () => (value *= factor);
}
const scale = grow(n);
console.log(scale());
console.log(scale());
""", {"3": "6\n18\n"})

check("""
function ratio(v) {
  if (v < 0) throw new Error("negative");
  return 5 / v;
}
try { console.log(ratio(n)); } catch (problem) { console.log(problem.message); }
""", {"-1": "negative\n", "2": "2.5\n", "0": "Infinity\n"})
for handler in ("console.log(e.name);", "console.log(e.message); console.log(n);"):
    check("""
function ratio(v) {
  if (v < 0) throw new Error("negative");
  return 5 / v;
}
try { console.log(ratio(n)); } catch (e) { """ + handler + " }", reject="frontend")
check("""
function grow(step) {
  let total = 0;
  return () => (total += step);
}
const next = grow(n);
console.log(n > 0 ? next() : 0);
""", reject="frontend")
check("""
class First { digit() { return 1; } }
class Second { digit() { return 2; } }
const list = n > 0 ? [new First(), new Second()] : [new Second(), new First()];
let result = 0;
for (const item of list) result = result * 10 + item.digit();
console.log(result);
""", {"2": "12\n", "0": "21\n"})
check("""
class First { constructor() { console.log(7); } }
const list = n > 0 ? [new First()] : [new First()];
for (const item of list) console.log(n);
""", reject="frontend")
check("""
function ratio(v) {
  if (v < 0) throw new Error("negative");
  return 5 / v;
}
const Error = 0;
try { console.log(ratio(n)); } catch (e) { console.log(e.message); }
""", reject="frontend")
print("Closure state, conditional errors and heterogeneous instance lists passed")

check("""
const rows = [{key: 1, title: "a"}, {key: 2, title: "b"}, {key: 1, title: "c"}];
const kept = rows.filter((entry) => entry.key === n);
console.log(kept.length);
console.log(kept.map((entry) => entry.title).join("|"));
console.log(rows.reduce((total, entry) => total * 10 + entry.key, 3));
const hit = rows.find((entry) => entry.key === n);
console.log(hit ? hit.title : "-");
console.log(rows.findIndex((entry) => entry.key === n));
console.log(rows.some((entry) => entry.key < n));
console.log(rows.every((entry) => entry.key < n));
""", {"1": "2\na|c\n3121\na\n0\nfalse\nfalse\n",
      "2": "1\nb\n3121\nb\n1\ntrue\nfalse\n",
      "3": "0\n\n3121\n-\n-1\ntrue\ntrue\n"})
check("""
console.log([n, 0, n].includes(n));
console.log([n, 0, n].indexOf(n));
""", {"NaN": "true\n-1\n", "-0": "true\n0\n", "5": "true\n0\n"})
for callback in ("(v) => v.key++", "(v) => n++ > v.key", "(v) => v.check()", "(v, i) => i > n"):
    check("const rows = [{key: 1}]; const kept = rows.filter(" + callback + "); console.log(kept.length);",
          reject="frontend")
print("Record filtering, reduction, first matches and numeric membership passed")

check("""
const xs = ["ябълка", "", "🌳"];
if (Number.isInteger(n) && n >= 0 && n < xs.length) xs.splice(n, 1);
console.log(xs.join("|"));
console.log(xs.length);
""", {"-0": "|🌳\n2\n", "1": "ябълка|🌳\n2\n", "2": "ябълка|\n2\n",
      "3": "ябълка||🌳\n3\n", "0.5": "ябълка||🌳\n3\n"})
for expr in ("xs.splice(n, 2)", "xs.splice(0, 1)", "xs.splice(n + 1, 1)"):
    check('const xs = ["a","b"]; if (Number.isInteger(n) && n >= 0 && n < xs.length) ' +
          expr + '; console.log(xs.length);', reject="frontend")
print("Checked text removal and separator checks passed")

# A separate local may share the bound's name, but a write through
# a captured outer variable must still invalidate the clamp.
check("""
if (!(n >= 0 && n <= 5)) n = 4;
function change(step) { n += step; return n; }
change(4);
const xs = [];
for (let i = 0; i < n; i++) xs.push(i);
console.log(xs.length);
""", reject="A4")

# Neither an early read nor a reference after a block can use a
# declaration outside its lexical scope.
check("{ const n = n + 1; console.log(n); }", reject="frontend")
check("{ console.log(n); const n = 1; }", reject="frontend")
check("{ const onlyHere = n; } console.log(onlyHere);", reject="frontend")

# A later write also feeds the next iteration's first access.
ring = """
if (!(n >= 0 && n <= 10)) n = 10;
const xs = new Float32Array(3);
let pos = 1;
for (let i = 0; i < n; i++) {
    xs[pos] = i + 1;
    pos = (pos + 2) % 3;
}
console.log(xs[pos]);
console.log(xs.join("|"));
"""
check(ring, {"0": "0\n0|0|0\n", "3.5": "2\n2|4|3\n", "6": "4\n5|4|6\n"})
for update in ("pos = n;", "pos++;", "pos = (pos + 2) % 4;",
               "pos = (pos + 2) % 0;", "pos = (pos + 0.5) % 3;",
               "pos = (pos + 2) % 3; if (i < 2) pos = n;"):
    check(ring.replace("pos = (pos + 2) % 3;", update), reject="A4")
check(ring.replace("pos = 1;", "pos = 3;"), reject="A4")
check("""
if (!(Number.isInteger(n) && n >= 0 && n <= 7)) n = 3;
const xs = new Float32Array(n);
xs.fill(0.5);
console.log(xs.join("::"));
""", {"0": "\n", "1": "0.5\n", "3": "0.5::0.5::0.5\n"})

# Distinguish literal keys even when their quoted spelling exceeds 64 bytes.
for prefix in ("a" * 61, "a" * 62, "a" * 69, "б" * 127, "a" * 255):
    a, b = prefix + "x", prefix + "y"
    check(f"""
const m = new Map([["{a}", 1], ["{b}", 2], ["", 3], ["{a}", 4]]);
console.log(m.size);
const va = m.get("{a}");
console.log(va === undefined ? -1 : va);
m.set("{b}", 5);
const vb = m.get("{b}");
console.log(vb === undefined ? -1 : vb);
console.log(m.has("{a}"));
const vc = m.get("");
console.log(vc === undefined ? -1 : vc);
console.log(m.size);
""", {"0": "3\n4\n5\ntrue\n3\n3\n"})
long_key = "x" * 257
check(f'const m = new Map([["{long_key}", 1]]);console.log(m.size);', reject="frontend")
check(f'const m = new Map();m.set("{long_key}", 1);console.log(m.size);', reject="frontend")
