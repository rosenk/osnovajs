"""Compare Array.prototype.lastIndexOf on dense numeric arrays with JavaScript."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

COMPILER = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
STARTS = ["-Infinity", "-1e300", "-18446744073709551616", "-9007199254740993", "-4294967297", "-7", "-6.5", "-6", "-5.999", "-5", "-4.5", "-4", "-3",
          "-2.8", "-2", "-1.5", "-1", "-0.9999999999999999", "-5e-324", "-0", "0", "5e-324", "0.9999999999999999", "1", "1.9", "2", "3",
          "3.9999999999999996", "4", "5", "6", "7", "4294967296", "9007199254740993", "18446744073709551615", "1e300", "Infinity", "NaN", "", "word"]
VALUES = ["2", "0", "-0", "NaN", "9", "Infinity"]
INPUT = "const i = Number(process.argv[2]);\nconst q = Number(process.argv[3]);\n"

ACCEPTED = {
    # A failed search yields -1, a valid relative index for at(). Search
    # treats the two zeros as equal and NaN as unequal even to itself.
    "relative_hit": """const xs = [0, -0, 0 / 0, 2, -0, 9];
const hit = xs.lastIndexOf(q, i);
console.log(hit);
console.log(xs.at(hit) ?? 42);
console.log(Object.is(xs.at(hit) ?? 42, -0));
console.log(Object.is(q, q));
console.log(xs.lastIndexOf(q, undefined));
console.log(xs.lastIndexOf(q));
""",
    # Repeated numbers, both zeros, NaN and an infinity at each start.
    "edges": """const xs = [2, -0, 0 / 0, 2, 0, 1 / 0];
console.log(xs.lastIndexOf(q));
console.log(xs.lastIndexOf(q, i));
console.log(xs.lastIndexOf(q, -i));
console.log(1 / xs.lastIndexOf(q, i));
console.log(xs.lastIndexOf(i, q));
""",
    # An omitted start is the last index, an explicit undefined is index 0.
    "undefined": """const xs = [q, i, q, i];
console.log(xs.lastIndexOf(i));
console.log(xs.lastIndexOf(i, undefined));
console.log(xs.lastIndexOf(q, undefined));
console.log(xs.lastIndexOf(undefined));
console.log(xs.lastIndexOf(undefined, i));
console.log(xs.lastIndexOf());
function from(list, v, k) { return list.lastIndexOf(v, k); }
console.log(from(xs, q, i));
""",
    "empty": """const xs = [];
console.log(xs.lastIndexOf(q));
console.log(xs.lastIndexOf(q, i));
console.log(xs.lastIndexOf(q, undefined));
console.log(xs.lastIndexOf());
console.log([].lastIndexOf(i));
""",
    "literals": """console.log([7].lastIndexOf(q, i));
console.log([q].lastIndexOf(q, i));
console.log([1, 2, 2, q, 2].lastIndexOf(2, i));
console.log([1, 2, 3, 2].lastIndexOf(2, -2));
console.log([1, 2, 3, 2].lastIndexOf(2, -2.5) + [1, 2, 3, 2].lastIndexOf(2));
""",
    # Each argument runs once, from left to right, before the first load.
    "once": """let calls = 0;
const xs = [1, 2, 3, 2];
function value() {
  calls = calls * 10 + 1;
  xs[0] = q;
  return q;
}
function start() {
  calls = calls * 10 + 2;
  xs[2] = q;
  return i;
}
console.log(xs.lastIndexOf(value(), start()));
console.log(calls);
console.log(xs.lastIndexOf(value()));
console.log(calls);
console.log(xs.join(","));
""",
    "mutation": """const xs = [1, 2, 3, 2];
const before = xs.lastIndexOf(2, i);
xs[3] = q;
xs[1] = i;
console.log(before);
console.log(xs.lastIndexOf(2, i));
xs.reverse();
console.log(xs.lastIndexOf(q, i));
console.log(before);
""",
    "copies": """const xs = [1, 2, 3, 2, 1];
console.log(xs.slice(i).lastIndexOf(q));
console.log(xs.slice(1, i).lastIndexOf(2, -1));
console.log(xs.concat(xs).lastIndexOf(q, i));
console.log(xs.slice(1).reverse().lastIndexOf(q, i));
console.log(xs.lastIndexOf(xs.lastIndexOf(2), xs.lastIndexOf(1)));
""",
    "control": """const xs = [3, 1, 4, 1, 5];
let sum = 0;
for (let k = 0; k < 9; k++) {
  sum = sum * 3 + xs.lastIndexOf(1, k - 7) + xs.lastIndexOf(k, i);
}
console.log(sum);
console.log(i > 0 ? xs.lastIndexOf(q, i) : 2);
if (xs.lastIndexOf(q, i) === -1) { console.log("absent"); } else { console.log("present"); }
if (i > 0) { console.log(xs.lastIndexOf(4, i)); } else { console.log(xs.lastIndexOf(4, -i)); }
for (let k = 0; k < 4; k++) console.log([k, 2, i].lastIndexOf(2, k - 2));
""",
    # The length is known only at run time.
    "grown": """let n = i;
if (!(Number.isInteger(n) && n >= 0 && n <= 9)) n = 9;
const xs = [];
for (let k = 0; k < n; k++) xs.push(k % 3);
console.log(xs.length);
console.log(xs.lastIndexOf(q));
console.log(xs.lastIndexOf(1, i - 2));
console.log(xs.lastIndexOf(2, n));
""",
    "class_start": """const xs = [5, 2, 7, 2];
class Walk {
  constructor() { this.k = i; this.n = 0; }
  next() { this.n = this.n + 1; this.k = this.k - 1; return this.k; }
}
const walk = new Walk();
console.log(xs.lastIndexOf(2, walk.next()));
console.log(xs.lastIndexOf(walk.next(), walk.next()));
console.log(walk.n);
console.log(walk.k);
""",
    # The two forward searches keep their own rules.
    "forward": """console.log([q, 2, -0, 2].indexOf(q));
console.log([q, 2, -0, 2].includes(q));
console.log([q, 2, -0, 2].lastIndexOf(q));
""",
    "long": "const xs = [" + ",".join(str(k % 7) for k in range(200)) + "];\nconsole.log(xs.lastIndexOf(q));\nconsole.log(xs.lastIndexOf(q, i));\n",
}

# One Node process runs a program for every case.
ORACLE = """
const fs = require("fs"), { format } = require("util");
const run = new Function("process", "console", '"use strict";' + fs.readFileSync(process.argv[1], "utf8"));
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0, "utf8")).map((args) => {
  let out = "";
  run({ argv: ["node", "program", ...args] }, { log: (...items) => { out += format(...items) + "\\n"; } });
  return out;
})));
"""

# The marker points at the line of the diagnostic.
REJECTED = {
    "text_value": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf('2')); // here",
    "argument_value": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(process.argv[2])); // here",
    "boolean_value": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(i > 0)); // here",
    "null_value": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(null)); // here",
    "text_start": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(2, '1')); // here",
    "argument_start": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(2, process.argv[2])); // here",
    "boolean_start": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(2, i > 0)); // here",
    "null_start": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(2, null)); // here",
    "three_arguments": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(2, i, 1)); // here",
    "spread": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(...[i])); // here",
    "spread_start": "const xs = [1, 2];\nconsole.log(xs.lastIndexOf(i, ...[i])); // here",
    "holes": "const xs = [1, , 2];\nconsole.log(xs.lastIndexOf(i)); // here",
    "mixed": "const xs = [1, 'a', 2]; // here\nconsole.log(xs.lastIndexOf(i));",
    "records": "const xs = [{a: 1}, {a: 2}];\nconsole.log(xs.lastIndexOf(i)); // here",
    "texts": "const xs = ['a', 'b'];\nconsole.log(xs.lastIndexOf(i)); // here",
    "argument_text": "const s = process.argv[2];\nconsole.log(s.lastIndexOf('a')); // here",
    "typed": "const xs = new Float32Array([1, 2]);\nconsole.log(xs.lastIndexOf(i)); // here",
    "growing": "const xs = [1, 2];\nxs.push(i);\nconsole.log(xs.lastIndexOf(i)); // here",
    "while_growing": "const xs = [];\nfor (let k = 0; k < 6; k++) { if (xs.lastIndexOf(0) < 0) console.log(k); xs.push(k); } // here",
    "pushed_result": "const xs = [];\nfor (let k = 0; k < 6; k++) { xs.push(xs.lastIndexOf(0)); } // here\nconsole.log(xs.join(','));",
    "optional": "const xs = [1, 2];\nconsole.log(xs?.lastIndexOf(i)); // here",
    # A detached method has no marker: the report names the first input read.
    "detached": "const xs = [1, 2];\nconst f = xs.lastIndexOf;\nconsole.log(f(i));",
    "replaced": "const xs = [1, 2];\nxs.lastIndexOf = (k) => 42;\nconsole.log(xs.lastIndexOf(i)); // here",
    "borrowed": "const xs = [1, 2];\nconsole.log(Array.prototype.lastIndexOf.call(xs, i)); // here",
    "hidden_undefined": "const xs = [1, 2];\nfunction f(undefined) { return xs.lastIndexOf(2, undefined); } // here\nconsole.log(f(i));",
    # A parameter can be reassigned, so its value is not a proof.
    "passed_undefined": "const xs = [1, 2];\nfunction f(k) { return xs.lastIndexOf(2, k); } // here\nconsole.log(f(undefined));",
    # The forward searches did not get new forms.
    "index_start": "console.log([1, 2].indexOf(2, i)); // here",
    "includes_start": "console.log([1, 2].includes(2, i)); // here",
    # One call more than the value IDs of a program permit.
    "capacity": "const xs = [1, 2];\n" + "console.log(xs.lastIndexOf(i));\n" * 12 + "console.log(xs.lastIndexOf(i)); // here\n" + "console.log(i);\n" * 640,
}


def reject(folder, name, source):
    src = folder / f"{name}.mjs"
    src.write_text(INPUT + source + "\n")
    package = src.with_suffix(".osnc")
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""})
    line = 1 + next(k for k, text in enumerate(src.read_text().splitlines()) if "// here" in text) if "// here" in source else 1
    found = re.search(r"error\[(unsupported|capacity)\][^\n]*\n\s*--> .+?:(\d+):\d+", done.stderr)
    assert done.returncode and not package.exists() and found and int(found[2]) == line, (name, line, done.stderr)
    assert (found[1] == "capacity") == (name == "capacity"), (name, done.stderr)
    return f"{name}: {done.stderr.splitlines()[0]}"


def compare(folder, name, source):
    src = folder / f"{name}.mjs"
    src.write_text(INPUT + source)
    package, binary = src.with_suffix(".osnc"), folder / name
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""})
    assert done.returncode == 0, (name, done.stderr)
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    cases = [(start, value) for start in STARTS for value in VALUES]
    done = subprocess.run(["node", "-e", ORACLE, src], input=json.dumps(cases), capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, (name, done.stderr)
    expected = json.loads(done.stdout)
    # The program as a file confirms the oracle.
    plain = subprocess.run(["node", src, *cases[-1]], capture_output=True, text=True, timeout=20)
    assert plain.returncode == 0 and plain.stdout == expected[-1] and len(expected) == len(cases), (name, plain)
    for case, want in zip(cases, expected):
        got = subprocess.run([binary, *case], capture_output=True, text=True, env={"PATH": ""}, timeout=5)
        assert got.returncode == 0 and got.stdout == want, (name, case, want, got)
    return f"{name}: {len(cases)} inputs matched Node"


with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp, ThreadPoolExecutor(4) as pool:
    folder = Path(tmp)
    jobs = [pool.submit(compare, folder, *case) for case in ACCEPTED.items()]
    jobs += [pool.submit(reject, folder, *case) for case in REJECTED.items()]
    failed = [error for job in jobs if (error := job.exception())]
    for job in jobs:
        if not job.exception():
            print(job.result())
    for error in failed:
        print("FAILED", str(error)[:2000])
    assert not failed, f"{len(failed)} cases failed"
