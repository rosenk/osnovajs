"""From the repository root, run python3 tests/early_returns.py [NAME...].

Named functions with more than one exit run on inputs from process.argv and
must match Node. Each skipped path holds something that the output would
show: a log, a write to a module variable or a call. The second half lists
programs that the compiler must refuse, with the place of the diagnostic.

OSNOVAJS and OSNOVA select the binaries, as in lowering_differential.py.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from lowering_differential import compare

HEAD = """const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
"""
special = ["-0", "0", "1", "-1", "2", "0.5", "NaN", "Infinity", "-Infinity", "5e-324", "-5e-324",
           "2.2250738585072014e-308", "1.7976931348623157e+308", "9007199254740993",
           "0.9999999999999999", "1.0000000000000002"]
one = [(), ("",)] + [(x,) for x in special]
few = ["-0", "0", "1", "-3.5", "2", "NaN", "Infinity"]
two = [(), ("7",)] + [(x, y) for x in few for y in few]
words = [(), ("",), ("blue",), ("sun",), ("Blue",), ("blue", "1"), ("sun", "-0.44"),
         ("sun", "0.54"), ("blue", "NaN"), ("blue", "0"), ("blue", "-0"), ("x", "2")]

programs = {
    # A range check, a second check, an assigned parameter and a local value.
    "range": (two, """
function ramp(x, low, high) {
  if (x <= low) return 0;
  if (x >= high) return 1;
  x = (x - low) / (high - low);
  const square = x * x;
  return square * (3 - 2 * x);
}
""" + HEAD + """
console.log(ramp(a, 0, 1));
console.log(ramp(a, b, 2));
console.log(ramp(a, a, b));
console.log(1 / ramp(b, a, -a));
"""),
    "both-arms": (two, """
function gap(x, y) { if (x === y) { return 1; } else { return x - y; } }
function side(x, y) { if (x < y) return -1; else if (x > y) return 1; else return x / y; }
function above(x, y) { if (x > y) return true; return !(x === y); }
""" + HEAD + """
console.log(gap(a, b));
console.log(side(a, b));
console.log(above(a, b));
console.log(gap(side(a, b), gap(b, a)));
"""),
    # A zero and a negative zero must survive each path.
    "zeros": (one, """
function keep(x) { if (x === 0) return x; if (x < 0) { return -x; } return x * 0; }
""" + HEAD + """
console.log(1 / keep(a));
"""),
    "effects": (two, """
let count = 0;
function visit(x, y) {
  count += 1;
  if (x > y) { console.log("first"); count += 10; return count; }
  console.log("between");
  if (x === y) { count += 100; console.log("second"); return x; }
  count += 1000;
  console.log("last");
  return count + y;
}
""" + HEAD + """
console.log(visit(a, b));
console.log(count);
console.log(visit(b, a));
console.log(count);
"""),
    # Arguments run once and from left to right, also when they are not used.
    "arguments": (two, """
let order = 0;
function next(x) { order = order * 10 + 1; if (x > 0) return x; order += 1; return -x; }
function pick(x, y, z) { if (x > y) return x; if (y > z) return y; return 5; }
""" + HEAD + """
console.log(pick(next(a), next(b), next(a - b)));
console.log(order);
console.log(pick(1, 0, next(b)));
console.log(order);
"""),
    "second-arm": (two, """
let trace = 0;
function low(x, y) {
  let z = x;
  if (x < y) { z = y * 2; trace += 1; } else { trace += 7; return z; }
  trace += 20;
  return z + 1;
}
function tail(x, y) {
  if (x < y) { x = x + 1; } else if (x === y) return 9; else { return y; }
  return x * 3;
}
""" + HEAD + """
console.log(low(a, b));
console.log(trace);
console.log(tail(a, b));
"""),
    # Some paths of an arm return and other paths continue after the if.
    "join": (two, """
let trace = 0;
function inner(x, y) {
  let z = 1;
  if (x > 0) {
    if (y > 0) { trace += 1; return x; }
    z = 2;
    trace += 10;
  }
  trace += 100;
  return z + y;
}
function both(x, y) {
  let z = 0;
  if (x >= 1) {
    z = 1;
    if (y < 0) return y;
    if (y === 2) { return 2; } else { z += 4; }
  } else {
    if (x < 0) { if (y > 1) return -5; z = 8; }
    trace += 1000;
  }
  if (z > 7) { if (y === 1) return 77; trace += 3; }
  return z * 10 + y;
}
""" + HEAD + """
console.log(inner(a, b));
console.log(trace);
console.log(both(a, b));
console.log(trace);
"""),
    "deep-join": (two, """
let trace = 0;
function deep(x, y) {
  if (x > -1) {
    if (x > 0) {
      if (x > 1) { if (y > 1) return 1; trace += 1; } else if (y === 0) { return 2; }
      trace += 10;
      if (y < 0) { return 3; }
    }
    trace += 100;
    if (y === 1) return 4; else trace += 1000;
  }
  trace += 10000;
  return 5;
}
""" + HEAD + """
console.log(deep(a, b));
console.log(trace);
console.log(deep(b, a) + deep(a, a));
console.log(trace);
"""),
    "after-return": (two, """
let count = 0;
function stop(x, y) {
  if (x > y) { return x; count += 1; console.log("no"); }
  { count += 5; return y; }
  count += 100;
  return 3;
}
function plain(x) { return x + count; console.log("never"); }
function unused(x) { if (x > 1) return 1; else return x; let t = x * 2; count += t; return t; }
""" + HEAD + """
console.log(stop(a, b));
console.log(count);
console.log(plain(a) - unused(b));
"""),
    # Names of a closed block can be declared again or belong to the module.
    "names": (two, """
const scale = 5;
function area(x, y) {
  if (x > y) { const t = x * 2; return t; }
  if (x === y) { const scale = 3; let t = y; t += scale; return t; }
  const t = x - y;
  return t * scale;
}
function other(x) { if (x > 1) { const scale = 2; x = scale; } else { return x; } return x * scale; }
""" + HEAD + """
console.log(area(a, b));
console.log(area(b, a));
console.log(other(a));
"""),
    "nested-calls": (two, """
function unit(x) { if (x <= 0) return 0; if (x >= 1) return 1; return x; }
function outside(x) { return x < 0 || x > 1; }
function small(x) { if (x < 0) return false; return x < 0.75; }
function mix(x, y) {
  if (outside(x)) return unit(x) * 2;
  if (small(y)) { return unit(y) + 3; }
  let k = unit(x - y);
  if (small(k)) k = 7;
  return k + unit(unit(y) + unit(x));
}
""" + HEAD + """
console.log(mix(a, b));
console.log(mix(b, a));
if (small(a)) console.log("small"); else console.log("large");
"""),
    "loops": (two, """
function power(x, n) {
  if (x === 0) return 0;
  let y = 1;
  for (let i = 0; i < 4; i++) { if (i < n) { y *= x; } }
  if (y > 10) return 10;
  return y;
}
""" + HEAD + """
let sum = 0;
for (let i = 0; i < 3; i++) { sum += power(a, b); }
console.log(sum);
"""),
    "text-tests": (words, """
function weight(name, t) {
  let e = name === "blue" ? 0.86 : name === "sun" ? 0.765 : 0;
  if (e === 0) return 0;
  let n = t <= 0 ? (t - -0.44) / 0.44 : (0.54 - t) / 0.54;
  return e + 0.06 * n;
}
const t = Number(process.argv[3]);
console.log(weight(process.argv[2], t));
"""),
    "fields": (two, """
function length(p) { if (p.x === 0) return p.y; if (p.y === 0) return p.x; return Math.sqrt(p.x * p.x + p.y * p.y); }
""" + HEAD + """
console.log(length({ x: a, y: b }));
"""),
    "then-switch": (words, """
function code(name, t) {
  if (t > 1) return -1;
  switch (name) { case "blue": return 1; case "sun": return 2; default: return 3; }
}
console.log(code(process.argv[2], Number(process.argv[3])));
"""),
    # Arrows run only on the selected path. They also give tests and arguments.
    "arrow-calls": (two, """
let trace = 0;
const clamp = (x) => Math.max(0, Math.min(1, x));
const above = (x, y) => x > y;
const mark = (x) => { trace += 1; console.log("mark"); return x * 2; };
function ease(x, y) {
  if (above(x, y)) return clamp(x);
  if (x !== y) { trace += 10; return mark(y) + clamp(x - y); }
  if (x > 1) { if (above(y, 2)) return mark(x); trace += 100; }
  x = clamp(x);
  return later(x) - y;
}
const later = (x) => x + 0.25;
const twice = (x, y) => ease(x, y) * 2;
""" + HEAD + """
console.log(ease(a, b));
console.log(trace);
console.log(ease(mark(b), clamp(a)));
console.log(trace);
console.log(twice(b, a));
console.log(trace);
"""),
    "different": (two, """
function part(x, y, value) { if (x !== y) { return (value - x) / (y - x); } else { return 0; } }
""" + HEAD + """
console.log(part(a, b, 0.5));
console.log(part(b, a, a));
"""),
    # A name of an inner block hides a parameter, a local and a constant.
    "shadows": (two, """
const k = 5;
function f(x, y) {
  let t = y;
  if (x > y) { const t = x * 2; if (t > 4) return t; x += t; }
  if (x === y) { let x = 3; x += k; return x + t; } else { const k = 2; if (y < 0) return k + t; t += k; }
  return t * k + x;
}
""" + HEAD + """
console.log(f(a, b));
console.log(f(b, a));
"""),
    "comments": (one, """
function f(x) {
  if (x > 1 /* else ; */) // ; else
    return 1;
  return 2;
}
""" + HEAD + "console.log(f(a));\n"),
}

# Each program is valid in Node. The mark ^ shows where the diagnostic points.
refused = {
    "no-value": "^function f(x) { if (x > 1) return 1; }\nconsole.log(f(Number(process.argv[2])));\n",
    "second-only": "^function f(x) { if (x > 1) { x = 2; } else { return 1; } }\nconsole.log(f(Number(process.argv[2])));\n",
    "empty-return": "function f(x) { if (x > 1) ^return; console.log(x); }\nf(Number(process.argv[2]));\n",
    "mixed-types": "function f(x) { if (x > 1) return true; ^return 2; }\nconsole.log(f(Number(process.argv[2])));\n",
    "text-result": "function f(x) { if (x > 1) ^return \"a\"; return \"b\"; }\nconsole.log(f(Number(process.argv[2])));\n",
    "boolean-join": "function f(x) { if (x > 1) { if (x > 2) ^return true; x = 0; } return x > 0; }\nconsole.log(f(Number(process.argv[2])));\n",
    "empty-first-arm": "^function f(x) { if (x > 1) ; else return 2; return 3; }\nconsole.log(f(Number(process.argv[2])));\n",
    "empty-plain-arm": "^function f(x) { let y = 1; if (x > 1) ; else y = 2; if (x > 3) return 3; return y; }\nconsole.log(f(Number(process.argv[2])));\n",
    "early-read": "const y = 5;\n^function f(x) { if (x > 1) return y; const y = 2; return x; }\nconsole.log(f(Number(process.argv[2])) === 0);\n",
    "early-read-of-skipped": "const y = 5;\n^function f(x) { if (x > 1) return y; return x; const y = 2; }\nconsole.log(f(Number(process.argv[2])) === 0);\n",
    "arrow-exit": "const f = (x) => { if (x > 1) ^return 1; return 2; };\nconst a = Number(process.argv[2]);\nconsole.log(f(a));\n",
    "return-in-loop": "function f(x) { for (let i = 0; i < 4; i++) { if (i > x) ^return i; } return 9; }\nconsole.log(f(Number(process.argv[2])));\n",
    "recursion": "function f(x) { if (x <= 1) return 1; return x * ^f(x - 1); }\nconsole.log(f(Number(process.argv[2])));\n",
    "number-test": "function f(x) { ^if (x) return 1; return 2; }\nconsole.log(f(Number(process.argv[2])));\n",
}


def refusals():
    compiler = os.path.abspath(os.environ.get("OSNOVAJS", "target/osnovajs"))
    wrong = 0
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp:
        for name, text in refused.items():
            at = text.index("^")
            place = f"{text.count(chr(10), 0, at) + 1}:{at - text.rfind(chr(10), 0, at)}"
            source = Path(tmp) / f"{name}.mjs"
            source.write_text(text.replace("^", ""))
            packet = source.with_suffix(".osnc")
            result = subprocess.run([compiler, source.name, packet.name], cwd=tmp, text=True,
                                    capture_output=True, timeout=60)
            found = re.search(r"error\[\w+\]: .*\n\s*--> [^\n]*:(\d+:\d+)", result.stderr + result.stdout)
            if result.returncode != 1 or packet.exists() or not found or found[1] != place:
                wrong += 1
                print(name, "expected a refusal at", place, "got", result.returncode, result.stderr, result.stdout)
    print(f"{len(refused) - wrong}/{len(refused)} programs refused at the expected place")
    return wrong


if __name__ == "__main__":
    names = sys.argv[1:]
    wrong = 0 if names else refusals()
    compare({name: programs[name] for name in names or programs})
    raise SystemExit(1 if wrong else 0)
