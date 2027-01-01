"""From the repository root, run python3 tests/arrow_calls.py.

Arrow functions in top-level const declarations, compared with Node on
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

pairs = [(), ("3",), ("1", "2"), ("-3", "0.5"), ("-0", "0"), ("0", "-0"), ("7", "7"),
         ("2.5", "-4"), ("NaN", "1"), ("1", "NaN"), ("Infinity", "-2"), ("-Infinity", "0"),
         ("1e308", "1e308"), ("5e-324", "3"), ("0.1", "0.2")]
words = [(), ("",), ("a",), ("3",), ("b", "a"), ("Ж", "😀"), ("x😀", "x")]
INPUT = "const a = Number(process.argv[2]);\nconst b = Number(process.argv[3]);\n"

programs = {
    "expressions": (pairs, INPUT + """
const next = x => x + 1;
const mul = (a, b) => a * b;
console.log(next(a));
console.log(mul(a, b));
console.log(mul(next(a), next(next(b))) - mul(b, a));
"""),
    # The parameters have the names of other values in another order.
    "names": (pairs, INPUT + """
const mix = (b, a) => b - a * 2;
const same = (mix, x) => mix / x;
function local(x) {
  const mix = x * 3;
  return mix - 1;
}
console.log(mix(a, b));
console.log(same(a, b));
console.log(local(a));
console.log(mix(b, a));
"""),
    "argument-order": (pairs, INPUT + """
let count = 0;
const take = size => { count += size; return count; };
const show = x => { console.log(x); return x * 2; };
const sub = (x, y, z) => x * 100 - y * 10 + z;
console.log(sub(take(1), take(a), take(b)));
console.log(count - take(1) + count);
console.log(sub(show(a), show(b), show(3)));
console.log(count);
"""),
    "closure-arguments": (pairs, INPUT + """
function plus(step) {
  let total = 1;
  return () => (total += step);
}
const first = plus(a);
const second = plus(b);
const sub = (x, y) => x * 10 - y;
console.log(sub(first(), first()));
console.log(sub(second(), first()));
"""),
    "math": (pairs, INPUT + """
const { min: low, max: high } = Math;
const unit = x => Math.max(0, Math.min(1, x));
const clamp = (x, from, to) => high(from, low(to, x));
const part = d => d - Math.floor(d);
const mix = (i, t, e) => i + (t - i) * e;
console.log(unit(a));
console.log(clamp(a, b, 2));
console.log(part(a));
console.log(mix(a, b, unit(part(b))));
"""),
    "blocks": (pairs, INPUT + """
const poly = x => {
  const y = x * x;
  let z = y + x;
  z -= 3;
  return z * y;
};
const half = x => { x = x / 2; x += 1; return x * x; };
const limit = (x, top) => {
  let y = x;
  if (y > top) y = top;
  if (x < 0) { y = 0; } else { y = y + 1; }
  return y;
};
console.log(poly(a));
console.log(half(a));
console.log(half(b));
console.log(limit(a, b));
console.log(limit(b, a));
console.log(a);
"""),
    # A function can name a later const if the call follows its value.
    "calls": (pairs, INPUT + """
function early(x) { return inner(x) * 2; }
const inner = x => x - b;
const outer = x => inner(x) * inner(x + 1);
function late(x) { return outer(x) + early(x); }
const last = x => late(x) - 1;
console.log(early(a));
console.log(outer(a));
console.log(last(a));
"""),
    "state": (pairs, INPUT + """
let total = a;
const scale = 3;
const add = x => { total += x * scale; return total; };
const read = () => total;
console.log(read() - add(b) + read());
total = 5;
console.log(add(1));
console.log(read());
"""),
    "results": (words, """
const s = process.argv[2];
const t = process.argv[3];
const id = x => x;
const less = (x, y) => x < y;
const both = (x, y) => less(x, y) || x === y;
const not = x => !x;
console.log(id(s));
console.log(id(t));
console.log(id("text"));
console.log(id(Number(s)));
console.log(id(true));
console.log(not(less(s, t)));
console.log(both(Number(s), Number(t)));
"""),
    "statements": (pairs, INPUT + """
const print = x => console.log(x);
const twice = x => { print(x); print(x * 2); };
const unused = (x, y) => x / y;
const nothing = () => {};
print(a);
twice(b);
nothing();
unused(a, b);
if (a > b) print(1); else print(2);
"""),
    "parameters": (pairs, INPUT + """
const four = () => 4;
const scaled = (x, k = 10) => x * k;
const many = (p0, p1, p2, p3, p4, p5, p6, p7, p8, p9, q0, q1, q2, q3, q4, q5) =>
  p0 - p1 * 2 + p2 * 3 - p3 + p4 * 5 - p5 + p6 * 7 - p7 + p8 - p9 + q0 - q1 + q2 * 13 - q3 + q4 - q5 * 16;
console.log(four());
console.log(scaled(a));
console.log(scaled(a, b));
console.log(many(a, b, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, b, a, 16));
"""),
    "loops": (pairs, INPUT + """
const square = x => x * x;
const xs = [a, b, 2];
let total = 0;
for (let i = 0; i < 4; i++) { total += square(i + a); }
for (const x of xs) { total -= square(x); }
console.log(total);
"""),
    "compound-result": (pairs, INPUT + """
const grow = x => x *= 3;
console.log(grow(a) - grow(b));
"""),
    "conditions": (pairs, INPUT + """
const sign = x => x > 0 ? 1 : x < 0 ? -1 : 0;
const inside = (x, y) => x >= 0 && x <= y;
console.log(sign(a) * 10 + sign(b));
console.log(inside(a, b));
console.log(inside(b, a));
const inverse = x => 1 / x;
console.log(a > 0 ? inverse(a) : inverse(b) - 1);
console.log(a === 0 || inverse(a) > b);
"""),
}

# Valid programs in Node that the compiler must refuse instead of
# producing another result.
FUNCTION_LATE = "console.log(g(a));\nconst f = x => x + 1;\n"
refused = {
    "recursion": "const f = x => x > 0 ? f(x - 1) : 0;\nconsole.log(f(3));\n",
    "closure": "const f = x => () => x;\nconst g = f(a);\nconsole.log(g());\n",
    "nested": "function g(x) { const f = () => 1; return f(); }\nconsole.log(g(a));\n",
    "this": "const f = x => this === undefined ? x : 0;\nconsole.log(f(a));\n",
    "alias": "const f = x => x + 1;\nconst g = f;\nconsole.log(g(a));\n",
    "value": "const f = x => x + 1;\nconst g = (h, x) => h(x);\nconsole.log(g(f, a));\n",
    "length": "const f = (x, y) => x + y;\nconsole.log(f.length);\n",
    "missing-argument": "const f = (x, y) => y === undefined ? x : y;\nconsole.log(f(a));\n",
    "extra-argument": "const f = x => x + 1;\nconsole.log(f(a, b));\n",
    "async": "const f = async x => x;\nconsole.log(f(a) === a);\n",
    "async-block": "const f = async (x) => { return x; };\nconst p = f(a);\nconsole.log(a);\n",
    "conditional-effect": "let t = 0;\nconst f = x => { t += x; return t; };\n"
                          "const g = x => x > 9 ? f(x) : 0;\nconsole.log(g(a) + t);\n",
    "mutual": "const f = x => x > 0 ? g(x - 1) : 0;\nconst g = x => x > 0 ? f(x - 1) : 1;\nconsole.log(f(3));\n",
    "pattern": "const f = ({ x }) => x;\nconsole.log(f({ x: a }));\n",
    "rest": "const f = (...xs) => xs.length;\nconsole.log(f(a, b));\n",
    "reassigned": "let f = x => x + 1;\nf = x => x + 2;\nconsole.log(f(a));\n",
    "record": "const f = x => ({ v: x });\nconst p = f(a);\nconst q = f(b);\nconsole.log(p.v);\nconsole.log(q.v);\n",
    "text": "const f = x => \"n\" + x;\nconsole.log(f(a));\n",
    "assigned-result": "let t = 0;\nconst f = x => t = x;\nconsole.log(f(a));\n",
    "default-text": "const f = (x = 2) => x;\nconsole.log(f(process.argv[2]));\n",
    "block-name": "const k = 7;\nconst f = x => { { const k = x; } return k; };\nconsole.log(f(a));\n",
    "no-result": "const f = x => { x > 0; };\nconsole.log(f(a));\n",
    "caller-block": "const f = 7;\nconst h = x => x + 1;\n"
                    "function g(x) { { const h = 2; } return h(x); }\nconsole.log(g(a));\n",
}
# Node throws before any output. A package must not print a value.
throws = {
    "before-const": "console.log(f(a));\nconst f = x => x + 1;\n",
    "function-before-const": "function g(x) { return f(x); }\n" + FUNCTION_LATE,
    "function-before-used-const": "const h = x => x;\nfunction g(x) { return f(x); }\n" + FUNCTION_LATE
                                  + "console.log(h(f(a)));\n",
    "captured-before-const": "const f = x => x + k;\nconsole.log(f(a));\nconst k = 1;\n",
    "argument-before-const": "const h = x => x;\nconsole.log(h(f(a)));\nconst f = x => x + 1;\n",
    "local-before-const": "const k = 7;\nconst f = x => { const y = k + x; const k = 1; return y; };\nconsole.log(f(a));\n",
    "own-initializer": "const k = 7;\nconst f = x => { const k = k + x; return k; };\nconsole.log(f(a));\n",
    "caller-local": "const h = x => x + 1;\nfunction g(x) { const y = h(x); const h = 2; return y; }\nconsole.log(g(a));\n",
    "arguments": "const f = x => arguments[0] + x;\nconsole.log(f(a));\n",
    "constructor": "const f = x => x;\nconst p = new f(a);\nconsole.log(a);\n",
    "constant": "const f = x => x;\nf = 3;\nconsole.log(f);\n",
}


def refuse(folder, name, body, fails):
    source, packet = name + ".mjs", name + ".osnc"
    (folder / source).write_text(INPUT + body, encoding="utf-8")
    node = subprocess.run(["node", source, "4", "9"], cwd=folder, capture_output=True, text=True, timeout=20)
    if fails != bool(node.returncode) or fails and node.stdout:
        return f"unexpected Node result {node.returncode} {node.stdout!r} {node.stderr[-300:]}"
    compiler = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
    done = subprocess.run([compiler, source, packet], cwd=folder, env={"PATH": ""}, capture_output=True, text=True, timeout=60)
    if done.returncode != 1 or (folder / packet).exists() or "error[" not in done.stdout + done.stderr:
        return f"not refused: {done.returncode} {done.stdout} {done.stderr}"
    return ""


def main():
    folder = Path(tempfile.mkdtemp(prefix="arrows-", dir=os.environ.get("TMPDIR", "target")))
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        runs = {n: pool.submit(check, folder, n, cases, body) for n, (cases, body) in programs.items()}
        stops = {n: pool.submit(refuse, folder, n, body, fails)
                 for group, fails in ((refused, False), (throws, True)) for n, body in group.items()}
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
