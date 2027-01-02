"""Optional bitwise comparison of Math.log1p with the local Node.

ECMAScript lets each engine round Math.log1p. This test requires the results
of Node for dynamic arguments, literal arguments and repeated calls.
Node prints the shortest decimal text that identifies one binary64 value,
so equal numbers have equal bits. All NaN values count as one value.

Each dynamic program also prints its argument. A wrong argument is a
difference of the input reader or the formatter, not of Math.log1p.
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
# Exercise 35 log calls per full batch, including the three dynamic outputs.
PART = 32
# The reciprocal exposes the sign of a zero result independently of the formatter.
DYNAMIC = """const x = Number(process.argv[2]);
const y = Math.log1p(x);
console.log(x);
console.log(y);
console.log(1 / y);
"""
SERIES = f"""const start = Number(process.argv[2]);
const step = Number(process.argv[3]);
for (let i = 0; i < {BLOCK}; i++) {{
  console.log(Math.log1p(start + i * step));
}}
"""
# Repeated calls feed each result to the next call, through a destructured name.
REPEAT = """const { log1p } = Math;
let x = Number(process.argv[2]);
for (let i = 0; i < 24; i++) {
  x = log1p(x);
  console.log(x);
}
console.log(log1p(log1p(Math.exp(x))) + log1p(-x / 2) * Math.log1p(x));
"""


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
           1e308, -1e308, 5e-324, -5e-324]
# Thresholds of the high word: tiny results, the quadratic, the direct interval
# and the sums without a correction. Then the first and last finite arguments.
edges = [number(word << 32) for word in (0x3c900000, 0x3e200000, 0x3fd2bec4, 0x3fd2bec5,
                                         0x3fda827a, 0x3ff00000, 0x43400000)]
edges += [2.0 ** -1074, 2.0 ** -1022, 1.7976931348623157e308]
values = special + [v for x in edges for s in (x, -x) for v in around(s)]
# Arguments next to -1 on both sides, down to the last binary64 step.
values += around(-1.0, 12) + [s * 2.0 ** -k - 1.0 for k in range(1, 54) for s in (1, -1)]
# 1 + x near a power of two, near sqrt(2) times a power of two and near the
# limits of the short polynomial, where |f| < 2^-20.
for k in (*range(-52, 60, 4), -1, 1, 2, 3, 53, 54, 100, 1000, 1023):
    for factor in (1.0, math.sqrt(2), 1 + 2.0 ** -20, 1 - 2.0 ** -20, 1 + 2.0 ** -21):
        values += around(factor * 2.0 ** k - 1.0, 1)
rng = random.Random(18)
for low, high, count in [(-1, 1, 300), (-1, -0.99, 100), (-0.3, -0.28, 50), (0.4, 0.43, 50),
                         (0, 1000, 150), (0, 2.0 ** 55, 50), (-1e-8, 1e-8, 100)]:
    values += [rng.uniform(low, high) for _ in range(count)]
values += [number(rng.getrandbits(64)) for _ in range(300)]
# Random subnormal arguments of both signs.
values += [number(rng.getrandbits(52) | rng.getrandbits(1) << 63) for _ in range(50)]
inputs = list(dict.fromkeys(text(x) for x in values))
assert {"0.0", "-0.0", "-1.0", "5e-324", "-5e-324", "NaN", "Infinity", "-Infinity"} <= set(inputs)

series = [[text(rng.uniform(low, high)), text(rng.uniform(0, (high - low) / BLOCK))]
          for low, high, count in [(-1, 1, 150), (-1, -0.9, 50), (-1.01, -0.99, 20), (0, 1000, 100),
                                   (-1e-7, 1e-7, 50), (0, 1e300, 20)]
          for _ in range(count)]

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    print("Node", subprocess.check_output(["node", "--version"], text=True).strip())
    rows = [[x] for x in inputs]
    got = native(build(folder, "dynamic", DYNAMIC), rows)
    want = node(DYNAMIC, rows)
    assert all(len(row) == 3 for row in got)
    wrong = 0
    for i, label in enumerate(("argument", "log1p", "reciprocal of log1p")):
        wrong += compare(label, inputs, [row[i] for row in got], [row[i] for row in want])
    known = {x: row[1] for x, row in zip(inputs, got)}
    assert known["0.0"] == "0" and known["-0.0"] == "-0" and known["-1.0"] == "-Infinity"

    labels = [f"{a} + {i} * {b}" for a, b in series for i in range(BLOCK)]
    wrong += compare("series", labels, flat(native(build(folder, "series", SERIES), series)),
                     flat(node(SERIES, series)))

    rows = [[x] for x in inputs[::7]]
    got, want = native(build(folder, "repeat", REPEAT), rows), node(REPEAT, rows)
    labels = [f"{x} after {i + 1}" for x, in rows for i in range(25)]
    wrong += compare("repeated calls", labels, flat(got), flat(want))

    # Literal arguments must agree with Node and with the dynamic program.
    # Also check that literal calls and a dynamic call can share a program.
    # It refuses the name NaN as an argument, so 0 / 0 stands for it.
    chosen = list(dict.fromkeys(inputs[:120] + inputs[120::14]))
    spelling = ["0 / 0" if x == "NaN" else x for x in chosen]
    got = []
    for start in range(0, len(chosen), PART):
        source = "".join(f"console.log(Math.log1p({x}));\n" for x in spelling[start:start + PART])
        lines, = native(build(folder, f"literal{start}", source + DYNAMIC), [[chosen[start]]])
        assert lines[-2] == lines[0] == known[chosen[start]], (chosen[start], lines)
        got += lines[:-3]
    literals = "".join(f"console.log(Math.log1p({x}));\n" for x in spelling)
    wrong += compare("literal", chosen, got, node(literals, [[]])[0])
    assert got == [known[x] for x in chosen], "literal and dynamic arguments disagree"

    # No argv access should be needed to select the math helper.
    for name, prefix, method in (("direct", "", "Math.log1p"),
                                 ("destructured", "const { log1p } = Math;\n", "log1p")):
        labels = ["1", "-0", "-1", "-2", "1e-20"]
        source = prefix + "".join(f"console.log({method}({x}));\n" for x in labels)
        got, = native(build(folder, name, source), [[]])
        wrong += compare(name, labels, got, node(source, [[]])[0])

    # A wrong number of arguments and similar names stay refused, as for Math.exp.
    head = "const x = Number(process.argv[2]);\n"
    for i, call in enumerate(("log1p()", "log1p(x, x)", "log1p", "log1P(x)", "log1(x)", "log1p2(x)")):
        done, packet = translate(folder, f"refused{i}", f"{head}console.log(Math.{call});\n")
        assert done.returncode != 0 and not packet.exists() and "[unsupported]" in done.stdout + done.stderr, \
            (call, done.returncode, done.stdout, done.stderr)
    print("6 unsupported forms are refused")
assert not wrong, f"{wrong} results differ from Node"
