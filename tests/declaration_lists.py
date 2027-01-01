"""From the repository root, run python3 tests/declaration_lists.py.

The programs declare several names in one let or const statement and use
the contextual word `as` as a variable. Their values are unknown during
the translation. OSNOVAJS and OSNOVA select the binaries, as in
lowering_differential.py, which builds the programs and runs Node.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

from lowering_differential import compare

pairs = [("0.3", "2"), ("-0", "0"), ("0", "-0"), ("1", "1"), ("7", "-3"), ("-4", "0.5"), ("NaN", "2"),
         ("Infinity", "1"), ("1", "-Infinity"), ("5e-324", "3"), ("0x10", " 4 "), ("5",), ("", "1"), ()]
A = "const a = Number(process.argv[2]);\nconst b = Number(process.argv[3]);\n"
F = "console.log(f(a));\nconsole.log(f(b));\nconsole.log(f(f(1)));\n"


def both(name, body):
    """The same program with const and with let."""
    return {f"{name}-{word}": (pairs, body.replace("KEY", word)) for word in ("const", "let")}


programs = {
    **both("local", "function f(x) { KEY y = x * 2, z = y + 1; return y * z; }\n" + A + F),
    **both("three-names", "function f(x) {\n  KEY y = x * 2, z = y - 1, w = z * y + x;\n  return w - y * z;\n}\n" + A + F),
    **both("module", "KEY a = Number(process.argv[2]), b = Number(process.argv[3]), c = a - b;\n"
           "console.log(a);\nconsole.log(b);\nconsole.log(c);\n"),
    # Commas in calls, parentheses, arrays, records, text and comments do not end an initializer.
    **both("nested-commas", "function g(x, y) { return x - y; }\n" + A +
           "KEY y = Math.max(a, b), z = g(y, Math.min(a, b)), w = g(g(z, 1), (a + 1));\n"
           "KEY o = { x: a, y: b }, xs = [a, b, 3], s = o.x + xs[1] * xs[2], t = ', q = 1, ';\n"
           "console.log(y);\nconsole.log(z);\nconsole.log(w);\nconsole.log(s);\nconsole.log(t);\n"),
    **both("comments", A + "KEY /* , */ y = a, // one, two\n  z /* = 3, q */ = y + 1 /* , */, w\n  = z * y\n"
           "console.log(w)\nconsole.log(z)\n"),
    **both("kinds", A + "KEY t = a < b, u = t ? a : b, v = !t, s = process.argv[2], w = s === '1';\n"
           "console.log(t);\nconsole.log(u);\nconsole.log(v);\nconsole.log(w);\n"),
    # Each initializer runs once, from left to right.
    **both("order", A + "let n = 1;\nfunction bump(d) { n = n * 2 + d; return n; }\n"
           "KEY y = bump(a), z = bump(b) - y, w = bump(1);\n"
           "console.log(y);\nconsole.log(z);\nconsole.log(w);\nconsole.log(n);\n"),
    **both("order-closures", "function start(cost) {\n  let left = 5;\n  return () => (left -= cost);\n}\n" + A +
           "KEY p = start(a), q = start(b), r = p;\nKEY y = p(), z = q() * y, w = r();\n"
           "console.log(y);\nconsole.log(z);\nconsole.log(w);\nconsole.log(p());\n"),
    "writes": (pairs, A + "let y = a, z = b, w = y - z;\nz += 1;\nif (a < b) { y = z * 2; w += y; } else { w = 3; }\nz++;\n"
               "console.log(y);\nconsole.log(z);\nconsole.log(w);\n"),
    "writes-straight": (pairs, "function f(x) {\n  let y = x * 2, z = y + 1;\n  z += y;\n  y -= z;\n  return y * z;\n}\n" + A + F),
    # A later call must not read the variables of an earlier one.
    "repeated-call": (pairs, "function f(x) {\n  let y = x * 2, z = y + 1, w = z + y;\n  w += x;\n  return y * z + w;\n}\n" + A +
                      "let q = 0;\nif (a < b) { q += f(a); }\nq += f(b);\nconsole.log(f(3));\nconsole.log(q);\n" + F),
    "repeated-body": (pairs, A + "let t = 0;\nconst xs = [{ v: a }, { v: b }];\nxs.push({ v: 3 });\n"
                      "for (const o of xs) { let y = o.v * 2, z = y + 1; y += z; t += y * z; }\nconsole.log(t);\n"),
    **both("loop-body", A + "let t = 0;\nfor (let i = 0; i < 5; i++) { KEY y = a + i, z = y * 2; t += z - b; }\nconsole.log(t);\n"),
    "loop-counter": (pairs, A + "let t = b, n = 0;\nwhile (t < 9 && n < 20) { t = t + 1; n++; }\nconsole.log(t);\nconsole.log(n);\n"),
    **both("method", "class P {\n  constructor(x) { this.x = x; }\n  f(k) { KEY y = this.x * k, z = y + 1; return y * z; }\n}\n" + A +
           "KEY o = new P(a), q = new P(b), s = o.f(2) - q.f(a);\nconsole.log(s);\nconsole.log(q.f(3));\n"),
    "without-value": (pairs, A + "let y, z = a, w;\nif (a < b) { y = b; }\nw = z + 1;\nconsole.log(y ?? z);\nconsole.log(z);\n"),
    # A name belongs to the block that declares it.
    **both("shadow-function", A + "const y = a * 10, z = b;\nfunction f(x) { KEY q = x, y = q + 1, z = y * 2; return y + z; }\n" + F +
           "console.log(y);\nconsole.log(z);\n"),
    **both("shadow-block", A + "KEY y = a, z = b;\n{\n  KEY q = y, z = q * 3, w = z + 1;\n  console.log(z);\n  console.log(w);\n}\n"
           "console.log(y);\nconsole.log(z);\n"),
    **both("shadow-branch", A + "let y = a, z = b;\nif (a < b) { KEY q = 1, z = a * 3, w = z + q; y = z + w; }\n"
           "console.log(y);\nconsole.log(z);\n"),
    "shadow-later": (pairs, A + "{ const z = a, y = z + 1; console.log(y); }\nlet z = b, y = z;\nconsole.log(y);\n"
                     "function f(x) { const y = x, z = y; return z * 2; }\n" + F),
    # `as` is an ordinary name outside import and export lists.
    **both("as", A + "KEY as = a * 2, y = as + b;\nconsole.log(as);\nconsole.log(y);\nconsole.log(as / b / 2);\n"),
    "as-written": (pairs, A + "let as = a;\nas += b;\nif (a < b) { as = as / 2; }\nas++;\nconsole.log(as);\n"),
    "as-parameter": (pairs, "function f(as) { return as * 2; }\nfunction g(x, as) { const y = as - x; return y / as; }\n" + A + F +
                     "console.log(g(a, b));\n"),
    "as-declarations": (pairs, "function as(x) { return x * 2; }\n" + A + "const o = { as: a };\nconsole.log(as(o.as) + b);\n"),
    "as-loop": (pairs, A + "let t = 0;\nfor (let as = 0; as < 4; as++) { t += a * as; }\nconsole.log(t);\n"),
    "as-shadow": (pairs, "const { min: as } = Math;\nfunction f(as) { return as * 2; }\nfunction g(x) { const y = x, as = y * 3; return as; }\n" +
                  A + F + "console.log(g(a));\nconsole.log(as(a, b));\n{ const as = a; console.log(as); }\nconsole.log(as(b, 1));\n"),
    "as-math-local": (pairs, "function f(x) { const { max: as } = Math; return as(1, x); }\n"
                      "function g(x) { const { floor: as } = Math; return as(x); }\n" + A + F + "console.log(g(a));\n"),
    "as-math-list": (pairs, "const { min: as } = Math;\n" + A + "const y = as(a, b), z = as(y, 1), w = as(as(z, y), a);\n"
                     "console.log(y);\nconsole.log(z);\nconsole.log(w);\n"),
}
# Every supported operation of Math, except those whose last bit depends on the library.
calls = {"(a)": ("floor", "ceil", "round", "trunc", "sign", "abs", "sqrt", "fround", "clz32"),
         "(a, b)": ("min", "max", "imul")}
for arguments, names in calls.items():
    for key in names:
        programs[f"as-math-{key}"] = (pairs, f"const {{ {key}: as }} = Math;\n" + A + f"console.log(as{arguments});\n")
programs["as-math-pi"] = (pairs, "const { PI: as } = Math;\n" + A + "console.log(as * a);\n")
# These operations can differ from Node in the last bit. Compare them with the plain call instead.
inexact = ("sin", "cos", "tan", "cbrt", "exp", "log", "log2", "log10", "atan", "asin", "acos", "pow", "hypot", "atan2")
for key in inexact:
    args = "(a, b)" if key in ("pow", "hypot", "atan2") else "(a)"
    programs[f"as-math-{key}"] = (pairs, f"const {{ {key}: as }} = Math;\n" + A +
                                  f"const x = as{args}, y = Math.{key}{args};\nconsole.log(x === y);\nconsole.log(x < y);\n")

# Node runs these programs. The compiler does not support them yet.
unsupported = {
    "for-head": A + "let t = 0;\nfor (let i = 0, n = 4; i < n; i++) { t += a; }\nconsole.log(t);\n",
    "for-head-unused": A + "let t = 0;\nfor (let i = 0, n = a; i < 4; i++) { t += n; }\nconsole.log(t);\n",
    # A function declaration cannot follow its call, with one name or several.
    "written-by-next": A + "let y = a, z = bump(b), w = y;\nfunction bump(d) { y += d; return y; }\nconsole.log(z + w);\n",
    "var": A + "var y = a, z = y + 1;\nconsole.log(z);\n",
    "comma-expression": A + "let y = (a, b), z = y;\nconsole.log(z);\n",
    "assignment-value": A + "let y = a, z = (y = b);\nconsole.log(y + z);\n",
    "pattern-first": A + "const { min } = Math, y = 2;\nconsole.log(min(a, y));\n",
    "pattern-last": A + "const y = 2, { min: as } = Math;\nconsole.log(as(a, y));\n",
    "pattern-default": "const { min: as = 1 } = Math;\n" + A + "console.log(as(a, b));\n",
    "pattern-array": A + "const [as] = [a];\nconsole.log(as);\n",
    "unknown-method": "const { tanh: as } = Math;\n" + A + "console.log(as(a));\n",
}
# Node rejects these programs or stops with an error. A packet is a failure.
invalid = {
    "forward": A + "KEY y = z, z = a;\nconsole.log(y + z);\n",
    "forward-self": A + "KEY y = a, z = z + 1;\nconsole.log(y + z);\n",
    "forward-local": "function f(x) { KEY y = z, z = x; return y * z; }\n" + A + F,
    "forward-hides-module": A + "const z = a + 5;\nfunction f(x) { KEY y = z, z = x; return y * z; }\n" + F,
    "forward-hides-module-self": A + "const z = a + 5;\nfunction f(x) { KEY y = x, z = Math.min(z, 1); return y * z; }\n" + F,
    "forward-hides-module-one": A + "const z = a + 5;\nfunction f(x) { KEY z = z + x; return z; }\n" + F,
    "forward-hides-block-self": A + "const z = a;\n{ KEY y = 1, z = z + y; console.log(y + z); }\n",
    "forward-hides-module-split": A + "const z = a + 5;\nfunction f(x) { KEY y = z; KEY z = x; return y * z; }\n" + F,
    "forward-hides-function": A + "function z(x) { return x; }\nfunction f(x) { KEY y = z(x), z = 1; return y * z; }\n" + F,
    "forward-hides-block": A + "const z = a;\n{ KEY y = z, z = b; console.log(y + z); }\n",
    "forward-hides-branch": A + "const z = a;\nfunction f(x) { let r = x; if (true) { r = z; KEY q = 1, z = 2; r += z; } return r; }\n" + F,
    "forward-call": A + "KEY y = f(1), z = a;\nfunction f(x) { return x + z; }\nconsole.log(y + z);\n",
    "forward-write": A + "KEY y = bump(1), z = a;\nfunction bump(d) { z = d; return d; }\nconsole.log(y + z);\n",
    "forward-as": A + "console.log(as);\nKEY as = a;\n",
    "forward-as-math": A + "const as = a;\nfunction f(x) { const y = as; const { min: as } = Math; return y; }\n" + F,
    "twice": A + "KEY y = a, y = b;\nconsole.log(y);\n",
    "twice-local": "function f(x) { KEY y = x, z = 1, y = x; return y; }\n" + A + F,
    "twice-block": A + "{ KEY y = a, y = b; console.log(y); }\n",
    "twice-parameter": "function f(x) { KEY y = x, x = 2; return y; }\n" + A + F,
    "twice-statements": A + "KEY y = a, z = b;\nKEY w = 1, z = a;\nconsole.log(z);\n",
    "twice-as": A + "KEY as = a;\nKEY y = 1, as = b;\nconsole.log(as);\n",
    "const-write": A + "const y = a, z = b;\nz = 1;\nconsole.log(z);\n",
    "const-write-first": A + "const y = a, z = b;\ny += 1;\nconsole.log(y);\n",
    "const-increment": A + "const y = a, z = b;\nz++;\nconsole.log(z);\n",
    "const-write-branch": A + "const y = a, z = b;\nif (true) { z = 1; }\nconsole.log(z);\n",
    "const-write-call": A + "const y = a, z = b;\nfunction bump(d) { z += d; return z; }\nconsole.log(bump(1));\n",
    "const-write-next": A + "const y = a, z = bump(b);\nfunction bump(d) { y += d; return y; }\nconsole.log(z);\n",
    "const-write-local": "function f(x) { const y = x, z = y; z = 2; return z; }\n" + A + F,
    "const-write-as": "const { min: as } = Math;\n" + A + "as = b;\nconsole.log(as(a, b));\n",
    "const-without-value": A + "const y = a, z;\nconsole.log(y);\n",
}
invalid = {f"{name}-{word}": body.replace("KEY", word) for name, body in invalid.items()
           for word in (("const", "let") if "KEY" in body else ("const",))}

M = 'import { MORE } from "./lib.mjs";\n' + A
modules = {
    "exported-list": {"main.mjs": M.replace("MORE", "y, z, f") + "const k = z * a, j = k + y;\nconsole.log(j);\nconsole.log(f(b));\n",
                      "lib.mjs": "const k = 4, j = k + 1;\nexport const y = j, z = y * k;\nexport function f(x) { let j = x * k, y = j + z; return y; }\n"},
    "exported-arguments": {"main.mjs": M.replace("MORE", "y, z") + "console.log(y - a);\nconsole.log(z - b);\n",
                           "lib.mjs": "export const y = Number(process.argv[2]), z = Number(process.argv[3]) + y;\n"},
    "import-renames": {"main.mjs": M.replace("MORE", "min as as, as as low") + "console.log(as(a, b));\nconsole.log(low(a));\n",
                       "lib.mjs": "export function min(x, y) { return Math.min(x, y); }\nexport function as(x) { return x * 3; }\n"},
    "import-same": {"main.mjs": M.replace("MORE", "as") + "const y = as * a, z = y + as;\nconsole.log(z);\n",
                    "lib.mjs": "export const as = 3;\n"},
    "import-as-as-as": {"main.mjs": M.replace("MORE", "as as as, g") + "console.log(as(a));\nconsole.log(g(b));\n",
                        "lib.mjs": "const { floor: as } = Math;\nexport function g(x) { return as(x); }\nfunction h(x) { return as(x) * 2; }\nexport { h as as };\n"},
    "export-renames": {"main.mjs": M.replace("MORE", "q, r") + "const as = 5;\nconsole.log(q(a) + as);\nconsole.log(r * b);\n",
                       "lib.mjs": "const as = 7, k = as + 1;\nfunction f(x) { return x * as; }\nexport { f as q, k as r };\n"},
}


def front(folder, name):
    compiler = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
    return subprocess.run([compiler, name, "out.osnc"], cwd=folder, env={"PATH": ""}, capture_output=True, text=True, timeout=60)


def refuse(item):
    name, body, valid = item
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp:
        (Path(tmp) / "main.mjs").write_text(body, encoding="utf-8")
        node = subprocess.run(["node", "main.mjs", "1", "2"], cwd=tmp, capture_output=True, text=True, timeout=5)
        done = front(tmp, "main.mjs")
        if (node.returncode == 0) != valid:
            return f"{name}: unexpected Node status {node.returncode} {node.stderr}"
        if done.returncode != 1 or (Path(tmp) / "out.osnc").exists() or "error[" not in done.stdout + done.stderr:
            return f"{name}: not refused {done.returncode} {done.stdout} {done.stderr}"
    return None


def link(item):
    name, files = item
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp:
        for key, body in files.items():
            (Path(tmp) / key).write_text(body, encoding="utf-8")
        done = front(tmp, "main.mjs")
        if done.returncode:
            return f"{name}: {done.stdout} {done.stderr}"
        build = subprocess.run([os.environ.get("OSNOVA", "osnova"), "build", "--forbid-busy", "-o", "out", "out.osnc"],
                               cwd=tmp, capture_output=True, text=True, timeout=60)
        if build.returncode:
            return f"{name}: {build.stdout} {build.stderr}"
        for args in pairs:
            want = subprocess.run(["node", "main.mjs", *args], cwd=tmp, capture_output=True, text=True, timeout=5)
            got = subprocess.run(["./out", *args], cwd=tmp, capture_output=True, text=True, timeout=5)
            if want.returncode or (got.returncode, got.stdout) != (0, want.stdout):
                return f"{name} {args}: Node {want.stdout} {want.stderr} native {got.returncode} {got.stdout} {got.stderr}"
    return None


def report(check, items, label):
    with ThreadPoolExecutor(3) as pool:
        failed = [text for text in pool.map(check, items) if text]
    print(*failed, sep="\n", end="\n" if failed else "")
    print(f"{len(items) - len(failed)}/{len(items)} {label}", flush=True)
    return not failed


if __name__ == "__main__":
    refused = [(name, body, True) for name, body in unsupported.items()] + [(name, body, False) for name, body in invalid.items()]
    passed = report(refuse, refused, "programs refused without a packet")
    passed = report(link, list(modules.items()), "linked programs matched Node") and passed
    compare(programs)
    if not passed:
        raise SystemExit(1)
