"""Optional bitwise comparison of Math.exp with the local Node.

ECMAScript lets each engine round Math.exp. This test requires the results
of Node for dynamic arguments and for literal arguments.
Node prints the shortest decimal text that identifies one binary64 value,
so equal numbers have equal bits. All NaN values count as one value.
"""
import json
import math
from pathlib import Path
import random
import struct
import subprocess
import tempfile

BLOCK = 64
DYNAMIC = "const x = Number(process.argv[2]);\nconsole.log(Math.exp(x));\n"
SERIES = f"""const start = Number(process.argv[2]);
const step = Number(process.argv[3]);
for (let i = 0; i < {BLOCK}; i++) {{
  console.log(Math.exp(start + i * step));
}}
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


def build(folder, name, source):
    src, packet, exe = folder / f"{name}.mjs", folder / f"{name}.osnc", folder / name
    src.write_text(source)
    subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    return exe


def node(source, rows):
    """Run the same module once for each row of arguments in one Node process."""
    body = f"""
    const rows = {json.dumps(rows)};
    for (const row of rows) {{
      const process = {{ argv: ["", "", ...row] }};
      {source}
    }}
    """
    return subprocess.check_output(["node", "--input-type=module", "-e", body],
                                   text=True).splitlines()


def compare(label, labels, got, want):
    assert len(labels) == len(got) == len(want), (label, len(labels), len(got), len(want))
    wrong = [(x, a, b) for x, a, b in zip(labels, got, want) if a != b or bits(a) != bits(b)]
    print(f"{label}: {len(want) - len(wrong)} of {len(want)} results agree with Node", flush=True)
    for x, a, b in wrong[:5]:
        print(f"  exp({x}): native {a}, Node {b}")
    return len(wrong)


special = [0.0, -0.0, math.nan, math.inf, -math.inf, 1.0, -1.0, 2.0, -2.0,
           -1.1962890625, -0.624193694501051, 710.0, -746.0, 1e308, -1e308]
edges = [5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
         2.0 ** -54, 2.0 ** -53, 2.0 ** -28, math.log(2) / 2, 1.5 * math.log(2), 1.0,
         # Thresholds of the high word in the argument reduction.
         number(0x3e300000 << 32), number(0x3fd62e43 << 32), number(0x3ff0a2b2 << 32),
         # Overflow, the last power of two, the first subnormal result and underflow.
         709.782712893384, 1023.5 * math.log(2), 708.3964185322641, 1021.5 * math.log(2),
         1022.5 * math.log(2), 745.1332191019411, 744.4400719213812]
values = special + [v for x in edges for s in (x, -x) for v in around(s)]
for k in (*range(1, 12), 512, 1020, 1021, 1022, 1023, 1024, 1074):
    for half in (k, k + 0.5):
        values += [s * x for s in (1, -1) for x in around(half * math.log(2), 1)]
rng = random.Random(12)
values += [rng.uniform(-746, 710) for _ in range(400)]
values += [rng.uniform(-2, 2) for _ in range(400)]
values += [rng.uniform(-745.2, -708) for _ in range(200)]
values += [number(rng.getrandbits(64)) for _ in range(300)]
# Random subnormal arguments of both signs.
values += [number(rng.getrandbits(52) | rng.getrandbits(1) << 63) for _ in range(50)]
inputs = list(dict.fromkeys(text(x) for x in values))

series = [[text(rng.uniform(low, high)), text(rng.uniform(0, (high - low) / BLOCK))]
          for low, high, count in [(-746, 710, 150), (-1, 1, 150), (-5, 5, 100),
                                   (-745.2, -708, 50), (709, 709.79, 20)]
          for _ in range(count)]

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    print("Node", subprocess.check_output(["node", "--version"], text=True).strip())
    exe = build(folder, "dynamic", DYNAMIC)
    dynamic = [subprocess.check_output([exe, x], text=True, timeout=5).rstrip("\n") for x in inputs]
    rows = [[x] for x in inputs]
    wrong = compare("dynamic", inputs, dynamic, node(DYNAMIC, rows))

    exe = build(folder, "series", SERIES)
    got = [line for row in series
           for line in subprocess.check_output([exe, *row], text=True, timeout=5).splitlines()]
    labels = [f"{a} + {i} * {b}" for a, b in series for i in range(BLOCK)]
    wrong += compare("series", labels, got, node(SERIES, series))

    # Literal arguments must agree with Node and with the dynamic program.
    # The compiler refuses Math.exp in a program that reads no input, so each
    # program also prints the result for one argument of the command line.
    # It also refuses the name NaN as an argument, so 0 / 0 stands for it.
    known = dict(zip(inputs, dynamic))
    chosen = inputs[:100] + inputs[100::12]
    spelling = ["0 / 0" if x == "NaN" else x for x in chosen]
    got = []
    for start in range(0, len(chosen), 8):
        part = chosen[start:start + 8]
        source = "".join(f"console.log(Math.exp({x}));\n" for x in spelling[start:start + 8])
        exe = build(folder, f"literal{start}", source + DYNAMIC)
        *lines, last = subprocess.check_output([exe, part[0]], text=True, timeout=5).splitlines()
        assert last == lines[0] == known[part[0]], (part[0], lines[0], last, known[part[0]])
        got += lines
    literals = "".join(f"console.log(Math.exp({x}));\n" for x in spelling)
    wrong += compare("literal", chosen, got, node(literals, [[]]))
    assert got == [known[x] for x in chosen], "literal and dynamic arguments disagree"
assert not wrong, f"{wrong} results differ from Node"
