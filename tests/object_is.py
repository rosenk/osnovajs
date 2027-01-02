"""Object.is on primitive values must agree with Node. Run from the root."""
from concurrent.futures import ThreadPoolExecutor
from math import copysign, inf, nan
from pathlib import Path
import re
import subprocess
import tempfile

from functions import run

COMPILER = "target/osnovajs"
# Both zeros, neighbours of one, the ends of the range and NaN.
NUMBERS = [0.0, -0.0, 1.0, 0.9999999999999999, -1.0, 0.5, -0.5, 0.1, 5e-324, -5e-324, 2.0 ** 53, 1.7976931348623157e308, inf, -inf, nan]
# The same constants as JavaScript, and primitives of the other types.
OTHERS = ["true", "false", "undefined", "null", '""', '"0"', '"1"', '"NaN"', '"a"', '"true"', '"null"', '"undefined"', '"Ж"', '"😀"']


def javascript(x):
    return "NaN" if x != x else repr(x).replace("inf", "Infinity")


def same(x, y):
    return x != x and y != y or x == y and copysign(1, x) == copysign(1, y)


def compiled(name, source, *files):
    place = folder / name
    place.mkdir()
    for file, text in files:
        (place / file).write_text(text, encoding="utf-8")
    src = place / "main.mjs"
    src.write_text(source, encoding="utf-8")
    package = place / "main.osnc"
    made = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""})
    return src, package, made


def compare(case):
    name, source, runs, *files = case
    src, package, made = compiled(name, source, *files)
    assert made.returncode == 0, (name, made.stderr)
    binary = package.with_suffix("")
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for args, expected in runs:
        reference = subprocess.check_output(["node", src, *args], text=True, timeout=10)
        got = subprocess.check_output([binary, *args], text=True, env={"PATH": ""}, timeout=10)
        assert reference == got and expected in (None, got), (name, args, expected, reference, got)
    return len(runs)


def refuse(case):
    name, source, message, where = case
    src, package, made = compiled(f"refused-{name}", source)
    # Every example must be a valid program in Node.
    subprocess.run(["node", src, "1"], check=True, capture_output=True, timeout=10)
    error = re.sub(r"\x1b\[[0-9;]*m", "", made.stderr)
    assert made.returncode == 1 and not package.exists(), (name, error)
    site = source.index(where)
    line = source.count("\n", 0, site) + 1
    column = site - source.rfind("\n", 0, site)
    assert message in error and f":{line}:{column}\n" in error, (name, line, column, error)
    return 1


def exported(case):
    source, calls = case
    run(source, [(0, args, expected) for args, expected in calls])
    return len(calls)


def logs(*lines):
    return "".join(f"console.log({line});\n" for line in lines)


CONSTANTS = [javascript(x) for x in NUMBERS] + OTHERS
ALL = [f"Object.is({x}, {y})" for x in CONSTANTS for y in CONSTANTS]
ANSWERS = "".join(f"{str(same(x, y)).lower()}\n" for x in NUMBERS for y in NUMBERS)

N = "const n = Number(process.argv[2]);\n"
M = N + "const m = Number(process.argv[3]);\n"
S = "const s = process.argv[2];\nconst t = process.argv[3];\n"
NUMBER_RUNS = [([javascript(x)], None) for x in NUMBERS] + [([], None), (["word"], None)]
PAIR_RUNS = [([javascript(x), javascript(y)], None) for x in NUMBERS for y in NUMBERS]
TEXT_RUNS = [(list(args), None) for args in [(), ("",), ("", ""), ("a",), ("a", "a"), ("a", "b"), ("undefined",), ("undefined", "undefined"),
             ("null",), ("1",), ("NaN",), ("NaN", "NaN"), ("-0", "0"), ("Ж", "Ж"), ("Ж", "ж"), ("😀", "😀"), ("é", "e\u0301")]]
# A wrong operand for the zero of the other sign would show here.
ZEROS = ["n * 0", "n * -0", "-n", "n - n", "0 / n", "-0 / n", "Math.min(n, 0)", "Math.max(n, -0)", "Math.trunc(n)", "Math.round(n)",
         "Math.ceil(n)", "Math.abs(n)", "n % 1", "n | 0", "n"]

CASES = [
    ("numbers", logs(*(f"Object.is({javascript(x)}, {javascript(y)})" for x in NUMBERS for y in NUMBERS)), [([], ANSWERS)]),
    # One program has at most 4096 syntax nodes.
    *[(f"constants-{k}", logs(*ALL[k::3]), [([], None)]) for k in range(3)],
    *[(f"constant-control-{k}", logs(*(x.replace("Object.is(", "(").replace(", ", " === ") for x in ALL[k::3])), [([], None)]) for k in range(3)],
    ("constant-count", """let seen = "";
function note(x) { seen += x; return x; }
console.log(Object.is(), Object.is(undefined), Object.is(1), Object.is(1, 1, 2), Object.is(...[-0, 0]));
console.log(Object.is(note(1), note(2), note(3)), Object.is(note("a"), note("a")), seen);
console.log(Object?.is(0, -0), Object.is?.(0 / 0, NaN));
""", [([], "true true false true false\nfalse true 123aa\nfalse true\n")]),
    ("constant-objects", """const o = { a: 1 }, p = o, xs = [0], f = () => 1;
console.log(Object.is(o, p), Object.is(o, { a: 1 }), Object.is(xs, xs), Object.is(xs, [0]), Object.is(f, f), Object.is(f, () => 1));
console.log(Object.is(o, 1), Object.is(null, o), Object.is(xs, undefined), Object.is(new Float32Array([-0])[0], -0));
""", [([], "true false true false true false\nfalse false false true\n")]),
    ("constant-shadow", """console.log(Object.is(0, -0));
function f(Object) { return Object.is(0, -0); }
console.log(f({ is: (a, b) => a === b }));
{ const Object = { is(a, b) { return 7; } }; console.log(Object.is(1, 2)); }
console.log(Object.is(NaN, NaN), { is: (x) => x + 1 }.is(4));
""", [([], "false\ntrue\n7\ntrue 5\n")]),
    ("input-constants", N + logs(*(f"Object.is({x}, {y})" for c in CONSTANTS for x, y in (("n", c), (c, "n")))), NUMBER_RUNS),
    ("input-pairs", M + logs("Object.is(n, m)", "n === m", "n !== m", "Object.is(n, n)", "n === n"), PAIR_RUNS),
    ("input-control", N + logs("n === 0", "n === -0", "-0 === n", "n !== 0", "n === n", "n !== n", "Object.is(n, 0)", "n === 0"), NUMBER_RUNS),
    ("input-zeros", N + logs(*(f"Object.is({e}, {z})" for e in ZEROS for z in ("0", "-0", "NaN"))), NUMBER_RUNS),
    ("input-folded", N + logs(*ALL[::7]) + logs("n"), NUMBER_RUNS[:2]),
    ("input-text", S + logs(*(f"Object.is({x}, {y})" for c in OTHERS + ["NaN", "-0", "1"] for x, y in (("s", c), (c, "s")))), TEXT_RUNS),
    ("input-arguments", S + logs("Object.is(s, t)", "Object.is(t, s)", "Object.is(s, s)", "Object.is(s, process.argv[2])", "s === t"), TEXT_RUNS),
    ("input-booleans", N + logs("Object.is(n > 0, true)", "Object.is(false, n > 0)", "Object.is(n > 0, 1)", "Object.is(n > 0, Object.is(n, 1))",
     'Object.is(n > 0, "true")', "Object.is(n > 0, null)"), NUMBER_RUNS),
    # Each argument runs once, from left to right, and keeps its value.
    ("input-order", N + """let order = 0;
let x = -0;
function next(step) { order = order * 10 + step; return n; }
function move() { x = x + n; return x; }
console.log(Object.is(next(1), next(2)));
console.log(Object.is(next(3), "text"));
console.log(Object.is(null, next(4)));
console.log(order);
console.log(Object.is(x, move()));
console.log(Object.is(move(), x));
console.log(x);
""", NUMBER_RUNS),
    ("input-uses", N + """function is(a, b) { return Object.is(a, b); }
const minus = (a) => Object.is(a, -0) ? 1 : 2;
console.log(is(n, -0));
console.log(is("a", "a"));
console.log(is(n > 0, true));
console.log(minus(n));
if (Object.is(n, -0) && n === 0) console.log("minus"); else console.log("other");
console.log(!Object.is(n, 0) || n > 3);
console.log(Object.is(n, NaN) ? "NaN" : "number");
for (let i = 0; i < 3; i++) console.log(Object.is(i, n));
let kind = "a";
for (let i = 0; i < 2; i++) { console.log(Object.is(kind, "a")); kind = "b"; }
const record = { v: n, same: Object.is(n, 1) };
console.log(Object.is(record.v, n));
console.log(record.same);
class Box { constructor() { this.v = n; } same(x) { return Object.is(this.v, x); } }
const box = new Box();
console.log(box.same(0));
console.log(Object /* name */ . is(n, // value
  5e-324));
""", NUMBER_RUNS),
    ("input-characters", "const s = process.argv[2];\nlet n = 0;\nfor (let i = 0; i < s.length; i++) { if (Object.is(s[i], \"a\")) n += 1; }\nconsole.log(n);\n",
     [([x], None) for x in ("", "a", "banana", "Жa")]),
    # Presence is independent of the value, including both zeros and NaN.
    ("input-at", N + "const xs = [0, -0, 0 / 0];\n" +
     logs("Object.is(xs.at(n), undefined)", "Object.is(undefined, xs.at(n))",
          "xs.at(n) === undefined", "undefined === xs.at(n)"),
     [([i], ("true\n" if missing else "false\n") * 4)
      for i, missing in [("0", False), ("1", False), ("2", False), ("-1", False),
                         ("3", True), ("-4", True), ("NaN", False), ("Infinity", True)]]),
    ("input-map", S + 'const m = new Map([["a", 0]]);\nconst v = m.get(s);\n' + logs("Object.is(v, undefined)", "Object.is(undefined, v)"), TEXT_RUNS),
    ("input-shadow", N + """function f(Object) { return Object.is(1, 2); }
function g(NaN) { return Object.is(NaN, 1); }
console.log(f({ is(a, b) { return a + b; } }));
console.log(g(n));
{ const Object = { is(a, b) { return 9; } }; console.log(Object.is(n, 1)); }
console.log(Object.is(n, NaN));
class Box { constructor() { this.v = 1; } is(a, b) { return a - b; } }
const box = new Box();
console.log(box.is(n, 1));
""", NUMBER_RUNS),
    ("input-own", N + "const Object = { is(a, b) { return 7; } };\nconsole.log(Object.is(n, 1));\n", NUMBER_RUNS),
    ("modules", N + 'import { same } from "./same.mjs";\nimport { Object as Own } from "./own.mjs";\n' + logs("same(n, -0)", "Object.is(n, 0)", "Own.is(n, 1)"),
     NUMBER_RUNS, ("same.mjs", "export function same(a, b) { return Object.is(a, b); }\n"),
     ("own.mjs", "export const Object = { is(a, b) { return 7; } };\n")),
]

CALL = "[unsupported]: cannot compile call to `is()`"
OBJECT = "[unsupported]: cannot prove the identity of this object in Object.is"
UNKNOWN = "[unsupported]: cannot prove that this argument of Object.is is a primitive value"
COUNT = "[unsupported]: Object.is needs exactly two arguments here"
REFUSED = [
    ("record", N + "const o = { a: n };\nconsole.log(Object.is(n, 1));\nconsole.log(Object.is(o, o));\n", OBJECT, "o, o"),
    ("record-right", N + "const o = { a: n };\nconsole.log(Object.is(n, o));\n", OBJECT, "o));"),
    ("list", N + "const xs = [n, 1];\nconsole.log(Object.is(xs, xs));\n", OBJECT, "xs, xs"),
    ("instance", N + "class Box { constructor() { this.v = n; } }\nconst b = new Box();\nconsole.log(Object.is(b, b));\n", OBJECT, "b, b"),
    ("function", N + "function f() { return 1; }\nconsole.log(Object.is(f, n));\n", OBJECT, "f, n"),
    ("choice", N + 'console.log(Object.is(n > 1 ? "a" : 1, 1));\n', UNKNOWN, "n > 1"),
    ("sum", S + 'console.log(Object.is(s + "x", "ax"));\n', UNKNOWN, 's + "x"'),
    ("optional", S + 'const m = new Map([["a", 1]]);\nconsole.log(Object.is(1, m.get(s)));\n', UNKNOWN, "m.get"),
    ("none", N + "console.log(Object.is());\nconsole.log(n);\n", COUNT, "is()"),
    ("one", N + "console.log(Object.is(n));\n", COUNT, "is(n"),
    ("three", N + "console.log(Object.is(n, 1, 2));\n", COUNT, "is(n"),
    ("value", N + "const same = Object.is;\nconsole.log(same(n, 1));\n", "[unsupported]", "process.argv[2]"),
    ("own-function", N + "function Object(x) { return x; }\nObject.is = (a, b) => 7;\nconsole.log(Object.is(n, 1));\n",
     "[unsupported]: property read", "is = "),
    ("own-class", N + "class Object { static is(a, b) { return 7; } }\nconsole.log(Object.is(n, 1));\n", CALL, "is(n"),
    ("assigned", N + "Object.is = (a, b) => 7;\nconsole.log(Object.is(n, 1));\n", CALL, "is(n"),
    ("assigned-constant", "Object.is = (a, b) => 7;\nconsole.log(Object.is(1, 1));\n", CALL, "is(1"),
    ("keys", N + "console.log(Object.keys(n));\n", "[unsupported]: cannot compile call to `keys()`", "keys"),
    ("strict-null", S + "console.log(s === null);\n", "[unsupported]", "process.argv[2]"),
    ("exported-list", "/** @param {number[]} xs */\nexport function f(xs) { return Math.max(xs.length, 1) > 0 && Object.is(xs, xs); }\n", UNKNOWN, "xs, xs"),
    ("exported-count", "/** @param {number} n */\nexport function f(n) { return Object.is(n); }\n", COUNT, "is(n"),
]

ONE = "/** @param {number} n */\nexport function f(n)"
TWO = "/** @param {number} n\n * @param {number} m */\nexport function f(n, m)"
BOTH = "/** @param {boolean} c\n * @param {boolean} d */\nexport function f(c, d)"
EXPORTED = [
    (TWO + "{return Object.is(n,m);}", [([x, y], same(x, y)) for x in NUMBERS for y in NUMBERS]),
    (TWO + "{return n===m;}", [([x, y], x == y) for x in NUMBERS for y in NUMBERS]),
    *[(ONE + f"{{return Object.is(n,{javascript(y)});}}", [([x], same(x, y)) for x in NUMBERS]) for y in (0.0, -0.0, nan, 1.0, inf)],
    *[(ONE + f"{{return Object.is({y},n);}}", [([x], False) for x in (0.0, 1.0, nan)]) for y in ("true", "false", "undefined", "null", '"1"', '"NaN"')],
    (ONE + "{return Object.is(null,null)&&Object.is('a',\"a\")&&Object.is(undefined,undefined)&&!Object.is(null,undefined)&&!Object.is('a','b')&&n===1;}",
     [([1.0], True), ([2.0], False)]),
    (BOTH + "{return Object.is(c,d);}", [([x, y], x == y) for x in (True, False) for y in (True, False)]),
    (BOTH + "{return Object.is(c,1)||Object.is('true',d);}", [([True, True], False)]),
    # A whole counter has no negative zero, and each side runs once.
    (ONE + "{let k=0;for(let i=0;i<4;i++){if(Object.is(i,n))k+=1;if(Object.is(i,i))k+=10;if(Object.is(-0,i))k+=100;}return k;}",
     [([0.0], 41.0), ([-0.0], 40.0), ([3.0], 41.0), ([nan], 40.0)]),
]

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    with ThreadPoolExecutor(4) as pool:
        jobs = [(part, pool.submit(check, case)) for part, (check, cases) in
                enumerate([(compare, CASES), (refuse, REFUSED), (exported, EXPORTED)]) for case in cases]
        failed = [job.exception() for _, job in jobs if job.exception()]
    for error in failed:
        print("FAILED", error)
    if failed:
        raise SystemExit(1)
    runs, refused, calls = (sum(job.result() for p, job in jobs if p == part) for part in range(3))
print(f"{len(CASES)} programs matched Node on {runs} inputs, {calls} exported calls passed and {refused} programs were refused")
