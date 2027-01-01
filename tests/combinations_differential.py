"""Compare composed operations and shadowed locals against Node."""
from lowering_differential import compare

pairs = [(), ("3",), ("", "2"), ("-0", "0"), ("0", "-0"), ("1", "1"), ("-4", "3"),
         ("2.5", "-1"), ("NaN", "1"), ("4", "NaN"), ("-Infinity", "0"),
         ("1", "Infinity"), ("16777217", "2"), ("5", "7"), ("0.1", "0.2")]
# A comparator that returns NaN for some pairs only is inconsistent, and
# ECMAScript then leaves the order to the implementation.
ordered = [p for p in pairs if len(p) == 2 and "NaN" not in p]
texts = [(s,) for s in ("", "a", "-", "ab", "a-b", "😀", "x😀", "😀x", "x😀y-z",
                        "-😀-", "Жß", "ﬃ-e\u0301", "😀😀", "ab😀cd")]
indexed = [("a-b", "1"), ("x😀y", "1"), ("x😀y", "2"), ("x😀y", "-1"), ("", "0"),
           ("abc", "NaN"), ("abc", "0.5"), ("😀", "0"), ("😀", "5"),
           ("abc", "Infinity"), ("a😀", "-Infinity"), ("😀-😀", "3")]
keyed = [("a", "3"), ("b", "0"), ("c", "-0"), ("", "1"), ("A", "NaN"), ("a",),
         ("😀", "2"), ("ab", "-5"), ("b", "Infinity")]

NUMBERS = """const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
"""
CLOSURE = """function plus(step) {
  let total = 1;
  return () => (total += step);
}
"""
COUNTER = """const c = { n: a, inc(v) { this.n += v; return this.n; } };
const d = c;
"""

programs = {
    # Two factories with separate cells, and an alias called between them.
    "interleaved": (pairs, NUMBERS + CLOSURE + """
function times(k) {
  let total = 3;
  return () => (total *= k);
}
const f = plus(a);
const g = times(b);
const h = f;
console.log(f() - g() * h());
console.log(h() + f());
console.log(g());
"""),
    "nested-arguments": (pairs, NUMBERS + CLOSURE + """
const f = plus(a);
const g = f;
function sub(x, y) { return x * 10 - y; }
console.log(sub(f(), g()));
console.log(sub(g(), sub(f(), b)));
"""),
    # The old field value is read before the call on its right changes it.
    "field-before-call": (pairs, NUMBERS + COUNTER + """
console.log(c.n + d.inc(b) + c.n);
c.n += d.inc(b);
console.log(c.n);
c.n = d.inc(2) - c.n * 3;
console.log(d.n);
console.log(c.n < d.inc(b));
"""),
    "text-order": (pairs, NUMBERS + COUNTER + """
console.log(c.n + "/" + d.inc(b) + "/" + c.n);
console.log(`${d.inc(1)}:${c.n}:${d.inc(1)}`);
"""),
    "record-and-closure": (pairs, NUMBERS + CLOSURE + """
const p = { x: b };
const q = p;
const f = plus(a);
const g = f;
q.x = p.x + f() * p.x;
p.x -= g();
console.log(q.x);
console.log(f() - q.x);
"""),
    "throw-between-updates": (pairs, NUMBERS + CLOSURE + """
function guard(v) {
  if (!(v > 0)) throw new Error("not positive");
  return 6 / v;
}
const f = plus(a);
const g = f;
try { console.log(guard(f())); } catch (e) { console.log(e.message); }
console.log(g());
try { console.log(guard(b)); } catch (other) { console.log(other.message); }
console.log(f());
"""),
    # Widths 3, 4 and 5 give equal keys, so the sort must be stable.
    "conditional-width": (pairs, NUMBERS + """
let w = a;
if (!(w > 1)) w = 4;
console.log([9, 1, 5, 13, 2, 6].sort((x, y) => (x % w) - (y % w)).join(","));
if (a > b) console.log([-7, 7, -3, 3].sort((x, y) => (y % w) - (x % w)).join("/"));
else console.log([5, 3, 9, 1].sort((x, y) => y - x).join(" "));
"""),
    "sorted-updates": (ordered, NUMBERS + COUNTER + """
console.log([c.n, d.inc(1), b, c.n].sort((x, y) => y - x).join("/"));
console.log(c.n);
"""),
    "computed-units": (indexed, """
const s = process.argv[2];
const i = Number(process.argv[3]);
console.log(s.slice(i, i + 1));
console.log(s.slice(i, i + 2));
console.log(s.charCodeAt(i));
console.log(s.charCodeAt(i + 1));
"""),
    "units-from-search": (texts, CLOSURE + """
const s = process.argv[2];
const at = s.indexOf("-");
const table = [5, 6, 7];
const f = plus(s.length);
const g = plus(s.charCodeAt(s.indexOf("😀")));
const h = f;
console.log(s.slice(0, at));
console.log(s.slice(at, at + 2));
console.log(Number.isInteger(at) && at >= 0 && at < table.length ? table[at] : -1);
console.log(f() * at - h());
console.log(g());
"""),
    "sets-of-units": (texts, """
const s = process.argv[2];
const seen = new Set([s.charCodeAt(0), 97, s.charCodeAt(1)]);
console.log(seen.size);
console.log(seen.has(s.charCodeAt(s.length - 1)));
"""),
    "conditional-keys": (keyed, """
const key = process.argv[2];
const n = Number(process.argv[3]);
const m = new Map([["a", n]]);
if (n >= 0) m.set("b", -n);
const v = m.get(key);
console.log(v === undefined ? "none" : 1 / v);
console.log(m.has(key));
if (key === "a") m.set("c", 9);
console.log(m.get("c") ?? n);
console.log(m.size);
"""),
    "grown-and-indexed": (pairs, NUMBERS + """
let count = a;
if (!(count >= 0 && count <= 5)) count = 4;
const xs = [];
for (let i = 0; i < count; i++) xs.push(i * b - 1);
let sum = 0;
for (const x of xs) sum = sum * 2 + x;
console.log(sum);
console.log(Number.isInteger(b) && b >= 0 && b < xs.length ? xs[b] : -1);
console.log(xs.length);
"""),
}

small = [("3",), ("-0",), ("NaN",)]
programs.update({
    "concatenated-call": (small, """
const a = Number(process.argv[2]);
function plus(step) {
  let total = 1;
  return () => (total += step);
}
const f = plus(a);
console.log(f() + "|");
console.log("v" + f());
console.log(`${f()}`);
"""),
    "shadowed-limit": (pairs, NUMBERS + """
function plus(step) {
  let n = 1;
  return () => (n += step);
}
let n = a;
if (!(n >= 0 && n <= 5)) n = 4;
const xs = [];
for (let i = 0; i < n; i++) xs.push(i);
console.log(xs.length);
"""),
    "shadowed-local": (small, """
let n = Number(process.argv[2]);
function h(v) { let n = 1; n += v; return n; }
console.log(h(n));
"""),
})

if __name__ == "__main__":
    compare(programs)
