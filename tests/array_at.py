"""Compare Array.prototype.at on dense numeric arrays with JavaScript."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import tempfile

COMPILER = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
EDGES = ["-Infinity", "-1e300", "-9007199254740993", "-4294967297", "-9", "-4.5", "-4", "-3.9", "-2.8", "-1", "-0.9999999999999999",
         "-5e-324", "-0", "0", "5e-324", "0.5", "1.9", "2", "3", "3.9999999999999996", "4", "8", "4294967296", "9007199254740993",
         "18446744073709551616", "1e300", "Infinity", "NaN", "", "word"]
INPUT = "const i = Number(process.argv[2]);\n"

ACCEPTED = {
    # The presence, the value, the default and the text of one result.
    "edges": """const xs = [10, 20, 30, 40];
const v = xs.at(i);
console.log(v);
console.log(v === undefined);
console.log(v !== undefined);
console.log(undefined === xs.at(i));
console.log(xs.at(i) ?? i);
console.log(xs.at(i) ?? -1);
console.log(v === undefined ? 5 : v + 1);
console.log(xs.at(i));
""",
    # An element with the value of a placeholder is still present.
    "special_values": """const xs = [0, -0, 0 / 0, 1 / 0, -5];
const v = xs.at(i);
console.log(v);
console.log(1 / (v ?? 1));
console.log(v === undefined);
console.log(xs.at(i) ?? 7);
""",
    "empty": """const xs = [];
console.log(xs.length);
console.log(xs.at(i));
console.log(xs.at());
console.log(xs.at(-1) === undefined);
console.log(xs.at(i) ?? 3);
""",
    "omitted": """const xs = [i, 2];
console.log(xs.at());
console.log(xs.at(undefined));
console.log(xs.at(-1));
console.log(xs.at(1) ?? 0);
console.log(xs.at(-2));
console.log(xs.at(-3));
console.log(xs.at(2));
""",
    "one": "console.log([7].at(i));\nconsole.log([i, i * 2].at(-1));\n",
    # A result keeps the number that the array held at the time of the call.
    "mutation": """const xs = [1, 2, 3, 4];
const before = xs.at(i);
xs[0] = 50;
xs[3] = i;
const after = xs.at(i);
console.log(before);
console.log(after);
xs.reverse();
console.log(xs.at(i));
console.log(before ?? -2);
console.log(after ?? -3);
""",
    # The argument runs once, and its stores come before the load.
    "once": """let calls = 0;
const xs = [1, 2, 3, 4];
function next() {
  calls = calls + 1;
  xs[1] = 100 + calls;
  return i;
}
console.log(xs.at(next()));
console.log(calls);
console.log(xs.at(next()) ?? calls);
console.log(calls);
console.log(xs.at(next()) === undefined);
console.log(calls);
console.log(xs.join(","));
""",
    "copies": """const xs = [1, 2, 3, 4, 5];
const part = xs.slice(i);
console.log(part.at(-1));
console.log(part.at(i));
console.log(xs.slice(i, -1).at(-1) ?? 9);
console.log(part.concat(xs).at(i));
console.log(xs.slice(1).reverse().at(0));
console.log(xs.slice(5).at(0));
""",
    "loop": """const xs = [3, 1, 4, 1, 5];
let sum = 0;
for (let k = 0; k < 9; k++) {
  const item = xs.at(k - 7);
  if (item === undefined) { sum = sum + 1000; }
  sum = sum + (xs.at(i - k) ?? 100) * k;
  console.log(item);
}
console.log(sum);
""",
    "functions": """const xs = [3, 1, 4];
function pick(list, k) { return list.at(k) ?? -8; }
function last(list) { const v = list.at(-1); return v === undefined ? 0 : v; }
console.log(pick(xs, i));
console.log(pick(xs, i + 1) + last(xs));
console.log(pick([], i));
console.log(i > 0 ? xs.at(i) ?? 1 : 2);
if (xs.at(i) === undefined) { console.log("absent"); } else { console.log("present"); }
if (i > 0) { console.log(xs.at(i)); } else { console.log(xs.at(-i)); }
""",
    # The length is known only at run time.
    "grown": """let n = i;
if (!(Number.isInteger(n) && n >= 0 && n <= 9)) n = 9;
const xs = [];
for (let k = 0; k < n; k++) xs.push(k * i);
console.log(xs.at(-1));
console.log(xs.at(i - 2) ?? -5);
console.log(xs.at(n));
""",
    "class_index": """const xs = [5, 6, 7];
class Walk {
  constructor() { this.k = i; this.n = 0; }
  next() { this.n = this.n + 1; this.k = this.k - 1; return this.k; }
}
const walk = new Walk();
console.log(xs.at(walk.next()));
console.log(xs.at(walk.next()) ?? -1);
console.log(walk.n);
console.log(walk.k);
""",
    # A name declared with let keeps its first number.
    "let": "const xs = [1, 2];\nlet v = xs.at(i);\nxs[0] = 9;\nconsole.log(v);\nconsole.log(v ?? 4);\n",
    "index_expression": """const xs = [1, 2, 3, 4, 5, 6, 7, 8];
console.log(xs.at(i * 2 - 1));
console.log(xs.at(Math.floor(i / 2)));
console.log(xs.at(xs.at(0) ?? 0));
console.log(xs.at(xs.length));
console.log(xs.at(-xs.length));
""",
    # The reciprocal distinguishes -0 from +0. Only missing keys and
    # indices can select the fallback, even when the stored value is NaN.
    "shared_presence": """const xs = [i];
const m = new Map();
m.set("key", i);
console.log(1 / (m.get("key") ?? 8));
console.log(1 / (xs.at(-1) ?? 8));
console.log(1 / (m.get("missing") ?? 8));
console.log(1 / (xs.at(1) ?? 8));
""",
    # Map.get shares the presence bit and the output.
    "map": """const m = new Map();
console.log(m.get("a"));
m.set("a", i);
console.log(m.get("a"));
console.log(m.get("b") ?? -1);
""",
}

# The marker points at the line of the diagnostic.
REJECTED = {
    "arithmetic": "const xs = [1, 2];\nconsole.log(xs.at(i) + 1); // here",
    "stored": "const xs = [1, 2];\nconst v = xs.at(i);\nconst w = v * 2; // here\nconsole.log(w);",
    "nested_index": "const xs = [1, 2];\nconsole.log(xs.at(xs.at(i))); // here",
    "text_index": "const xs = [1, 2];\nconsole.log(xs.at(process.argv[2])); // here",
    "boolean_index": "const xs = [1, 2];\nconsole.log(xs.at(i > 0)); // here",
    "two_arguments": "const xs = [1, 2];\nconsole.log(xs.at(i, 1)); // here",
    "records": "const xs = [{a: 1}, {a: 2}];\nconsole.log(xs.at(i).a); // here",
    "growing": "const xs = [1, 2];\nxs.push(i);\nconsole.log(xs.at(i)); // here",
    "texts": "const xs = ['a', 'b'];\nconsole.log(xs.at(i)); // here",
    "argument_text": "const s = process.argv[2];\nconsole.log(s.at(i)); // here",
    "typed": "const xs = new Float32Array([1, 2]);\nconsole.log(xs.at(i)); // here",
    "returned": "const xs = [1, 2];\nfunction f() { return xs.at(i); } // here\nconsole.log(f());",
    "stored_back": "const xs = [1, 2];\nxs[0] = xs.at(i); // here\nconsole.log(xs[0]);",
    "truth": "const xs = [1, 2];\nif (xs.at(i)) { console.log(1); } // here",
    "holes": "const xs = [1, , 2];\nconsole.log(xs.at(i)); // here",
    "spread": "const xs = [1, 2];\nconsole.log(xs.at(...[i])); // here",
    "replaced": "const xs = [1, 2];\nxs.at = (k) => 42;\nconsole.log(xs.at(i)); // here",
    "text": "const xs = [1, 2];\nconsole.log('v' + xs.at(i)); // here",
    # One call more than the value IDs of a program permit.
    "capacity": "const xs = [1, 2];\n" + "console.log(xs.at(i));\n" * 12 + "console.log(xs.at(i)); // here\n" + "console.log(i);\n" * 648,
}


def reject(folder, name, source):
    src = folder / f"{name}.mjs"
    src.write_text(INPUT + source + "\n")
    package = src.with_suffix(".osnc")
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""})
    line = 1 + next(k for k, text in enumerate(src.read_text().splitlines()) if "// here" in text)
    found = re.search(r"error\[(unsupported|capacity)\][^\n]*\n\s*--> .+?:(\d+):\d+", done.stderr)
    assert done.returncode and not package.exists() and found and int(found[2]) == line, (name, done.stderr)
    assert (found[1] == "capacity") == (name == "capacity"), (name, done.stderr)
    return f"{name}: {done.stderr.splitlines()[0]}"


def compare(folder, name, source):
    src = folder / f"{name}.mjs"
    src.write_text(INPUT + source)
    package, binary = src.with_suffix(".osnc"), folder / name
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""})
    assert done.returncode == 0, (name, done.stderr)
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for arg in EDGES + [str(k) for k in range(-10, 10)]:
        expected = subprocess.run(["node", src, arg], capture_output=True, timeout=20)
        got = subprocess.run([binary, arg], capture_output=True, env={"PATH": ""}, timeout=5)
        assert expected.returncode == got.returncode == 0 and expected.stdout == got.stdout, (name, arg, expected, got)
    return f"{name}: {len(EDGES) + 20} inputs matched Node"


with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp, ThreadPoolExecutor(4) as pool:
    folder = Path(tmp)
    jobs = [pool.submit(compare, folder, *case) for case in ACCEPTED.items()]
    jobs += [pool.submit(reject, folder, *case) for case in REJECTED.items()]
    failed = [error for job in jobs if (error := job.exception())]
    for job in jobs:
        if not job.exception():
            print(job.result())
    for error in failed:
        print("FAILED", error)
    assert not failed, f"{len(failed)} cases failed"
