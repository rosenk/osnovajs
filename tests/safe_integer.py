"""Number.isSafeInteger and the two safe limits must agree with Node."""
from concurrent.futures import ThreadPoolExecutor
from math import inf, nan
from pathlib import Path
import re
import subprocess
import tempfile

from functions import run

COMPILER = "target/osnovajs"
LIMIT = 2.0 ** 53 - 1
# Each limit has its two neighbours among the binary64 values.
SAFE = [0.0, -0.0, 1.0, -1.0, 2.0 ** 52, LIMIT - 1, 1 - LIMIT, LIMIT, -LIMIT]
UNSAFE = [0.5, -0.5, 5e-324, 2.0 ** 52 - 0.5, 0.5 - 2.0 ** 52, 2.0 ** 53, -(2.0 ** 53),
          2.0 ** 53 + 2, -(2.0 ** 53) - 2, 2.0 ** 64, 1.7976931348623157e308, nan, inf, -inf]


def javascript(x):
    return "NaN" if x != x else repr(x).replace("inf", "Infinity")


def compiled(name, source):
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    made = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""})
    return src, package, made


def compare(case):
    name, source, runs = case
    src, package, made = compiled(name, source)
    assert made.returncode == 0, (name, made.stderr)
    binary = folder / name
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for args, expected in runs:
        reference = subprocess.check_output(["node", src, *args], text=True, timeout=10)
        got = subprocess.check_output([binary, *args], text=True, env={"PATH": ""}, timeout=10)
        assert reference == got and expected in (None, got), (name, args, expected, reference, got)
    return len(runs)


def refuse(case):
    name, source, message, where = case
    src, package, made = compiled(name, source)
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


INPUT = "const n = Number(process.argv[2]);\n"
VALUES = [([javascript(x)], f"{str(x in SAFE).lower()}\n") for x in SAFE + UNSAFE] + [([], "false\n"), (["text"], "false\n")]
SOME = [([x], None) for x in ["7", "0.5", "NaN", "9007199254740990", "9007199254740991", "9007199254740992", "-9007199254740992"]]

INDEX = "const xs = [4, 7, 9]; console.log(Number.isSafeInteger(n) && n >= 0 && n < xs.length ? xs[n] : -1);"
INDICES = [([str(x)], f"{y}\n") for x, y in [("-0", 4), (1, 7), (2, 9), (3, -1), (-1, -1), (0.5, -1), ("NaN", -1), ("Infinity", -1), (9007199254740992, -1)]]

CASES = [
    ("guard-safe", INPUT + INDEX, INDICES),
    ("guard-integer", INPUT + INDEX.replace("isSafeInteger", "isInteger"), INDICES),
    ("values", "".join(f"console.log(Number.isSafeInteger({javascript(x)}));\n" for x in SAFE + UNSAFE),
     [([], "true\n" * len(SAFE) + "false\n" * len(UNSAFE))]),
    ("limits", """console.log(Number.MAX_SAFE_INTEGER, Number.MIN_SAFE_INTEGER);
console.log(Number.isSafeInteger(Number.MAX_SAFE_INTEGER), Number.isSafeInteger(Number.MAX_SAFE_INTEGER + 1));
console.log(Number.isSafeInteger(Number.MIN_SAFE_INTEGER), Number.isSafeInteger(Number.MIN_SAFE_INTEGER - 1));
""", [([], "9007199254740991 -9007199254740991\ntrue false\ntrue false\n")]),
    ("types", """console.log(Number.isSafeInteger("5"), Number.isSafeInteger(""), Number.isSafeInteger(true), Number.isSafeInteger(false));
console.log(Number.isSafeInteger(null), Number.isSafeInteger(undefined), Number.isSafeInteger());
console.log(Number.isSafeInteger([5]), Number.isSafeInteger({ n: 5 }), Number.isSafeInteger(() => 5));
""", [([], "false false false false\nfalse false false\nfalse false false\n")]),
    ("order", """let seen = "";
function note(x) { seen += x; return x; }
console.log(Number.isSafeInteger(note(1), note(2), note(3)), seen);
console.log(Number.isSafeInteger(note("a")), Number.isSafeInteger(note(4)), seen);
""", [([], "true 123\nfalse true 123a4\n")]),
    ("shadowed", """const Number = { MAX_SAFE_INTEGER: 7, isSafeInteger(x) { return x + 1; } };
console.log(Number.MAX_SAFE_INTEGER, Number.isSafeInteger(0.5));
""", [([], "7 1.5\n")]),
    ("shadowed-parameter", """function f(Number) { return Number.isSafeInteger(Number.MIN_SAFE_INTEGER); }
console.log(f({ MIN_SAFE_INTEGER: 3, isSafeInteger: (x) => x * 2 }), Number.isSafeInteger(0.5));
""", [([], "6 false\n")]),
    ("other-owner", """const box = { MAX_SAFE_INTEGER: 3, isSafeInteger: (x) => x + 1 };
console.log(box.MAX_SAFE_INTEGER, box.isSafeInteger(4));
""", [([], "3 5\n")]),
    ("input", INPUT + "console.log(Number.isSafeInteger(n));\n", VALUES),
    ("input-number-types", INPUT + """console.log(Number.isInteger(n));
console.log(Number.isSafeInteger(n));
console.log(!Number.isSafeInteger(n));
console.log(Number.isSafeInteger(n + 1));
console.log(Number.isSafeInteger(n) ? 1 : 2);
if (Number.isSafeInteger(n) && n > 3) console.log("large"); else console.log("other");
""", SOME),
    ("input-types", INPUT + """const text = process.argv[2];
console.log(Number.isSafeInteger(text));
console.log(Number.isSafeInteger("5"));
console.log(Number.isSafeInteger(true));
console.log(Number.isSafeInteger(n > 3));
console.log(Number.isSafeInteger(null));
console.log(Number.isSafeInteger(undefined));
console.log(n);
""", SOME + [([], None)]),
    ("input-limits", INPUT + """console.log(Number.MAX_SAFE_INTEGER);
console.log(Number.MIN_SAFE_INTEGER);
console.log(n >= Number.MIN_SAFE_INTEGER && n <= Number.MAX_SAFE_INTEGER);
console.log(n > Number.MAX_SAFE_INTEGER ? Number.MAX_SAFE_INTEGER : n);
console.log(Math.max(n, Number.MIN_SAFE_INTEGER));
const top = Number.MAX_SAFE_INTEGER;
console.log(Number.isSafeInteger(top));
console.log(n - top);
""", SOME),
    ("input-once", INPUT + """let count = 0;
function next(x) { count = count * 10 + x; return n; }
const first = Number.isSafeInteger(next(1));
const both = Number.isSafeInteger(next(2)) === Number.isSafeInteger(next(3));
console.log(first);
console.log(both);
console.log(count);
""", SOME),
    ("input-calls", INPUT + """function safe(x) { return Number.isSafeInteger(x); }
const arrow = (x) => Number.isSafeInteger(x) ? 1 : 0;
console.log(safe(n));
console.log(arrow(n));
console.log(safe("5"));
console.log(safe(false));
for (let i = 0; i < 2; i++) console.log(Number.isSafeInteger(n + i));
""", SOME),
]

UNKNOWN = "[unsupported]: cannot compile call to `isSafeInteger()`"
REFUSED = [
    ("guard-assigned", INPUT + "Number.isSafeInteger = x => true;\n" + INDEX, UNKNOWN, "isSafeInteger(n)"),
    ("guard-local", "const text = process.argv[2]; const n = 1;\nconst Number = { isSafeInteger: x => true };\n" + INDEX,
     UNKNOWN, "isSafeInteger(n)"),
    ("object", INPUT + "console.log(Number.isSafeInteger({ n }));\n", UNKNOWN, "isSafeInteger"),
    ("list", INPUT + "console.log(Number.isSafeInteger([n]));\n", UNKNOWN, "isSafeInteger"),
    ("none", INPUT + "console.log(Number.isSafeInteger());\n", UNKNOWN, "isSafeInteger"),
    ("two", INPUT + "console.log(Number.isSafeInteger(n, 1));\n", UNKNOWN, "isSafeInteger"),
    ("own-function", "const text = process.argv[2];\nfunction Number(x) { return x; }\nconsole.log(Number.isSafeInteger(5));\n"
     "console.log(text);\n", UNKNOWN, "isSafeInteger"),
    ("own-class", "const text = process.argv[2];\nclass Number { static isSafeInteger(x) { return 9; } }\n"
     "console.log(Number.isSafeInteger(5));\nconsole.log(text);\n", UNKNOWN, "isSafeInteger(5)"),
    ("assigned", INPUT + "Number.isSafeInteger = (x) => 1;\nconsole.log(Number.isSafeInteger(n));\n", UNKNOWN, "isSafeInteger(n)"),
    ("math", "console.log(Math.isSafeInteger(1));\n", UNKNOWN, "isSafeInteger"),
    ("epsilon", INPUT + "console.log(Number.EPSILON);\nconsole.log(n);\n", "[unsupported]: property read", "EPSILON"),
]

NUMBER = "/** @param {number} n */\nexport function f(n)"
EXPORTED = [
    (NUMBER + "{return Number.isSafeInteger(n);}", [([x], x in SAFE) for x in SAFE + UNSAFE]),
    ("/** @param {boolean} c */\nexport function f(c){return Number.isSafeInteger(c);}", [([True], False), ([False], False)]),
    (NUMBER + "{return n>Number.MAX_SAFE_INTEGER?Number.MAX_SAFE_INTEGER:n<Number.MIN_SAFE_INTEGER?Number.MIN_SAFE_INTEGER:n;}",
     [([5.5], 5.5), ([2.0 ** 60], LIMIT), ([-inf], -LIMIT), ([nan], nan), ([LIMIT], LIMIT)]),
    ("/** @param {number[]} xs\n * @param {number} i */\n"
     "export function f(xs,i){return Number.isSafeInteger(i)&&i>=0&&i<xs.length?xs[i]:-5;}",
     [([[4.0, 6.0], x], y) for x, y in [(-0.0, 4.0), (1.0, 6.0), (2.0, -5.0), (0.5, -5.0), (-1.0, -5.0), (nan, -5.0), (inf, -5.0)]]),
]

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    with ThreadPoolExecutor(4) as pool:
        runs = sum(pool.map(compare, CASES))
        refused = sum(pool.map(refuse, REFUSED))
        calls = sum(pool.map(exported, EXPORTED))
print(f"{len(CASES)} programs matched Node on {runs} inputs, {calls} exported calls passed and {refused} programs were refused")
