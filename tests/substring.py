"""Compare String.prototype.substring on command-line text with JavaScript."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

COMPILER = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
# Two-, three- and four-byte characters, and a pair of units at each end.
TEXTS = ["", "a", "hello", "здравей", "😀", "a😀b", "😀😃", "Ж橋😀я", "x\u0301y", "4" * 250]
EDGES = ["-Infinity", "-1e300", "-4294967297", "-2", "-1", "-0.9999999999999999", "-5e-324", "-0", "0", "0.9999999999999999",
         "1", "1.5", "2", "2.999", "3", "4", "5", "4294967296", "18446744073709551616", "1e300", "Infinity", "NaN", "word"]
FEW = ["-1", "-0.5", "0", "1", "1.9", "2", "3", "7", "Infinity", "NaN"]
INPUT = "const s = process.argv[2];\nconst a = Number(process.argv[3]);\nconst b = Number(process.argv[4]);\n"

# Import one module again for each input. The console keeps UTF-16 text, so
# Buffer converts half of a pair exactly as the standard output does.
NODE = """
import { format } from "node:util";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const [file, inputs] = [process.argv[2], JSON.parse(readFileSync(0, "utf8"))];
const results = [];
const log = console.log;
for (const [k, args] of inputs.entries()) {
  let text = "", error = "";
  process.argv = ["node", file, ...args];
  console.log = (...xs) => { text += format(...xs) + "\\n"; };
  try { await import(pathToFileURL(file) + "?" + k); } catch (e) { error = e.name; }
  results.push([Buffer.from(text).toString("base64"), error]);
}
log(JSON.stringify(results));
"""

ACCEPTED = {
    # Every pair of edges, each text: text, length, then the units at the bounds.
    "edges": ("""const t = s.substring(a, b);
console.log(t);
console.log(s.substring(a, b));
console.log(t.length);
""", EDGES),
    "omitted": ("""console.log(s.substring());
console.log(s.substring(a));
console.log(s.substring(a, undefined));
console.log(s.substring(undefined, a));
console.log(s.substring(undefined, undefined));
console.log(s.substring(undefined));
console.log(s.substring(b).length);
""", FEW),
    "literals": ("""console.log(s.substring(1, 1));
console.log(s.substring(3, 1));
console.log(s.substring(-0, 2));
console.log(s.substring(0.5, 1.5));
console.log(s.substring(-3, -1));
console.log(s.substring(Infinity, 1));
console.log(s.substring(-Infinity, Infinity));
console.log(s.substring(0 / 0, 1));
""", ["0"]),
    # Both halves of a divided pair keep their code units.
    "units": ("""const t = s.substring(a, 5);
console.log(t.charCodeAt(b));
console.log(t.charCodeAt(0));
console.log(t.charCodeAt(t.length - 1));
console.log(t.charCodeAt(t.length));
console.log(s.substring(a, a + 1).charCodeAt(0) === s.charCodeAt(a));
console.log(s.substring(0, 1).charCodeAt(0) * 1024 + s.substring(1, 2).charCodeAt(0));
""", EDGES),
    # The text and the two indices run once, from left to right.
    "once": ("""let calls = 0;
function next(name, x) {
  calls = calls + 1;
  console.log(name);
  console.log(calls);
  return x;
}
console.log(s.substring(next("start", a), next("end", b)));
console.log(calls);
console.log(s.substring(next("only", a)).length);
console.log(calls);
console.log(s.substring(undefined, next("second", b)).charCodeAt(next("unit", a)));
console.log(calls);
""", FEW),
    # Later writes do not move a range.
    "snapshot": ("""let k = a;
function step() { k = k + 1; return k; }
const t = s.substring(k, step());
k = 0;
console.log(t);
console.log(s.substring(step(), k));
console.log(t.length);
console.log(k);
""", FEW),
    "branches": ("""if (a > b) { console.log(s.substring(b)); } else { console.log(s.substring(a, b)); }
const t = s.substring(a);
if (t.length > 2) { console.log(t); }
if (t.length === 0) { console.log("empty"); }
console.log(a > 1 ? t.charCodeAt(0) : -1);
function size(text, from) { if (from > 1) { return text.substring(from).length; } return -1; }
console.log(size(s, a));
console.log(size(s, b));
""", FEW),
    # The cost of one turn must fit 256 turns, as with slice.
    "characters": ("for (let i = 0; i < s.length; i++) { console.log(s.substring(i, i + 1)); }\n", ["0"]),
    "loop": ("""for (let i = 0; i < 12; i++) {
  const t = s.substring(i, i + 2);
  console.log(t);
  console.log(s.substring(i + 1, i - 1));
  console.log(t.length);
  console.log(t.charCodeAt(1));
}
""", ["0"]),
    "functions": ("""function show(text, from, to) { console.log(text.substring(from, to)); }
show(s, a, b);
show(s, b, a);
show(process.argv[2], 1, a);
console.log(process.argv[2].substring(a));
const t = s.substring(1, b);
function outer() { console.log(t); return t.length; }
console.log(outer());
""", FEW),
    # slice keeps its own rules for negative and reversed indices.
    "slice": ("""console.log(s.slice(a, b));
console.log(s.slice(-2, 9));
console.log(s.slice(3, 1));
console.log(s.substring(3, 1));
console.log([1, 2, 3].slice(-2).join(","));
""", EDGES),
}

# The marker points at the line of the diagnostic.
REJECTED = {
    "literal_text": 'console.log("abc".substring(a)); // here',
    "three_indices": "console.log(s.substring(a, b, 1)); // here",
    "text_index": "console.log(s.substring(process.argv[3])); // here",
    "boolean_index": "console.log(s.substring(a > 1)); // here",
    "null_index": "console.log(s.substring(null)); // here",
    "spread": "console.log(s.substring(...[a, b])); // here",
    "optional": "console.log(s?.substring(a)); // here",
    "optional_call": "console.log(s.substring?.(a)); // here",
    "method_value": "console.log(s.substring); // here",
    "hidden_undefined": "function f(undefined) { console.log(s.substring(undefined)); } // here\nf(a);",
    # Text in these places could lose half of a pair.
    "added": 'console.log("x" + s.substring(a)); // here',
    "two_halves": "console.log(s.substring(0, a) + s.substring(a)); // here",
    "template": "console.log(`${s.substring(a)}`); // here",
    "compared": 'console.log(s.substring(a) === "b"); // here',
    "twice": "console.log(s.substring(a).substring(1)); // here",
    "sliced": "console.log(s.substring(a).slice(0, 1)); // here",
    "searched": 'console.log(s.substring(a).indexOf("b")); // here',
    "upper": "console.log(s.substring(a).toUpperCase()); // here",
    "number": "console.log(Number(s.substring(a))); // here",
    "unit_index": "console.log(s.substring(a)[0]); // here",
    "truth": "if (s.substring(a)) { console.log(1); } // here",
    "two_outputs": "console.log(s.substring(a), 1); // here",
    "returned": "function f(t) { return t.substring(a); } // here\nconsole.log(f(s));",
    "passed": "function f(t) { console.log(t); }\nf(s.substring(a)); // here",
    "field": "const o = {t: s.substring(a)}; // here\nconsole.log(o.t);",
    "item": "const xs = [s.substring(a), s]; // here\nconsole.log(xs.join(','));",
    "changed": "let t = s.substring(a);\nt = s.substring(b); // here\nconsole.log(t);",
    "statement": "s.substring(a); // here\nconsole.log(1);",
    # A missing argument fails only when the program selects this arm.
    "arm": "console.log(a > 1 ? s.substring(a) : 'b'); // here",
    "arm_length": "console.log(a > 1 ? s.substring(a).length : 0); // here",
    "arm_unit": "console.log(a > 1 ? s.substring(a).charCodeAt(0) : 0); // here",
    "arm_condition": "console.log(a > 1 && s.substring(a).charCodeAt(0) > 1); // here",
    "slice_one": "console.log(s.slice(a)); // here",
    "slice_stored": "const t = s.slice(a, b); // here\nconsole.log(t);",
    # One call more than the value IDs of a program permit.
    "capacity": "console.log(s.substring(a));\n" * 12 + "console.log(s.substring(a)); // here\n" + "console.log(a);\n" * 648,
}


def reject(folder, name, source):
    src = folder / f"{name}.mjs"
    src.write_text(INPUT + source + "\n")
    package = src.with_suffix(".osnc")
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""}, timeout=50)
    line = 1 + next(k for k, text in enumerate(src.read_text().splitlines()) if "// here" in text)
    found = re.search(r"error\[(unsupported|capacity)\][^\n]*\n\s*--> .+?:(\d+):\d+", done.stderr)
    assert done.returncode and not package.exists() and found and int(found[2]) == line, (name, done.stderr)
    assert (found[1] == "capacity") == (name == "capacity"), (name, done.stderr)
    return f"{name}: {done.stderr.splitlines()[0]}"


def compare(folder, name, source, numbers):
    src, package, binary = folder / f"{name}.mjs", folder / f"{name}.osnc", folder / name
    src.write_text(INPUT + source)
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""}, timeout=50)
    assert done.returncode == 0, (name, done.stderr)
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    inputs = [[s, a, b] for s in TEXTS for a in numbers for b in numbers] + [["a😀b"], ["a😀b", "1"], []]
    script = folder / f"{name}.run.mjs"
    script.write_text(NODE)
    expected = json.loads(subprocess.run(["node", script, src], input=json.dumps(inputs), capture_output=True, text=True, check=True, timeout=50).stdout)
    assert len(expected) == len(inputs)
    # The repeated import must agree with an ordinary run of the program.
    plain = subprocess.run(["node", src, "a😀b", "2", "0"], capture_output=True, check=True, timeout=20).stdout
    assert subprocess.run([binary, "a😀b", "2", "0"], capture_output=True, check=True, env={"PATH": ""}, timeout=5).stdout == plain, name
    for args, (text, error) in zip(inputs, expected):
        got = subprocess.run([binary, *args], capture_output=True, env={"PATH": ""}, timeout=5)
        assert got.stdout == b64decode(text), (name, args, got, b64decode(text).decode())
        assert error == ("" if args else "TypeError") and bool(got.returncode) == bool(error), (name, args, error, got)
        assert not error or b"TypeError" in got.stderr, (name, got)
    return f"{name}: {len(inputs)} inputs matched Node"


with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp, ThreadPoolExecutor(4) as pool:
    folder = Path(tmp)
    jobs = [pool.submit(compare, folder, name, *case) for name, case in ACCEPTED.items()]
    jobs += [pool.submit(reject, folder, *case) for case in REJECTED.items()]
    failed = [error for job in jobs if (error := job.exception())]
    for job in jobs:
        if not job.exception():
            print(job.result())
    for error in failed:
        print("FAILED", error)
    assert not failed, f"{len(failed)} cases failed"
