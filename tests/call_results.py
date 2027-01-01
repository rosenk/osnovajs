"""From the repository root, run python3 tests/call_results.py.

Results of repeated calls of ordinary functions, compared with Node on
inputs that are unknown during translation. Each program builds once.
OSNOVAJS and OSNOVA select the binaries. Failures keep their folder.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from lowering_differential import check

pairs = [(), ("1", "2"), ("-3", "0.5"), ("-0", "0"), ("7", "7"), ("NaN", "1"), ("2", "-Infinity")]
words = [(), ("",), ("", ""), ("a", "b"), ("x", ""), ("0", "2"), ("Ж", "😀"), ("e\u0301 ß", "a b")]
INPUT = "const a = Number(process.argv[2]);\nconst b = Number(process.argv[3]);\n"
TEXT = "const s = process.argv[2];\nconst t = process.argv[3];\n"
MAKE = "function mk(x) { return { v: x }; }\n"

programs = {
    # A record keeps its fields after the next call of its function.
    "records": (pairs, INPUT + MAKE + """
const p = mk(a);
const q = mk(b);
console.log(p.v);
console.log(q.v);
console.log(p.v);
console.log(mk(b).v - mk(a).v);
console.log(q.v - p.v);
"""),
    "records-read-later-first": (pairs, INPUT + MAKE + """
const p = mk(a);
const q = mk(b);
console.log(q.v);
console.log(p.v);
console.log(q.v);
"""),
    "records-written-between": (pairs, INPUT + MAKE + """
const p = mk(a);
const same = p;
const q = mk(b);
p.v = 5;
console.log(q.v);
q.v += a;
console.log(same.v);
same.v++;
console.log(p.v);
console.log(q.v);
"""),
    "records-of-several-functions": (pairs, INPUT + """
function vec(x, y) { return { x: x, y: y }; }
function add(p, q) { return vec(p.x + q.x, p.y + q.y); }
function swap(p) { return { x: p.y, y: p.x }; }
function pick(p, q) { return p; }
const u = vec(a, b);
const v = swap(u);
const w = add(u, v);
const z = add(w, u);
const k = pick(u, w);
console.log(w.x);
console.log(u.x - v.x);
console.log(z.y - w.y);
k.x = 1;
console.log(u.x + v.y);
"""),
    "records-with-locals": (pairs, INPUT + """
function mk(x) {
  const t = { v: x, sign: x > 0 };
  t.v = t.v * 2;
  return { inner: t, same: t };
}
const p = mk(a);
const q = mk(b);
p.inner.v += 1;
console.log(p.same.v);
console.log(q.same.v);
console.log(p.inner.sign);
console.log(q.inner.sign);
"""),
    "records-in-lists": (pairs, INPUT + """
function mk(x, name) { return { v: x, name: name }; }
const xs = [mk(a, "one"), mk(b, "two")];
let n = 0;
for (const o of xs) { n = n * 10 + o.v; }
console.log(n);
const hit = xs.find((o) => o.v > 1);
console.log(hit ? hit.name : "none");
"""),
    "records-in-loops": (pairs, INPUT + MAKE + """
let sum = 0;
for (let i = 0; i < 3; i++) { const p = mk(i); const q = mk(a); sum += p.v * q.v; }
console.log(sum);
if (b > 0) { const q = mk(b); console.log(q.v); } else { const r = mk(a); console.log(r.v); }
"""),
    "records-of-methods": (pairs, INPUT + """
class C { constructor(x) { this.x = x; } snap() { return { v: this.x }; } }
const c = new C(a);
const p = c.snap();
c.x = b;
const q = c.snap();
console.log(p.v);
console.log(q.v);
"""),
    "records-with-text": (words, TEXT + MAKE + """
function tag(x) { return "<" + x + ">"; }
function both(x) { return { v: tag(x), k: x }; }
const p = mk(s);
const q = mk(t);
const r = mk("Ж😀");
const g = both(s);
const h = both(t);
console.log(p.v);
console.log(r.v + q.v + "" + p.v);
console.log(g.v);
console.log(h.v + g.k);
"""),
    # A text keeps the values of its parts.
    "text": (words, TEXT + """
function f(x) { return "n" + x; }
function wrap(x, y) { return `<${x}|${y}>`; }
function pair(x, y) { return f(x) + ":" + wrap(y, x); }
console.log(f(s));
console.log(f(t));
console.log(f("Ж😀") + f(""));
console.log("a" + f(s) + "b" + f(t) + `${f(s)}c`);
console.log(pair(s, t));
console.log(pair(t, s));
console.log(wrap(f(s), f(t)));
"""),
    "text-kept-in-constants": (words, TEXT + """
function f(x) { return "[" + x + "]"; }
const u = f(s);
const v = f(t);
console.log(v);
console.log(u);
console.log(u + v + u);
"""),
    "text-with-state": (pairs, INPUT + """
let n = 0;
function next(x) { n += x; return "n" + n; }
console.log(next(a) + next(b) + n);
const u = next(1);
n = 100;
console.log(u);
for (let i = 0; i < 2; i++) { console.log(next(i) + u); }
function hex(x) { return "h" + (x >>> 0).toString(16); }
console.log(hex(a) + hex(b));
"""),
    "text-choices": (pairs, INPUT + """
function sign(x) { return x > 0 ? "pos" : "neg"; }
function mixed(x) { return x > 1 ? "big" : x; }
const u = sign(a);
const v = mixed(b);
console.log(sign(b));
console.log(u);
console.log(v);
console.log(u + 1 + "/" + v + mixed(a));
console.log(Number(v) + 1);
"""),
    # Only a missing argument selects the default.
    "default-order": (words + [("10", "2"), ("3",), ("-1",), ("10", ""), ("", "2")], """
function before(x = 2) { return x < process.argv[3]; }
function after(x = 2) { return x >= process.argv[2]; }
function reversed(x = 2) { return process.argv[2] <= x; }
console.log(before(process.argv[2]));
console.log(after(process.argv[3]));
console.log(reversed(process.argv[3]));
"""),
    "default-alone": (words, """
function f(x = 2) { return x; }
console.log(f(process.argv[2]));
"""),
    "defaults": (words, TEXT + MAKE + """
function f(x = 2) { return x; }
function g(x, y = 0.5) { return "v" + y + x; }
function out(x = 7) { console.log(x); }
function num(x = 3) { return Number(x); }
const u = f(s);
const v = f(t);
console.log(v);
console.log(u);
console.log(f() + "|" + f(4) + "|" + f(t));
console.log(g(s, t));
console.log(g(t, s));
console.log(mk(u).v);
console.log(num(s) * 2);
out(t);
out(s);
"""),
    # The default number never equals a string.
    "defaults-as-keys": (words, TEXT + """
const m = new Map([["x", 1], ["2", 5]]);
function f(x = 2) { return x; }
function same(x = 2) { return x === "2"; }
function other(x = 2) { return "2" !== x; }
function pick(x = 2) { switch (x) { case "x": return 1; case "2": return 2; default: return 0; } }
function found(x = 2) { return m.has(x); }
function read(x = 2) { return m.get(x) ?? 9; }
console.log(same(s));
console.log(f(s) === "x");
console.log("x" === f(t));
console.log(f(t) !== "x");
console.log(other(s));
console.log(pick(s));
console.log(pick(t));
console.log(found(s));
console.log(read(t));
console.log(f(s));
"""),
    # A missing argument stops this program in Node.
    "default-method": (words[1:], TEXT + """
function f(x = 2) { return x.indexOf("x"); }
console.log(t);
console.log(f(s));
"""),
    "blocks": (pairs, INPUT + """
const k = 7;
let m = 1;
function g() { return k; }
function f(x) {
  { const k = x; { const k = 2; console.log(k); } console.log(k + g()); }
  { let m = x; m += 1; console.log(m); }
  if (x > 0) { const k = x * 2; console.log(k); } else { const k = 0; console.log(k); }
  for (let i = 0; i < 2; i++) { const k = i; m += k; }
  return k;
}
console.log(f(a));
console.log(f(b));
console.log(m);
"""),
    "declared-in-time": (pairs, INPUT + """
const k = 7;
const o = { k: a };
function g(k) { return k; }
function f(x) { const y = o.k + g(x); const k = 1; return y + k; }
function h(x) { let r = 0; for (let k = 0; k < 2; k++) { r += k + x; } return r + k; }
console.log(f(b));
console.log(f(a));
console.log(h(b));
"""),
}

# Node accepts these programs, but the compiler has no exact form for them.
refused = {
    "missing-plus-number": TEXT + "function f(x) { return x + 1; }\nconsole.log(f(s));\n",
    "result-plus-number": TEXT + "function f(x) { return x; }\nconsole.log(f(s) + 1);\n",
    "default-plus-number": "function f(x = 2) { return x + 1; }\nconsole.log(f(process.argv[2]));\n",
    "default-length": TEXT + "function f(x = 2) { return x.length; }\nconsole.log(f(s));\nconsole.log(t);\n",
    "choice-to-default": TEXT + "function f(x) { return x === 'x' ? x : s; }\n"
                         "function g(y = 3) { return y; }\nconsole.log(g(f(t)));\n",
    "default-equals-argument": TEXT + "function f(x = 2) { return x === t; }\nconsole.log(f(s));\n",
    "choice-compared": TEXT + "const a = Number(s);\nfunction f(x) { return x > 0 ? x : t; }\nconsole.log(f(a) === 'x');\n",
    "text-length": TEXT + "function f(x) { return 'a' + x; }\nconsole.log(f(s).length);\n",
    "text-compared": TEXT + "function f(x) { return 'a' + x; }\nconsole.log(f(s) === 'ab');\n",
}
# Node throws for every input here. The message names the early read.
early = {
    "initializer": "function f(x) { const y = k + x; const k = 1; return y; }",
    "own-initializer": "function f(x) { const k = k + x; return k; }",
    "same-statement": "function f(x) { const y = k, k = 1; return y + x; }",
    "assignment": "function f(x) { k = x; let k = 1; return k; }",
    "inner-block": "function f(x) { { console.log(k); } const k = x; return k; }",
    "parameter": "function f(x) { { const y = x; const x = 1; return y; } }",
    "loop-body": "function f(x) { let r = 0; for (let i = 0; i < 2; i++) { r += k; const k = x; } return r; }",
    "callee": "function k(x) { return x; }\nfunction f(x) { const y = k(x); const k = 1; return y; }",
}
MESSAGE = "error[binding]: this name is read before its declaration"


def refuse(folder, name, body, throws):
    source, packet = name + ".mjs", name + ".osnc"
    (folder / source).write_text(body, encoding="utf-8")
    node = subprocess.run(["node", source, "4", "9"], cwd=folder, capture_output=True, text=True, timeout=20)
    if throws != (node.returncode != 0 and "ReferenceError" in node.stderr) or throws and node.stdout:
        return f"unexpected Node result {node.returncode} {node.stdout!r} {node.stderr[-300:]}"
    compiler = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
    done = subprocess.run([compiler, source, packet], cwd=folder, capture_output=True, text=True, timeout=60)
    text = done.stdout + done.stderr
    if done.returncode != 1 or (folder / packet).exists() or (MESSAGE if throws else "error[unsupported]") not in text:
        return f"not refused: {done.returncode} {text}"
    return ""


def main():
    folder = Path(tempfile.mkdtemp(prefix="results-", dir=os.environ.get("TMPDIR", "target")))
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        runs = {n: pool.submit(check, folder, n, cases, body) for n, (cases, body) in programs.items()}
        stops = {n: pool.submit(refuse, folder, n, body, False) for n, body in refused.items()}
        for name, body in early.items():
            outer = "" if name == "callee" else "let k = 7;\n"
            stops["early-" + name] = pool.submit(refuse, folder, "early-" + name,
                                                 INPUT + outer + body + "\nconsole.log(f(a));\n", True)
        for name, job in runs.items():
            count, total = job.result(), len(programs[name][0])
            bad += count != total
            print(f"{name}: {'could not run' if count is None else f'{count}/{total} matched Node'}", flush=True)
        for name, job in stops.items():
            if job.result():
                bad += 1
                print(f"{name}: {job.result()}", flush=True)
    print(f"{len(programs)} programs, {len(stops)} refusals, {bad} failures")
    if bad:
        sys.exit(f"Failures retained in {folder}")
    shutil.rmtree(folder)


if __name__ == "__main__":
    main()
