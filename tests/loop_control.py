"""From the repository root, run python3 tests/loop_control.py [NAME...].

break and continue in counted loops run on inputs from process.argv and must
match Node. Each program builds once and then runs on all its inputs. The
programs print every skipped and every executed effect: the counter in each
turn, the writes before and after the exit and the code after the loop. The
second half lists programs that the compiler must refuse, with the place and
the text of the diagnostic.

OSNOVAJS and OSNOVA select the binaries, as in lowering_differential.py.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from itertools import count
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

from lowering_differential import check

HEAD = """const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
"""
turns = ["-1", "-0", "0", "1", "2", "2.5", "3", "4", "5", "6", "7", "9", "10", "11", "100", "NaN", "Infinity", "-Infinity"]
one = [(), ("",)] + [(x,) for x in turns]
few = ["-1", "0", "1", "2", "3", "4.5", "6", "9", "NaN", "Infinity"]
two = [(), ("2",)] + [(x, y) for x in few for y in few]
words = [(), ("",), ("a",), ("ab",), ("xbx",), ("bab",), ("aaaab",), ("жb",), ("😀b😀",), ("b" * 256,), ("a" * 255 + "b",)]

programs = {
    "empty-block-before-break": (one, HEAD + """
let t = 0;
for (let i = 0; i < 3; i++) {
  if (a > 1) {} else t += 5;
  if (i === 1) break;
}
console.log(t);
"""),
    "break": (one, HEAD + """
let t = 0;
let last = -1;
for (let i = 0; i < 10; i++) {
  if (i > a) break;
  t += i;
  last = i;
}
console.log(t);
console.log(last);
"""),
    "continue": (one, HEAD + """
let t = 0;
for (let i = 0; i < 10; i++) {
  console.log(i);
  if (i === a) continue;
  console.log(i * 2);
  t += i;
}
console.log(t);
"""),
    # The exit is in the first arm, in the second arm and in both of them.
    "arms": (two, HEAD + """
let t = 0;
for (let i = 0; i < 9; i++) {
  if (i < a) { t += 1; continue; } else { t += 10; }
  if (i < b) { t += 100; } else { t += 1000; break; }
  if (i === 7) { t += 0.5; continue; } else { t += 0.25; break; }
}
console.log(t);
let n = 0;
for (let i = 0; i < 9; i++) {
  n += 1;
  if (i >= a) { if (i >= b) break; else continue; }
  n += 50;
}
console.log(n);
"""),
    # Some paths of an arm leave and others reach the code after it.
    "joins": (two, HEAD + """
let t = 0;
for (let i = 0; i < 8; i++) {
  if (i > a) {
    t += 1;
    if (i > b) { t += 2; if (i > 6) break; t += 3; continue; }
    t += 4;
    if (i === 5) { t += 5; } else if (i === 4) continue; else { t += 6; }
    t += 7;
  } else {
    if (i === b) { continue; }
    t += 8;
  }
  t += 1000;
  console.log(t);
}
console.log(t);
"""),
    # An exit without a condition. Nothing after it is reachable.
    "plain": (one, HEAD + """
let t = a;
for (let i = 0; i < 4; i++) { t += 1; break; t += 100; }
console.log(t);
for (let i = 0; i < 4; i++) { t += 1; continue; t += 100; }
console.log(t);
for (let i = 0; i < 4; i++) { { t += 1; { const u = i * 2; t += u; continue; } } }
console.log(t);
for (let i = 0; i < 4; i++) break;
for (let i = 0; i < 4; i++) continue;
for (let i = 0; i < 4; i++) if (i > a) break; else t += i;
console.log(t);
"""),
    "empty-arms": (one, HEAD + """
let t = 0;
for (let i = 0; i < 6; i++) { if (i < a) break; else ; t += 1; }
console.log(t);
for (let i = 0; i < 6; i++) { if (i < a) { } else { continue; } t += 1; }
console.log(t);
for (let i = 0; i < 6; i++) { if (i < a) { if (i > 2) continue; } t += 1; }
console.log(t);
"""),
    # The first test can fail. The steps and the limits differ.
    "ranges": (one, HEAD + """
let t = 0;
for (let i = 5; i < 5; i++) { t += 1; if (i > a) break; t += 10; }
for (let i = 9; i <= 3; i++) { t += 1; if (i > a) continue; t += 10; }
console.log(t);
for (let i = 1; i <= 10; i += 4) { t += i; if (i >= a) break; t += 100; }
console.log(t);
for (let i = 3; i < 20; i += 5) { if (i < a) continue; t += i; }
console.log(t);
"""),
    "clamped": (two, HEAD.replace("const a", "let a") + """
if (!(a <= 7)) a = 7;
let t = 0;
for (let i = 0; i < a; i++) { if (i === b) break; t += i; console.log(i); }
for (let i = 0; i <= a; i++) { if (i < b) continue; t += i; console.log(i); }
console.log(t);
"""),
    "length": (words, """
const text = process.argv[2];
let at = -1;
let seen = 0;
let others = 0;
if (text !== undefined) {
  for (let i = 0; i < text.length; i++) { seen += 1; if (text[i] === "b") { at = i; break; } }
  for (let i = 0; i < text.length; i++) { if (text[i] === "b") continue; others += 1; }
}
console.log(at);
console.log(seen);
console.log(others);
"""),
    # Each exit belongs to the closest loop.
    "nested": (two, HEAD + """
let t = 0;
for (let i = 0; i < 4; i++) {
  if (i === a) continue;
  for (let j = 0; j < 5; j++) {
    if (j === a) continue;
    if (j > b) break;
    t += i * 10 + j;
  }
  t += 1000;
  if (t > 3500) break;
  for (let j = 0; j < 3; j++) { t += 1; }
}
console.log(t);
for (let i = 0; i < 3; i++) {
  if (i < a) { for (let j = 0; j < 3; j++) { if (j === i) break; t += 7; } } else { t += 9; }
  for (let j = 0; j < 3; j++) { for (let k = 0; k < 3; k++) { if (k > b) break; if (j === k) continue; t += k; } if (j > a) break; }
}
console.log(t);
"""),
    # Calls in the tests, in the skipped code and in a function of its own.
    "calls": (two, """
let trace = 0;
const mark = (x) => { trace += 1; return x; };
function over(x, y) { trace += 100; return x > y; }
function count(x, y) {
  let t = 0;
  for (let i = 0; i < 6; i++) {
    if (over(i, x)) break;
    if (mark(i) === y) continue;
    t += mark(i) + 1;
  }
  return t;
}
function sign(x, y) {
  if (x > y) return 1;
  let t = 0;
  for (let i = 0; i < 5; i++) { if (i > x) break; if (i === y) { t += 10; continue; } t += 1; }
  if (t > 3) return t;
  return -t;
}
""" + HEAD + """
console.log(count(a, b));
console.log(trace);
console.log(count(b, a) + count(a, a));
console.log(trace);
console.log(sign(a, b));
console.log(sign(b, a));
for (let i = 0; i < 4; i++) { if (sign(i, a) > b) break; console.log(count(i, b)); }
console.log(trace);
"""),
    # The names of a skipped block must not hide the outer ones.
    "names": (two, HEAD + """
const k = 5;
let t = 0;
for (let i = 0; i < 6; i++) {
  if (i > a) { const k = 1; t += k; if (i > 4) { let t = 3; t += k; console.log(t); break; } continue; }
  let u = i;
  if (i === b) { const u = 20; t += u; continue; }
  u += k;
  const v = u * 2;
  t += v;
  console.log(u);
}
console.log(t + k);
for (let i = 0; i < 3; i++) { const i2 = i; if (i2 < b) continue; console.log(i2); }
"""),
    "arrays": (two, HEAD + """
const data = [4, a, 9, b, -2, 7];
const marks = new Float32Array(6);
let t = 0;
for (let i = 0; i < 6; i++) {
  if (data[i] < 0) break;
  if (data[i] > 8) continue;
  marks[i] = data[i];
  data[i] = i;
  t += 1;
}
console.log(data.join(","));
console.log(marks.join(","));
console.log(t);
for (const x of data) t += x;
console.log(t);
for (const x of marks) { for (let i = 0; i < 3; i++) { if (i > x) break; if (i === b) continue; t += x; } }
console.log(t);
"""),
    "grid": (two, HEAD + """
const cells = new Float32Array(12);
for (let y = 0; y < 3; y++) {
  if (y === a) continue;
  for (let x = 0; x < 4; x++) {
    if (x > b) break;
    cells[y * 4 + x] = y * 10 + x;
  }
}
console.log(cells.join(","));
"""),
    "objects": (two, """
class Box { constructor(x) { this.x = x; this.hits = 0; } add(v) { this.x += v; this.hits += 1; } }
""" + HEAD + """
const box = new Box(a);
const plain = { n: 0, on: false };
for (let i = 0; i < 6; i++) {
  if (box.x > b) { plain.on = true; break; }
  plain.n += 1;
  if (i === 2) continue;
  box.add(i);
}
console.log(box.x);
console.log(box.hits);
console.log(plain.n);
console.log(plain.on);
"""),
    # The body of for...of is expanded for each object, with new names each time.
    "object-lists": (two, """
class Dot { constructor(x) { this.x = x; } move(d) { this.x += d; } }
""" + HEAD + """
const dots = [new Dot(1), new Dot(a), new Dot(3)];
let t = 0;
for (const dot of dots) {
  for (let i = 0; i < 4; i++) { if (dot.x > b) break; dot.move(i); if (i === a) continue; t += dot.x; }
  for (let i = 3; i > 0; i--) { if (i === b) continue; t += i; }
  console.log(dot.x);
}
console.log(t);
"""),
    # The counter selects an argument of the process.
    "argument-list": ([(), ("1",), ("1", "2", "x", "4"), ("x", "2"), ("1", "2", "3", "4", "5"), ("-1", "", "-2", "0.5")], """
let t = 0;
let skipped = 0;
for (let i = 2; i < 6; i++) {
  const v = Number(process.argv[i]);
  if (v !== v) break;
  if (v < 0) { skipped += 1; continue; }
  t += v;
}
console.log(t);
console.log(skipped);
"""),
    "constants": (one, HEAD + """
let t = 0;
for (let i = 0; i < 4; i++) { if (true) { t += 1; continue; } t += 10; }
for (let i = 0; i < 4; i++) { t += a; if (false) break; if (i >= 2 || false) break; }
console.log(t);
let name = "none";
for (let i = 0; i < 4; i++) { if (i < a) { name = "low"; continue; } name = "high"; break; }
console.log(name);
console.log(`${name}: ${t}`);
"""),
    # A label without a jump to it changes nothing.
    "unused-label": (one, HEAD + """
let t = 0;
outer: for (let i = 0; i < 5; i++) { if (i > a) break; t += i; }
block: { t += 1; const u = 2; t += u; }
if (t > 3) last: { t += 10; }
console.log(t);
"""),
    "booleans": (two, HEAD + """
let found = false;
let steps = 0;
for (let i = 0; i < 8; i++) {
  steps += 1;
  if (i >= a && i !== b || i === 6) { found = i < 6; break; }
  if (!(i < b)) continue;
  steps += 10;
}
console.log(found);
console.log(steps);
console.log(found ? steps : -steps);
"""),
    "descending": (two, HEAD + """
let t = 0;
for (let i = 9; i >= 0; i--) { if (i < a) break; if (i === b) continue; t += i; console.log(i); }
for (let i = 9; i > 0; i--) { t += i; }
console.log(t);
for (let i = 10; i > 1; i -= 3) { console.log(i); if (i === a) continue; t += i; if (i < b) break; t += 100; }
for (let i = 2; i > 5; i--) { t += 1000; }
for (let i = 3; i >= 3; i -= 7) { t += 2000; }
for (let i = 0; i >= 0; i--) { t += 4000; }
console.log(t);
for (let i = 3; i > 0; i--) { for (let j = 3; j >= 1; j--) { if (j === i) continue; if (i * j > a) break; t += i * j; } }
console.log(t);
"""),
    # The first value comes from the input. It can have a fraction.
    "descending-from-input": (two + [("-0", "9"), ("0.1", "9"), ("6.9", "-0"), ("-Infinity", "1")], HEAD.replace("const a", "let a") + """
if (!(a <= 7)) a = 7;
let t = 0;
for (let i = a; i >= 0; i--) { if (i === b) break; t += i; console.log(i); }
for (let i = a; i > 2; i -= 2) { if (i > b) continue; t += i; console.log(i); }
for (let i = a; i >= 7; i -= 9) { t += 0.5; }
console.log(t);
"""),
    "descending-arrays": (two, HEAD + """
const data = [4, a, 9, b, -2, 7];
const marks = new Float32Array(6);
let t = 0;
for (let i = 5; i >= 0; i--) { if (data[i] > 8) continue; if (data[i] === 0) break; marks[i] = i + 1; t = t * 2 + data[i]; }
for (let i = 4; i > 0; i -= 2) { data[i] = t; }
console.log(data.join(","));
console.log(marks.join(","));
console.log(t);
"""),
    "zeros": (one, HEAD + """
let t = -0;
for (let i = 0; i < 3; i++) { if (i >= a) break; t = -t; }
console.log(1 / t);
for (let i = 0; i < 3; i++) { if (i < a) continue; t *= -1; }
console.log(1 / t);
"""),
    "breaks-only-log": (one, HEAD + """
for (let i = 0; i < 3; i++) {
  for (let j = 0; j < 3; j++) { if (j === a) break; console.log(j); }
  if (i === a) break
  console.log("turn");
}
console.log("end");
"""),
}

# The mark ^ shows where the diagnostic points.
LABEL = "break or continue with a label"
TARGET = "break or continue outside a counted for loop"
TURNS = "break or continue in a for loop without a proven number of turns"
N = "const n = Number(process.argv[2]);\nlet t = 0;\n"
refused = {
    "label-continue": (LABEL, N + "outer: for (let i = 0; i < 9; i++) { if (i > n) ^continue outer; t += i; }\nconsole.log(t);\n"),
    "label-break": (LABEL, N + "outer: for (let i = 0; i < 9; i++) { for (let j = 0; j < 9; j++) { if (j > n) ^break outer; t += j; } }\nconsole.log(t);\n"),
    "label-block": (TARGET, N + "for (let i = 0; i < 9; i++) { inner: { if (i > n) ^continue; t += i; } }\nconsole.log(t);\n"),
    "no-bound": (TURNS, N + "^for (let i = 0; i < n; i++) { if (i > 5) break; t += i; }\nconsole.log(t);\n"),
    "changed-counter": (TURNS, N + "^for (let i = 0; i < 9; i++) { if (i > n) { i += 2; continue; } t += i; }\nconsole.log(t);\n"),
    "changed-bound": (TURNS, "let n = Number(process.argv[2]);\nlet t = 0;\nif (!(n <= 8)) n = 8;\n^for (let i = 0; i < n; i++) { if (i > 5) continue; n += 1; t += i; }\nconsole.log(t);\n"),
    "while": (TARGET, N + "let i = 0;\nwhile (i < 9) { i++; if (i > n) ^break; t += i; }\nconsole.log(t);\n"),
    "while-inside": (TARGET, N + "for (let i = 0; i < 3; i++) { let j = 0; while (j < 4) { j++; if (j > n) ^break; t += j; } }\nconsole.log(t);\n"),
    "switch": (TARGET, "function f(x) { let t = 0; for (let i = 0; i < 3; i++) { switch (x) { case 1: t += 1; ^break; default: t += 2; } } return t; }\nconsole.log(f(Number(process.argv[2])));\n"),
    "do": (TARGET, N + "let i = 0;\ndo { i++; if (i > n) ^continue; t += i; } while (i < 9);\nconsole.log(t);\n"),
    "for-of": (TARGET, N + "const list = [1, 2, n];\nfor (const x of list) { if (x > n) ^break; t += x; }\nconsole.log(t);\n"),
    "for-of-inside": (TARGET, N + "const list = [1, 2, n];\nfor (let i = 0; i < 3; i++) { for (const x of list) { if (x > n) ^continue; t += x; } }\nconsole.log(t);\n"),
}

EMPTY = "an empty statement as the first arm of an if"
refused |= {
    "empty-before-break": (EMPTY, N + "for (let i = 0; i < 3; i++) { ^if (n > 1) ; else t += 5; if (i === 1) break; }\nconsole.log(t);\n"),
    "empty-before-continue": (EMPTY, N + "for (let i = 3; i > 0; i--) { ^if (n > 1) ; else t += 5; if (i === 1) continue; }\nconsole.log(t);\n"),
    "empty-outside": (EMPTY, N + "^if (n > 1) ; else t += 5;\nconsole.log(t);\n"),
    "same-counter": (TURNS, N + "^for (let i = 0; i < 7; i += 2) { for (let i = 7; i >= 1; i -= 2) { if (i === n) continue; t += i; } if (i >= n) break; }\nconsole.log(t);\n"),
    "empty-first-arm": (EMPTY, N + "for (let i = 0; i < 9; i++) { ^if (i < n) ; else break; t += i; }\nconsole.log(t);\n"),
    "empty-commented-arm": (EMPTY, N + "for (let i = 0; i < 9; i++) { ^if (i < n) /* ; */ ; // else\n else { t += 1; if (t > 4) continue; } t += i; }\nconsole.log(t);\n"),
}
DOWN = "a descending for loop without a proven number of turns"
refused |= {
    "down-no-start": (DOWN, N + "^for (let i = n; i > 0; i--) { t += i; }\nconsole.log(t);\n"),
    "down-no-end": (DOWN, N + "^for (let i = 9; i > n; i--) { if (i < 5) break; t += i; }\nconsole.log(t);\n"),
    "down-away": (DOWN, N + "^for (let i = 0; i < 9; i--) { if (i < n) break; t += i; }\nconsole.log(t);\n"),
    "down-changed": (DOWN, N + "^for (let i = 9; i > 0; i--) { if (i < n) { i++; break; } t += i; }\nconsole.log(t);\n"),
    "down-start-changed": (DOWN, "let n = Number(process.argv[2]);\nif (!(n <= 8)) n = 8;\nn += 1;\nlet t = 0;\n^for (let i = n; i > 0; i--) { t += i; }\nconsole.log(t);\n"),
    "down-length": (DOWN, "const s = process.argv[2];\nlet t = 0;\n^for (let i = 0; i < s.length; i--) { if (t > 3) break; t += 1; }\nconsole.log(t);\n"),
}


def generated(seed):
    """A program with random nesting of loops, tests and exits. Each effect has its own weight."""
    pick = random.Random(seed)
    weight = count(1)

    def test(names):
        left = pick.choice(names)
        right = pick.choice(["a", "b", str(pick.randrange(6))] + [name for name in names if name != left])
        return f"{left} {pick.choice(['<', '>', '<=', '>=', '===', '!=='])} {right}"

    def block(names, depth, size):
        lines = []
        for _ in range(pick.randrange(1, size + 1)):
            kind = pick.random()
            if kind < 0.35:
                lines.append(f"t += {next(weight)};")
            elif kind < 0.45 and len(names) < 3 and depth < 4:
                name = "ijk"[len(names)]
                low, high, step = pick.randrange(3), pick.randrange(6), pick.randrange(1, 4)
                sign, one, more = pick.choice([("<", "++", "+="), ("<=", "++", "+="), (">", "--", "-="), (">=", "--", "-=")])
                change = f"{name}{one}" if step == 1 else f"{name} {more} {step}"
                if one == "--":
                    low, high = high, low
                lines.append(f"for (let {name} = {low}; {name} {sign} {high}; {change}) {{ {block(names + [name], depth + 1, 4)} }}")
            elif depth < 5:
                inner = lambda: "{ " + block(names, depth + 1, 3) + " }"
                arm = pick.choice([lambda: "break;", lambda: "continue;", inner])()
                other = pick.choice([lambda: "", lambda: "", lambda: "", lambda: " else " + inner(), lambda: " else continue;"])()
                lines.append(f"if ({test(names)}) {arm}{other}")
        # An exit without a condition hides the rest, so it is rare.
        if depth and pick.random() < 0.15:
            lines.insert(pick.randrange(1, len(lines) + 1) if lines else 0, pick.choice(["break;", "continue;"]))
        return " ".join(lines)

    body = "\n".join(f"for (let i = {pick.randrange(2)}; i < {pick.randrange(1, 7)}; i++) {{ {block(['i'], 0, 6)} }}\nconsole.log(t);"
                     for _ in range(3))
    return HEAD + "let t = 0;\n" + body + "\n"


def refusals(folder):
    compiler = os.path.abspath(os.environ.get("OSNOVAJS", "target/osnovajs"))
    wrong = 0
    for name, (rule, text) in refused.items():
        at = text.index("^")
        place = f"{text.count(chr(10), 0, at) + 1}:{at - text.rfind(chr(10), 0, at)}"
        source = folder / f"{name}.mjs"
        source.write_text(text.replace("^", ""))
        packet = source.with_suffix(".osnc")
        result = subprocess.run([compiler, source.name, packet.name], cwd=folder, text=True, capture_output=True, timeout=60)
        found = re.search(r"error\[unsupported\]: (.*)\n\s*--> [^\n]*:(\d+:\d+)", result.stderr + result.stdout)
        if result.returncode != 1 or packet.exists() or not found or found[2] != place or found[1] != rule:
            wrong += 1
            print(name, "expected a refusal at", place, "got", result.returncode, result.stderr, result.stdout)
    print(f"{len(refused) - wrong}/{len(refused)} programs refused at the expected place")
    return wrong


def main(names):
    chosen = dict(programs)
    small = [(x, y) for x in ("0", "1", "2.5", "4", "NaN") for y in ("0", "2", "3", "5")]
    for seed in range(int(os.environ.get("SEEDS", "40"))):
        chosen[f"random-{seed}"] = (small, generated(seed))
    if names:
        chosen = {name: chosen[name] for name in names}
    with tempfile.TemporaryDirectory(prefix="loops-", dir=os.environ.get("TMPDIR", "target")) as tmp:
        folder = Path(tmp)
        wrong = 0 if names else refusals(folder)
        passed = 0
        with ThreadPoolExecutor(4) as pool:
            counts = list(pool.map(lambda name: check(folder, name, *chosen[name]), chosen))
        for matched, (name, (cases, body)) in zip(counts, chosen.items()):
            if matched != len(cases):
                wrong += 1
                print(f"{name}: {matched}/{len(cases)} matched\n{body}", flush=True)
            else:
                passed += matched
        print(f"{len(chosen)} programs, {passed} runs matched Node, {wrong} failures")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
