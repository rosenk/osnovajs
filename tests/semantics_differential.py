"""Compare lexical scopes, evaluation order and collection operations with Node."""
from lowering_differential import compare

inputs1 = [('3', '2'), ('-0', '1'), ('NaN', '4'), ('7', '-1'), ('2.5', '0')]
inputs2 = [(), ('3', '2'), ('-0', '1'), ('0', '-0'), ('NaN', '4'), ('7', '-1'),
           ('2.5', '0'), ('1', '1'), ('-4', 'NaN'), ('Infinity', '-3')]
inputs3 = [('3', '2'), ('-0', '1'), ('0', '-0'), ('7', '-1'), ('2.5', '0')]
inputs4 = [('a-b', 'x'), ('', ''), ('a', 'a'), ('😀', '-'), ('-', 'ab'),
           ('abc', 'abcd'), ('a',), ()]
inputs5 = [('a-b', 'x'), ('a', 'a'), ('😀', '-'), ('-', 'ab'), ('abc', 'abcd')]
inputs6 = [(), ('',), ('-0',), ('0',), ('1',), ('2',), ('2.5',), ('-1',), ('3',),
           ('12',), ('NaN',), ('Infinity',), ('-Infinity',)]
inputs7 = [(), ('',), ('a',), ('b',), ('A',), ('😀',), ('ab',), ('a ',), ('__proto__',),
           ('constructor',)]
inputs8 = [(), ('3', '2'), ('-0', '0'), ('0', '-0'), ('NaN', 'NaN'), ('1', '1'),
           ('NaN', '1'), ('1e39', '-1e39'), ('1e-50', '-1e-50'), ('16777217', '0.1'),
           ('Infinity', '-Infinity')]
inputs9 = [('3', '2'), ('-0', '0'), ('0', '-0'), ('1', '1'), ('1e39', '-1e39'),
           ('1e-50', '-1e-50'), ('16777217', '0.1'), ('Infinity', '-Infinity')]
inputs10 = [(), ('a', 'b'), ('b', 'a'), ('', 'a'), ('a', ''), ('', ''),
           ('😀', '\uffff'), ('a',), ('a', 'a'), ('10', '9'), ('undefined', 'z')]
inputs11 = [('3',), ('-0',), ('NaN',)]

# Each pair differs only in the names of local variables and parameters.
renamed = {
    "closure-alias-collision": (inputs1, """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
function plus(step) {
  let n = 1;
  return () => (n += step);
}
const f = plus(k);
const g = plus(b);
const h = f;
f();
console.log(g());
console.log(h());
console.log(k);
""", """
const n = Number(process.argv[2]);
const b = Number(process.argv[3]);
function plus(step) {
  let n = 1;
  return () => (n += step);
}
const f = plus(n);
const g = plus(b);
const h = f;
f();
console.log(g());
console.log(h());
console.log(n);
"""),
    "closure-alias-parameter": (inputs1, """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
function plus(step) {
  let n = 1;
  return () => (n += step);
}
const f = plus(k);
const g = plus(b);
const h = f;
f();
console.log(g());
console.log(h());
console.log(k);
""", """
const step = Number(process.argv[2]);
const b = Number(process.argv[3]);
function plus(step) {
  let n = 1;
  return () => (n += step);
}
const f = plus(step);
const g = plus(b);
const h = f;
f();
console.log(g());
console.log(h());
console.log(step);
"""),
    "function-parameter-changed": (inputs1, """
let k = Number(process.argv[2]);
function h(n) { n += 1; return n * 2; }
console.log(h(k) + h(k));
k *= 2;
console.log(h(k));
console.log(k);
""", """
let n = Number(process.argv[2]);
function h(n) { n += 1; return n * 2; }
console.log(h(n) + h(n));
n *= 2;
console.log(h(n));
console.log(n);
"""),
    "lexical-write": (inputs1, """
let k = Number(process.argv[2]);
function bump() { k += 1; return k; }
function h(n) { const t = bump(); return n * 10 + t; }
console.log(h(4));
console.log(k);
""", """
let n = Number(process.argv[2]);
function bump() { n += 1; return n; }
function h(n) { const t = bump(); return n * 10 + t; }
console.log(h(4));
console.log(n);
"""),
    "lexical-not-dynamic-let": (inputs1, """
let k = Number(process.argv[2]);
function read() { return k; }
function h(v) { let n = 5; n += v; return n * 10 + read(); }
k += 1;
console.log(h(2));
""", """
let n = Number(process.argv[2]);
function read() { return n; }
function h(v) { let n = 5; n += v; return n * 10 + read(); }
n += 1;
console.log(h(2));
"""),
    "caller-and-callee-loops": (inputs1, """
const a = Number(process.argv[2]);
function h(v) { let t = v; for (let j = 0; j < 2; j++) t += j; return t; }
let s = 0;
for (let i = 0; i < 3; i++) s = s * 2 + h(a + i);
console.log(s);
""", """
const a = Number(process.argv[2]);
function h(v) { let t = v; for (let i = 0; i < 2; i++) t += i; return t; }
let s = 0;
for (let i = 0; i < 3; i++) s = s * 2 + h(a + i);
console.log(s);
"""),
    "reduce-parameters": (inputs1, """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
const xs = [b, 2, k];
console.log(xs.reduce((n, v) => n + v, 1));
console.log(k);
""", """
const n = Number(process.argv[2]);
const b = Number(process.argv[3]);
const xs = [b, 2, n];
console.log(xs.reduce((n, v) => n + v, 1));
console.log(n);
"""),
    "constructor-parameter": (inputs1, """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
class V { constructor(x0) { this.x = x0; } add(d) { this.x += d; return this.x; } }
const p = new V(b);
const q = new V(k);
const r = p;
console.log(p.add(1) + r.add(k) * 100);
console.log(q.x);
console.log(k);
""", """
const n = Number(process.argv[2]);
const b = Number(process.argv[3]);
class V { constructor(n) { this.x = n; } add(n) { this.x += n; return this.x; } }
const p = new V(b);
const q = new V(n);
const r = p;
console.log(p.add(1) + r.add(n) * 100);
console.log(q.x);
console.log(n);
"""),
    "swapped-factory": (inputs1, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
function make(x, y) { let t = x; return () => (t += y); }
const f = make(b, a);
const g = make(a, b);
f();
console.log(f() + " " + g());
""", """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
function make(a, b) { let t = a; return () => (t += b); }
const f = make(b, a);
const g = make(a, b);
f();
console.log(f() + " " + g());
"""),
    "record-parameter": (inputs1, """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
const p = { x: b };
const other = { x: k };
function grow(r) { r.x += 1; return r.x; }
console.log(grow(other) - grow(p) * 100);
console.log(p.x);
console.log(other.x);
""", """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
const p = { x: b };
const other = { x: k };
function grow(p) { p.x += 1; return p.x; }
console.log(grow(other) - grow(p) * 100);
console.log(p.x);
console.log(other.x);
"""),
    "nested-call-names": (inputs1, """
const k = Number(process.argv[2]);
const b = Number(process.argv[3]);
function inner(p) { let x = p; x *= 3; return x; }
function outer(q) { let y = inner(q); y += inner(y); return y - q; }
console.log(outer(b));
console.log(outer(k) - inner(b));
""", """
const p = Number(process.argv[2]);
const b = Number(process.argv[3]);
function inner(p) { let x = p; x *= 3; return x; }
function outer(p) { let x = inner(p); x += inner(x); return x - p; }
console.log(outer(b));
console.log(outer(p) - inner(b));
"""),
    "parameter-hides-map": (inputs1, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const k = new Map([["x", 1]]);
function h(n) { return n * 2; }
k.set("x", a);
console.log(h(b));
console.log(k.get("x") ?? 5);
""", """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const n = new Map([["x", 1]]);
function h(n) { return n * 2; }
n.set("x", a);
console.log(h(b));
console.log(n.get("x") ?? 5);
"""),
}

# mark() records the order of evaluation in a number.
ordering = {
    "trace-arithmetic": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let trace = 0;
function mark(k, v) { trace = trace * 10 + k; return v; }
console.log(mark(1, a) - mark(2, b) * mark(3, 2) + mark(4, 1));
console.log(trace);
"""),
    "trace-nested-arguments": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let trace = 0;
function mark(k, v) { trace = trace * 10 + k; return v; }
function f(x, y) { return x - y * 2; }
console.log(f(mark(1, a), f(mark(2, b), mark(3, 1))) + mark(4, 0));
console.log(trace);
"""),
    "trace-concat": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let trace = 0;
function mark(k, v) { trace = trace * 10 + k; return v; }
console.log(mark(1, a) + "/" + mark(2, b) + "/" + trace);
console.log(`${trace}:${mark(3, b)}:${trace}`);
"""),
    "trace-constructor": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let trace = 0;
function mark(k, v) { trace = trace * 10 + k; return v; }
class V { constructor(x, y) { this.y = y; this.x = x; } }
const v = new V(mark(1, a), mark(2, b));
console.log(v.x * 2 - v.y);
console.log(trace);
"""),
    "trace-compound": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let trace = 0;
function mark(k, v) { trace = trace * 10 + k; return v; }
let x = a;
x += mark(1, b);
x *= mark(2, 3) - mark(3, x);
console.log(x);
console.log(trace);
"""),
    "trace-sort": (inputs3, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let trace = 0;
function mark(k, v) { trace = trace * 10 + k; return v; }
console.log([mark(1, a), mark(2, b), mark(3, 1)].sort((x, y) => x - y).join(","));
console.log(trace);
"""),
    "concat-associativity": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(a + b + "x" + a + b);
console.log("x" + (a + b) + -a);
console.log(a * b + ":" + (a - b) * 2 + ":" + a / b);
"""),
    "concat-missing": (inputs4, """
const s = process.argv[2];
const t = process.argv[3];
console.log(s + "|" + t);
console.log(`${t}-${s}`);
"""),
    "print-nested-if": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const c = { n: a, inc(v) { this.n += v; return this.n; } };
const d = c;
if (a > 0) { if (d.inc(1) > b) console.log("both"); else console.log("first"); } else console.log("none");
console.log(c.n);
"""),
    "print-function-in-order": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
let g = 0;
function say(v) { g += 1; console.log(g + "=" + v); return v * 2; }
console.log(say(a) + say(b));
console.log(g);
"""),
    "if-pure-and": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const c = { n: a, inc(v) { this.n += v; return this.n; } };
const d = c;
if (a > 0 && b > 0) c.inc(1);
else if (a > 0 || b > 0) c.inc(10);
console.log(c.n);
if (!(a > b && b > -2)) d.n = 1;
console.log(c.n);
"""),
    "ternary-zero-sign": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const u = a < b ? a : b;
console.log(1 / u);
console.log(Math.min(a, b));
console.log(1 / Math.max(a, b));
"""),
    "array-store-order": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const xs = [a, b];
function put(v) { xs[0] = v; return v + 1; }
console.log(xs[0] + put(b) + xs[0]);
"""),
    "text-then-state": (inputs5, """
const s = process.argv[2];
const t = process.argv[3];
let g = s.length;
function bump(v) { g += v; return g; }
console.log(s + bump(t.length) + t + g);
console.log(s.charCodeAt(0) - bump(s.indexOf("b")) * g);
"""),
    "throw-argument-effect": (inputs2, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const c = { n: a, inc(v) { this.n += v; return this.n; } };
const d = c;
function risky(v) { if (v > 2) throw new Error("big"); return v * 2; }
try { console.log(risky(d.inc(1))); } catch (e) { console.log(e.message); }
console.log(c.n);
try { console.log(risky(d.inc(b))); } catch (e) { console.log(e.message); }
console.log(c.n);
"""),
}

collections = {
    "filter-order-repeats": (inputs6, """
const n = Number(process.argv[2]);
const rows = [{ id: 2, t: "c", w: n }, { id: 1, t: "a", w: 2 }, { id: 2, t: "c", w: -n }, { id: 3, t: "", w: 0 }];
const kept = rows.filter((r) => r.id >= n);
console.log(kept.length);
console.log("[" + kept.length + "]");
console.log(kept.map((r) => r.t).join(","));
console.log(rows.length);
console.log(rows[0].t);
"""),
    "filter-input-fields": (inputs6, """
const n = Number(process.argv[2]);
const rows = [{ id: 2, t: "c", w: n }, { id: 1, t: "a", w: 2 }, { id: 2, t: "c", w: -n }, { id: 3, t: "", w: 0 }];
const kept = rows.filter((r) => r.w > 1);
console.log(kept.map((r) => r.t).join("+"));
console.log(kept.length);
console.log(rows.reduce((s, r) => s + r.w, 0));
"""),
    "filter-snapshot": (inputs6, """
let n = Number(process.argv[2]);
const rows = [{ id: 2, t: "c", w: n }, { id: 1, t: "a", w: 2 }, { id: 2, t: "c", w: -n }, { id: 3, t: "", w: 0 }];
const kept = rows.filter((r) => r.id > n);
n += 1;
console.log(kept.length);
console.log(kept.map((r) => r.t).join(","));
console.log(rows.filter((r) => r.id > n).length);
"""),
    "filter-before-field-write": (inputs6, """
const n = Number(process.argv[2]);
const rows = [{ id: 2, t: "c", w: n }, { id: 1, t: "a", w: 2 }, { id: 2, t: "c", w: -n }, { id: 3, t: "", w: 0 }];
const kept = rows.filter((r) => r.id > n);
rows[0].id = -9;
console.log(kept.length);
console.log(rows.filter((r) => r.id > n).length);
console.log(kept.map((r) => r.t).join(","));
"""),
    "find-nan-zero": (inputs6, """
const n = Number(process.argv[2]);
const rows = [{ v: 0, t: "zero" }, { v: -0, t: "minus" }, { v: n, t: "input" }];
const hit = rows.find((r) => r.v === n);
console.log(hit ? hit.t : "none");
console.log(rows.findIndex((r) => 1 / r.v < 0));
"""),
    "find-empty-text": (inputs6, """
const n = Number(process.argv[2]);
const rows = [{ id: 2, t: "c", w: n }, { id: 1, t: "a", w: 2 }, { id: 2, t: "c", w: -n }, { id: 3, t: "", w: 0 }];
const hit = rows.find((r) => r.id > n);
console.log(hit ? hit.t : "none");
const last = rows.find((r) => r.id === 3);
console.log(last ? last.t : "none");
"""),
    "reduce-order": (inputs6, """
const n = Number(process.argv[2]);
const rows = [{ id: 2, t: "c", w: n }, { id: 1, t: "a", w: 2 }, { id: 2, t: "c", w: -n }, { id: 3, t: "", w: 0 }];
console.log(rows.reduce((s, r) => s * 2 - r.w, 1));
console.log(rows.reduce((s, r) => s * 10 + r.id, 0));
"""),
    "includes-indexof": (inputs6, """
const n = Number(process.argv[2]);
console.log([1, n, -0, n, 2].includes(n));
console.log([1, n, -0, n, 2].indexOf(n));
console.log([1, 0, 3].indexOf(n));
console.log([1, 0, 3].includes(n * 0));
console.log([n + 1, n].indexOf(n));
"""),
    "splice-alias": (inputs6, """
const n = Number(process.argv[2]);
const xs = ["a", "b", "c"];
const ys = xs;
if (Number.isInteger(n) && n >= 0 && n < xs.length) xs.splice(n, 1);
console.log(ys.length);
console.log(ys.join(""));
"""),
    "map-repeated-literal": (inputs7, """
const key = process.argv[2];
const m = new Map([["a", 1], ["b", 2], ["a", 3], ["", 4], ["😀", 5]]);
console.log(m.size);
console.log(m.get(key) ?? 99);
m.set("b", 0);
m.set("b", 8);
console.log(m.has(key));
console.log(m.get("b") ?? 99);
console.log(m.get(key) ?? 99);
console.log(m.size);
"""),
    "map-nan-negative-zero": (inputs8, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const m = new Map([["x", a]]);
const old = m.get("x");
m.set("x", b);
const now = m.get("x");
console.log(old === undefined ? 5 : 1 / old);
console.log(now === undefined ? 5 : 1 / now);
console.log(m.get("x") ?? 5);
"""),
    "set-same-value-zero": (inputs8, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const s = new Set([a, b, a]);
console.log(s.size);
console.log(s.has(0));
console.log(s.has(-0));
console.log(s.has(a - a));
s.add(b);
s.add(-a);
console.log(s.size);
"""),
    "float32-edges": (inputs8, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const x = new Float32Array([a, b, a + b]);
console.log(x[0]);
console.log(1 / x[1]);
console.log(x[2]);
console.log(x.reduce((s, v) => s + v, 0));
"""),
    "sort-zero-stable": (inputs9, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log([a, b, 0, a].sort((x, y) => x - y).join(","));
console.log([a, b, 0, a].sort((x, y) => y - x).join(","));
console.log(a + " " + b);
"""),
    "push-loop-empty": (inputs6, """
let n = Number(process.argv[2]);
if (!(n >= 0 && n <= 4)) n = 0;
const xs = [];
for (let i = 0; i < n; i++) xs.push(-i);
console.log(xs.length);
console.log(xs.length > 0 ? xs[xs.length - 1] : 8);
let c = 0;
for (const x of xs) c += 1;
console.log(c);
console.log(1 / xs.reduce((s, x) => s + x, 0));
"""),
    "float32-negative-zero-fill": (inputs6, """
let n = Number(process.argv[2]);
if (!(Number.isInteger(n) && n >= 0 && n <= 3)) n = 0;
const x = new Float32Array(n);
x.fill(-0);
console.log(x.length);
console.log(1 / x.reduce((s, v) => s + v, 0));
console.log(x.length > 0 ? x[x.length - 1] : 5);
"""),
    "text-sort-only": (inputs10, """
const s = process.argv[2];
const t = process.argv[3];
console.log([t, s, t, s].sort().join("|"));
console.log([t, s, t, s].join("|"));
"""),
    "queue-ends": (inputs8, """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const xs = [a, b];
console.log(xs.push(a + b));
const first = xs.shift();
const last = xs.pop();
console.log(1 / first);
console.log(last);
console.log(xs.length);
console.log(xs.shift());
console.log(xs.length);
xs.push(4);
console.log(xs[0]);
"""),
}

regressions = {
    "math-constants": (inputs6, """
const x = Number(process.argv[2]);
const { LN2: logTwo, LOG10E, SQRT1_2 } = Math;
console.log(x * Math.LN2);
console.log(x * logTwo);
console.log(x * Math.LN10);
console.log(x * Math.E);
console.log(x * Math.PI);
console.log(x * LOG10E);
console.log(x * Math.LOG2E);
console.log(x * Math.SQRT2);
console.log(x * SQRT1_2);
"""),
    "hidden-function": (inputs11, """
function outer() { function String(v) { return v * 7; } return 0; }
console.log(String(Number(process.argv[2])));
"""),
    "hidden-block-function": (inputs11, """
{ function String(v) { return v * 7; } }
console.log(String(Number(process.argv[2])));
"""),
    "nested-shadow": (inputs2, """
let n = Number(process.argv[2]);
const b = Number(process.argv[3]);
{
  const n = b + 1;
  console.log(n);
  { let n = b; n += 4; console.log(n); }
  console.log(n);
}
console.log(n);
"""),
    "own-function-named-Number": (inputs11, """
function Number(v) { return 7; }
console.log(Number(process.argv[2]));
"""),
    "own-class-named-Float32Array": (inputs11, """
const n = Number(process.argv[2]);
class Float32Array { constructor() { this.length = 9; } }
const m = new Float32Array();
console.log(m.length + n);
"""),
    "own-function-named-String": (inputs11, """
const n = Number(process.argv[2]);
function String(v) { return v * 7; }
console.log(String(n));
"""),
    "own-class-named-Map": (inputs11, """
const n = Number(process.argv[2]);
class Map { constructor() { this.size = 9; } }
const m = new Map();
console.log(m.size + n);
"""),
    "float32-read-and-text": (inputs11, """
const n = Number(process.argv[2]);
const xs = new Float32Array([n, 2]);
console.log(xs[0] + "|");
"""),
    "reduce-and-text": (inputs11, """
const n = Number(process.argv[2]);
const xs = [n, 2];
console.log(xs.reduce((s, x) => s + x, 0) + "|");
"""),
    "branch-in-record-loop": (inputs11, """
const n = Number(process.argv[2]);
const rows = [{ v: n }, { v: 2 }];
let s = 0;
for (const r of rows) { if (r.v > 1) s += r.v; }
console.log(s);
"""),
}


if __name__ == "__main__":
    selected = dict(regressions)
    for name, (cases, distinct, shared) in renamed.items():
        selected[name + "-distinct"] = cases, distinct
        selected[name + "-shared"] = cases, shared
    selected.update(ordering)
    selected.update(collections)
    compare(selected)
