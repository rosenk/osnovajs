"""Optional bitwise comparison of Math.expm1 with the local Node.

ECMAScript lets each engine round Math.expm1. This test requires the results
of Node for dynamic arguments, for constants that the package computes and
for constants that the compiler computes in a closed program.
Node prints the shortest decimal text that identifies one binary64 value,
so equal numbers have equal bits. All NaN values count as one value.

Each dynamic program also prints its argument. A wrong argument is a
difference of the input reader or the formatter, not of Math.expm1.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import random
import struct
import subprocess
import tempfile

BLOCK = 64
# One program holds this number of constant calls.
PART = 32
LN2 = math.log(2)
# The reciprocal exposes the sign of a zero result independently of the formatter.
DYNAMIC = """const x = Number(process.argv[2]);
const y = Math.expm1(x);
console.log(x);
console.log(y);
console.log(1 / y);
"""
SERIES = f"""const start = Number(process.argv[2]);
const step = Number(process.argv[3]);
for (let i = 0; i < {BLOCK}; i++) {{
  console.log(Math.expm1(start + i * step));
}}
"""
# Repeated calls feed each result to the next call, through a destructured name.
REPEAT = """const { expm1 } = Math;
let x = Number(process.argv[2]);
for (let i = 0; i < 24; i++) {
  x = expm1(x / 2);
  console.log(x);
}
console.log(expm1(Math.log1p(x)) + expm1(-x / 2) * Math.expm1(x) - Math.exp(x));
"""
# The compiler computes these values. The package contains only the results.
CLOSED = """const all = [LIST].map(x => Math.expm1(x));
for (const y of all) {
  console.log(y);
  console.log(1 / y);
}
"""
# Ordinary expressions around a constant call. The compiler computes most
# of them. The command-line runtime computes the forms in RUNTIME, because
# the evaluator has no Math.log1p, toFixed, object patterns or such a class.
RUNTIME = {"nested", "fixed", "destructured", "alias", "class"}
FORMS = {
    "expression": "const a = 1e-10 * 3;\nconsole.log(Math.expm1(a) + Math.expm1(-(a / 2)));\n",
    "nested": "console.log(Math.expm1(Math.log1p(Math.expm1(-0.75))));\n",
    "negative zero": "console.log(1 / Math.expm1(-0));\nconsole.log(-Math.expm1(0));\n",
    "function": "function f(x) { return Math.expm1(x) * 2; }\nconsole.log(f(0.5));\n",
    "recursion": "function f(n) { return n === 0 ? 0 : Math.expm1(n) + f(n - 1); }\nconsole.log(f(5));\n",
    "loop": "const a = [0.1, 0.2];\nlet s = 0;\nfor (let i = 0; i < a.length; i++) { s += Math.expm1(a[i]); }\nconsole.log(s);\n",
    "template": "console.log(`${Math.expm1(0.5)}`);\n",
    "fixed": "console.log(Math.expm1(0.5).toFixed(3));\n",
    "choice": "const x = Math.expm1(-1e-20);\nconsole.log(x < 0 ? x : 1);\n",
    "direct": "".join(f"console.log(Math.expm1({x}));\n" for x in ("1", "-0", "-50", "710", "1e-20")),
    "destructured": "const { expm1 } = Math;\nconsole.log(expm1(-0));\nconsole.log(expm1(1e-20));\n",
    "alias": "const { expm1: grow } = Math;\nconsole.log(grow(0.25));\n",
    "class": "class A { constructor(x) { this.x = x; } f() { return Math.expm1(this.x); } }\nconst a = new A(0.5);\nconsole.log(a.f());\n",
    "record": "const o = { a: Math.expm1(0.5), b: [1, 2] };\nconsole.log(o.a, o.b.length);\n",
    "closure": "const mk = k => x => Math.expm1(x * k);\nconst f = mk(2);\nconsole.log(f(0.25));\n",
    "NaN": "console.log(Math.expm1(NaN));\nconsole.log(Math.expm1(0 / 0));\n",
    "own method": "class A { expm1(x) { return x + 1; } }\nconsole.log(new A().expm1(0.5));\n",
    "own record": "const o = { expm1: x => x + 1 };\nconsole.log(o.expm1(0.5));\n",
    "own function": "function expm1(x) { return x + 1; }\nconsole.log(expm1(1));\n",
    "own Math": "const Math = { expm1: x => x + 1 };\nconsole.log(Math.expm1(1));\n",
}


def number(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def text(x):
    """Return a decimal text that JavaScript reads back as the same value."""
    return "NaN" if x != x else repr(x).replace("inf", "Infinity")


def bits(line):
    x = float(line)
    return "NaN" if x != x else struct.pack(">d", x).hex()


def around(x, count=3):
    """Return x and its nearest binary64 neighbours on both sides."""
    result, low, high = [x], x, x
    for _ in range(count):
        low, high = math.nextafter(low, -math.inf), math.nextafter(high, math.inf)
        result += [low, high]
    return result


def translate(folder, name, source):
    src, packet = folder / f"{name}.mjs", folder / f"{name}.osnc"
    src.write_text(source)
    done = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""},
                          capture_output=True, text=True)
    return done, packet


def build(folder, name, source):
    done, packet = translate(folder, name, source)
    assert done.returncode == 0, (name, done.stdout, done.stderr)
    exe = folder / name
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    return exe


def native(exe, rows):
    def run(row):
        return subprocess.check_output([exe, *row], text=True, timeout=5).splitlines()
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(run, rows))


def node(source, rows):
    """Run the same module once for each row of arguments in one Node process."""
    body = f"""
    const rows = {json.dumps(rows)}, log = console.log, all = [];
    for (const row of rows) {{
      const process = {{ argv: ["", "", ...row] }}, lines = [];
      console.log = x => lines.push(Object.is(x, -0) ? "-0" : String(x));
      {{ {source} }}
      all.push(lines);
    }}
    log(JSON.stringify(all));
    """
    return json.loads(subprocess.check_output(["node", "--input-type=module", "-e", body], text=True))


def compare(label, labels, got, want):
    assert len(labels) == len(got) == len(want), (label, len(labels), len(got), len(want))
    wrong = [(x, a, b) for x, a, b in zip(labels, got, want) if a != b or bits(a) != bits(b)]
    print(f"{label}: {len(want) - len(wrong)} of {len(want)} results agree with Node", flush=True)
    for x, a, b in wrong[:5]:
        print(f"  {x}: native {a}, Node {b}")
    return len(wrong)


def flat(rows):
    return [line for row in rows for line in row]


special = [0.0, -0.0, math.nan, math.inf, -math.inf, 1.0, -1.0, 2.0, -2.0, 0.5, -0.5,
           -37.0, -40.0, -745.0, -1000.0, 710.0, 1e308, -1e308, 5e-324, -5e-324]
# Thresholds of the high word: a result equal to x, the reduction by ln(2)
# and the result -1. Then overflow and the first and last finite arguments.
edges = [number(word << 32) for word in (0x3c900000, 0x3fd62e43, 0x3ff0a2b2, 0x4043687a, 0x40862e42)]
edges += [709.782712893384, 56 * LN2, 0.25, 2.0 ** -1074, 2.0 ** -1022, 1.7976931348623157e308]
values = special + [v for x in edges for s in (x, -x) for v in around(s)]
# Arguments next to zero down to the last binary64 step.
values += [s * 2.0 ** -k * f for k in range(1, 70) for s in (1, -1) for f in (1.0, 1.3)]
# Each power of two and each change of the reduction has its own rounding.
for k in (*range(1, 24), *range(54, 60), 100, 512, 1021, 1022, 1023, 1024):
    for half in (k - 0.5, k, k + 0.5):
        values += [s * x for s in (1, -1) for x in around(half * LN2, 1)]
rng = random.Random(25)
for low, high, count in [(-1, 1, 300), (-2, 2, 150), (-40, 40, 200), (-60, 0, 100), (0, 710, 200),
                         (-1e-8, 1e-8, 100), (709, 709.79, 30), (-0.3, -0.2, 50)]:
    values += [rng.uniform(low, high) for _ in range(count)]
values += [number(rng.getrandbits(64)) for _ in range(300)]
# Random subnormal arguments of both signs.
values += [number(rng.getrandbits(52) | rng.getrandbits(1) << 63) for _ in range(50)]
inputs = list(dict.fromkeys(text(x) for x in values))
assert {"0.0", "-0.0", "5e-324", "-5e-324", "NaN", "Infinity", "-Infinity"} <= set(inputs)

series = [[text(rng.uniform(low, high)), text(rng.uniform(0, (high - low) / BLOCK))]
          for low, high, count in [(-1, 1, 150), (-40, 40, 100), (0, 710, 100), (709, 709.79, 20),
                                   (-1e-7, 1e-7, 50), (-1e-15, 1e-15, 20)]
          for _ in range(count)]

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    print("Node", subprocess.check_output(["node", "--version"], text=True).strip())
    rows = [[x] for x in inputs]
    got = native(build(folder, "dynamic", DYNAMIC), rows)
    want = node(DYNAMIC, rows)
    assert all(len(row) == 3 for row in got)
    wrong = 0
    for i, label in enumerate(("argument", "expm1", "reciprocal of expm1")):
        wrong += compare(label, inputs, [row[i] for row in got], [row[i] for row in want])
    known = {x: row[1] for x, row in zip(inputs, got)}
    assert known["0.0"] == "0" and known["-0.0"] == "-0" and known["-Infinity"] == "-1"
    assert known["709.782712893384"] != "Infinity" == known["709.7827128933841"]

    labels = [f"{a} + {i} * {b}" for a, b in series for i in range(BLOCK)]
    wrong += compare("series", labels, flat(native(build(folder, "series", SERIES), series)),
                     flat(node(SERIES, series)))

    rows = [[x] for x in inputs[::7]]
    got, want = native(build(folder, "repeat", REPEAT), rows), node(REPEAT, rows)
    labels = [f"{x} after {i + 1}" for x, in rows for i in range(25)]
    wrong += compare("repeated calls", labels, flat(got), flat(want))

    # Literal arguments must agree with Node and with the dynamic program.
    # Also check that literal calls and a dynamic call can share a program.
    # Lowering refuses the name NaN as an argument, so 0 / 0 stands for it.
    chosen = list(dict.fromkeys(inputs[:180] + inputs[180::12]))
    spelling = ["0 / 0" if x == "NaN" else x for x in chosen]
    got = []
    for start in range(0, len(chosen), PART):
        source = "".join(f"console.log(Math.expm1({x}));\n" for x in spelling[start:start + PART])
        lines, = native(build(folder, f"literal{start}", source + DYNAMIC), [[chosen[start]]])
        assert lines[-2] == lines[0] == known[chosen[start]], (chosen[start], lines)
        got += lines[:-3]
    literals = "".join(f"console.log(Math.expm1({x}));\n" for x in spelling)
    wrong += compare("literal", chosen, got, node(literals, [[]])[0])
    assert got == [known[x] for x in chosen], "literal and dynamic arguments disagree"

    got, want = [], []
    for start in range(0, len(chosen), PART):
        source = CLOSED.replace("LIST", ", ".join(spelling[start:start + PART]))
        exe = build(folder, f"closed{start}", source)
        # The command-line runtime takes more than 700 KB.
        assert exe.with_suffix(".osnc").stat().st_size < 65536, "the compiler did not compute the values"
        got += native(exe, [[]])[0]
        want += node(source, [[]])[0]
    labels = [f"{name} of {x}" for x in chosen for name in ("expm1", "reciprocal")]
    wrong += compare("closed program", labels, got, want)
    assert got[::2] == [known[x] for x in chosen], "closed and dynamic arguments disagree"

    for i, (name, source) in enumerate(FORMS.items()):
        exe = build(folder, f"form{i}", source)
        small = exe.with_suffix(".osnc").stat().st_size < 65536
        assert small == (name not in RUNTIME), (name, "unexpected way of computation")
        got, = native(exe, [[]])
        # One log can print two values, so compare the whole lines here.
        want = subprocess.check_output(["node", "--input-type=module", "-e", source], text=True).splitlines()
        if got != want:
            print(f"  {name}: native {got}, Node {want}")
            wrong += 1
    print(f"{len(FORMS)} constant forms built")

    # A wrong number of arguments and similar names stay refused, as for Math.exp.
    head = "const x = Number(process.argv[2]);\n"
    for i, call in enumerate(("expm1()", "expm1(x, x)", "expm1", "expM1(x)", "expm(x)", "expm12(x)")):
        done, packet = translate(folder, f"refused{i}", f"{head}console.log(Math.{call});\n")
        assert done.returncode != 0 and not packet.exists() and "[unsupported]" in done.stdout + done.stderr, \
            (call, done.returncode, done.stdout, done.stderr)
    print("6 unsupported forms are refused")
assert not wrong, f"{wrong} results differ from Node"
