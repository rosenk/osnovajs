"""Compare the order and the selection of text operations on command-line text with Node."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

COMPILER = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
# The text is the last argument, so a program can get numbers without a text.
INPUT = "const a = Number(process.argv[2]);\nconst b = Number(process.argv[3]);\nconst s = process.argv[4];\n"
TEXTS = [None, "", "a", "xyz", "y-z", "здравей", "😀", "a😀b", "4" * 250]
NUMBERS = ["-1", "0", "1", "2", "NaN"]
CALLS = """function f(x) { console.log("f"); return x; }
function g(x) { console.log("g"); return x; }
function t(x) { console.log("t"); return "y"; }
"""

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

PROGRAMS = {
    # A missing text fails only in the selected arm.
    "arm": "console.log(a > 1 ? s.charCodeAt(0) : 5);\n",
    "else_arm": "console.log(a > 1 ? 5 : s.charCodeAt(b));\n",
    "arm_search": """console.log(a > 1 ? s.indexOf("z") : 5);
console.log(a > 0 ? s.includes("z") : false);
console.log(a > 0 ? true : s.startsWith("a"));
console.log(a > 0 ? s.endsWith("й") : b > 0);
""",
    "missing": """console.log(s === undefined ? 5 : s.charCodeAt(0));
console.log(s !== undefined ? s.indexOf("y") : -5);
console.log(s === undefined ? true : s.startsWith("x"));
""",
    "nested": """console.log(a > 1 ? (b > 1 ? s.charCodeAt(0) : 7) : 5);
console.log(a > 1 ? 7 : b > 1 ? 8 : s.charCodeAt(1));
console.log((a > 0 ? s.charCodeAt(0) : 1) + (b > 0 ? 2 : s.charCodeAt(1)));
console.log(a > 0 ? s.charCodeAt(s.indexOf("z")) : 5);
""",
    # The test of a conditional always runs.
    "test": """console.log(s.charCodeAt(0) > 100 ? 1 : 2);
console.log(s.includes("y") && a > 0 ? 1 : 2);
""",
    "and": """if (a > 1 && s.charCodeAt(0) > 99) { console.log("yes"); } else { console.log("no"); }
console.log(a > 0 && s.includes("z"));
console.log(a > 0 && b > 0 && s.startsWith("x"));
""",
    "or": """if (a > 1 || s.charCodeAt(0) > 99) { console.log("yes"); } else { console.log("no"); }
console.log(a > 0 || s.endsWith("z"));
console.log(a > 0 || b > 0 || s.indexOf("y") === 1);
""",
    "mixed": """console.log(a > 0 && (b > 0 || s.includes("y")));
console.log(a > 0 || b > 0 && s.includes("y"));
console.log(!(a > 0 && s.includes("y")));
console.log(a > 0 ? b > 0 && s.includes("y") : b > 0 || s.includes("z"));
""",
    "presence": """if (s !== undefined && s.startsWith("x")) { console.log("x"); }
if (s === undefined || s.indexOf("y") < 0) { console.log("no y"); }
""",
    "functions": """function code(text, k) { return k > 1 ? text.charCodeAt(k) : 5; }
function has(text, k) { return k > 0 && text.includes("y"); }
console.log(code(s, a));
console.log(code(process.argv[4], b));
console.log(has(s, a));
console.log(has(s, b));
""",
    "direct": "console.log(a > 1 ? process.argv[4].charCodeAt(0) : 5);\n",
    "loop": """let sum = 0;
for (let i = 0; i < 5; i++) {
  sum = sum + (i < a ? s.charCodeAt(i) : 1);
  if (i < b && s.startsWith("x")) { console.log(i); }
}
console.log(sum);
""",
    # A pure function can run early, but the text operation around it cannot.
    "pure_call": """function less(x) { return x - 1; }
console.log(a > 1 ? s.charCodeAt(less(a)) : 5);
console.log(s.charCodeAt(less(b)));
""",
    # A missing text fails before the operands. They run once, left to right.
    "slice_order": CALLS + "console.log(s.slice(f(a), g(b)));\nconsole.log(s.slice(f(0), g(1)));\n",
    "slice_second": CALLS + "console.log(s.slice(a, g(b)));\n",
    "code_order": CALLS + "console.log(s.charCodeAt(f(a)));\nconsole.log(f(a) + s.charCodeAt(g(b)));\n",
    "search_order": CALLS + """console.log(s.indexOf(t(a)));
console.log(s.includes(t(a)));
console.log(s.startsWith(t(a)));
console.log(s.endsWith(t(a)));
""",
    "join_order": CALLS + 'console.log(s.split("-").join(t(a)));\n',
    "state_order": """let n = 0;
function next() { n = n + 1; console.log(n); return n; }
console.log(s.slice(next() - 1, next()));
console.log(s.charCodeAt(next()));
console.log(n);
""",
    "branch_order": CALLS + "if (a > 0) { console.log(s.slice(f(0), g(b))); } else { console.log(f(b)); }\n",
    "loop_order": CALLS + "for (let i = 0; i < 3; i++) { console.log(s.slice(f(i), g(i + 1))); }\n",
    # A name of a built-in function can belong to the program.
    "own_number": "function Number(x) { console.log(\"own\"); return x; }\nconst s = process.argv[4];\nconsole.log(s.charCodeAt(Number(1)));\n",
    "own_method": """class Box { indexOf(x) { console.log("own"); return x; } }
const box = new Box();
console.log(s.charCodeAt(box.indexOf(1)));
""",
    # RangeError of an operand comes after TypeError of the text.
    "range_order": 'console.log(s.charCodeAt("a".repeat(a).length));\n',
    # These operands cannot be observed.
    "plain": """console.log(s.slice(a, b));
console.log(s.slice(s.indexOf("y"), Math.max(a, 3)));
console.log(s.charCodeAt(Math.floor(b)));
console.log(s.split("-").join("+"));
console.log(s.toUpperCase());
""",
}


def compare(folder, name, source):
    src, package, binary = folder / f"{name}.mjs", folder / f"{name}.osnc", folder / name
    src.write_text(source if name == "own_number" else INPUT + source)
    done = subprocess.run([COMPILER, src, package], capture_output=True, text=True, env={"PATH": ""}, timeout=50)
    assert done.returncode == 0, (name, done.stderr)
    built = subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], capture_output=True, text=True, timeout=200)
    assert built.returncode == 0, (name, built.stderr)
    inputs = [[x, y] + ([] if text is None else [text]) for text in TEXTS for x in NUMBERS for y in NUMBERS] + [[], ["2"]]
    script = folder / f"{name}.run.mjs"
    script.write_text(NODE)
    expected = json.loads(subprocess.run(["node", script, src], input=json.dumps(inputs), capture_output=True, text=True, check=True, timeout=50).stdout)
    assert len(expected) == len(inputs)
    # The repeated import must agree with an ordinary run of the program.
    want, error = expected[inputs.index(["2", "2"])]
    plain = subprocess.run(["node", src, "2", "2"], capture_output=True, timeout=20)
    assert plain.stdout == b64decode(want) and bool(plain.returncode) == bool(error), (name, plain)
    failed = 0
    for args, (text, error) in zip(inputs, expected):
        got = subprocess.run([binary, *args], capture_output=True, env={"PATH": ""}, timeout=5)
        kind = re.search(rb"TypeError|RangeError", got.stderr)
        seen = kind[0].decode() if kind else ""
        assert (got.stdout, seen, bool(got.returncode)) == (b64decode(text), error, bool(error)), (name, args, got, b64decode(text).decode(), error)
        failed += bool(error)
    return f"{name}: {len(inputs)} inputs matched Node, {failed} of them with an error"


with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp, ThreadPoolExecutor(4) as pool:
    jobs = [pool.submit(compare, Path(tmp), *case) for case in PROGRAMS.items()]
    errors = [error for job in jobs if (error := job.exception())]
    for job in jobs:
        if not job.exception():
            print(job.result())
    for error in errors:
        print("FAILED", error)
    assert not errors, f"{len(errors)} programs failed"
