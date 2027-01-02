"""Destructured option parameters must take a default only for undefined."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import tempfile

COMPILER = "target/osnovajs"


def compare(case):
    name, source, runs = case
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    binary = folder / name
    made = subprocess.run([COMPILER, src, package], capture_output=True, env={"PATH": ""})
    assert made.returncode == 0, (name, made.stderr.decode())
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for args in runs:
        reference = subprocess.check_output(["node", src, *args], timeout=10)
        got = subprocess.check_output([binary, *args], env={"PATH": ""}, timeout=10)
        assert reference == got, (name, args, reference, got)
    return f"{name} matched Node on {len(runs)} inputs"


def refuse(case):
    name, source, message, where = case
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    made = subprocess.run([COMPILER, src, package], capture_output=True, env={"PATH": ""})
    error = re.sub(r"\x1b\[[0-9;]*m", "", made.stderr.decode())
    assert made.returncode == 1 and not package.exists(), (name, error)
    site = source.index(where)
    line = source.count("\n", 0, site) + 1
    column = site - (source.rfind("\n", 0, site) + 1) + 1
    assert message in error and f":{line}:{column}\n" in error, (name, line, column, error)
    return f"{name} refused"


INPUT = "const a = Number(process.argv[2]);\n"
NUMBERS = [["5"], ["0"], ["-0"], ["-2.5"], ["x"], ["1e308"], []]
TEXTS = [["5"], ["5", "ghost"], ["5", ""], []]

CASES = [
    ("fixture", Path("tests/conformance/22-patterns/options-with-defaults.mjs").read_text(), NUMBERS),
    ("fields", INPUT + """
function show({ speed = 1, lives = 3, name = "rider", live = true } = {}) {
  const sign = live ? 1 : -1;
  return name + ":" + speed * lives + ":" + sign;
}
console.log(show());
console.log(show(undefined));
console.log(show({}));
console.log(show({ speed: undefined, name: undefined, live: undefined, lives: undefined }));
console.log(show({ speed: 0, lives: a, name: "", live: false }));
console.log(show({ name: "ghost", lives: a }));
console.log(show({ lives: a, name: "ghost" }));
console.log(show({ live: false, lives: 2, name: "x", speed: a }));
console.log(show({ extra: 9, speed: a }));
console.log(show());
""", NUMBERS),
    ("closed", """
function area({ w = 2, h = w * 3 } = {}) { return w * h; }
console.log(area());
console.log(area({ h: 5 }));
console.log(area({ w: 0 }));
""", [[]]),
    ("order", INPUT + """
let count = 0;
function next(step) { count += step; return count; }
function take({ first = next(1), second = next(10), third = first + second } = {}) {
  return first * 1000000 + second * 1000 + third;
}
console.log(take());
console.log(count);
console.log(take({ second: a }));
console.log(count);
console.log(take({ third: next(100), first: next(1000) }));
console.log(count);
console.log(take({ third: 0, second: 0, first: 0 }));
console.log(count);
""", NUMBERS),
    ("fallback", INPUT + """
let made = 0;
function size() { made += 1; return made + a; }
function box(scale, { w = 1, h = 2 } = { h: size(), w: scale }, last = 7) {
  return w * 100 + h * 10 + last;
}
console.log(box(a));
console.log(box(3));
console.log(made);
console.log(box(3, {}));
console.log(box(3, { h: a }, 1));
console.log(made);
console.log(box(a, undefined, 2));
console.log(made);
""", NUMBERS),
    ("renamed", INPUT + """
const speed = 40;
function move({ speed: pace = speed, by: step }, { by = step } = {}) { return pace * 100 + step * 10 + by; }
console.log(move({ by: a }));
console.log(move({ by: a, speed: 2 }, { by: 9 }));
console.log(move({ speed: a, by: 1 }, {}));
""", NUMBERS),
    ("aliases", INPUT + """
const shared = { speed: a, lives: 2 };
function grow({ speed = 1, lives = 1 } = {}) {
  speed = speed + lives;
  speed *= 2;
  return speed;
}
console.log(grow(shared));
console.log(shared.speed);
shared.speed = 9;
console.log(grow(shared));
if (a > 0) { shared.lives = 50; }
console.log(grow(shared));
console.log(grow());
console.log(grow({ lives: a }));
""", NUMBERS),
    ("early", INPUT + """
function clamp({ value = 5, low = 0, high = 10 } = {}) {
  if (value < low) return low;
  if (value > high) return high;
  return value;
}
console.log(clamp());
console.log(clamp({ value: a }));
console.log(clamp({ high: a, value: 3 }));
console.log(clamp({ value: a, high: 4, low: -1 }));
""", NUMBERS),
    ("forms", INPUT + """
function scale({ by = 2, x }) { return x * by; }
class Rider {
  constructor({ hp = 3, pace = a } = {}) { this.hp = hp; this.pace = pace; }
  run({ turns = 2 } = {}) { return this.hp * 100 + this.pace * turns; }
}
const one = new Rider();
const two = new Rider({ pace: 1, hp: a });
console.log(scale({ x: a }));
console.log(scale({ by: 0, x: 5 }));
console.log(one.run());
console.log(two.run({ turns: a }));
console.log(one.run({}));
""", NUMBERS),
    ("nested_calls", INPUT + """
function inner({ x = 1, y = 2 } = {}) { return x * 10 + y; }
function outer({ x, y = 4 } = {}) { return inner({ y: x, x: y }) + inner({ x: x }) + inner(); }
console.log(outer({ x: a }));
console.log(outer({ y: a }));
console.log(outer());
for (let i = 0; i < 3; i++) { console.log(outer({ x: i, y: a })); }
""", NUMBERS),
    ("text", """
const word = process.argv[3];
function greet({ name = "rider", mark = "!" } = {}) { return name + ":" + mark; }
console.log(greet({ name: word }));
console.log(greet({ mark: word }));
console.log(greet({ mark: word, name: word }));
console.log(greet({}));
function again({ name = "none" } = {}) { return greet({ name: name }) + name; }
console.log(again({ name: word }));
""", TEXTS),
    ("built", INPUT + """
function label({ name = "n" + a, mark = a > 1 ? "many" : "one" } = {}) { return name + ":" + mark; }
console.log(label());
console.log(label({ mark: "-" }));
console.log(label({ name: "" }));
""", NUMBERS),
    ("repeated", INPUT + """
function f({ x = 1, y = x + 1, name = "r" } = {}) { return name + (x * 100 + y); }
""" + "".join(f"console.log(f({{ y: {i}, x: a }}));\nconsole.log(f({{ name: \"\" }}));\n" for i in range(20)), NUMBERS),
    ("empty", INPUT + """
function nothing({} = {}) { return a + 1; }
console.log(nothing());
console.log(nothing({ x: 1 }));
""", NUMBERS),
]

HEAD = INPUT + "function f({ x = 1, y = 2 } = {}) { return x + y; }\n"
REFUSED = [
    ("null_argument", HEAD + "console.log(f(null));\n", "a default does not replace null", "null"),
    ("null_field", HEAD + "console.log(f({ x: a, y: null }));\n", "null in a record field", "null"),
    ("no_default", INPUT + "function f({ x = 1 }) { return x + a; }\nconsole.log(f());\n", "has no default", "f());"),
    ("no_default_undefined", INPUT + "function f({ x = 1 }) { return x + a; }\nconsole.log(f(undefined));\n", "has no default", "f(undefined"),
    ("number_argument", HEAD + "console.log(f(a));\n", "needs a record", "a));"),
    ("instance", INPUT + "class P { constructor() { this.x = 1; } }\nfunction f({ x = 1 } = {}) { return x + a; }\nconsole.log(f(new P()));\n", "needs a record", "new P()"),
    ("redeclared", INPUT + "function f(x, { x = 1 } = {}) { return x + a; }\nconsole.log(f(1));\n", "duplicate parameter name", "x = 1"),
    ("shorthand", HEAD + "const x = 2;\nconsole.log(f({ x }));\n", "record literal", "{ x })"),
    ("open_choice", INPUT + "const w = process.argv[3];\nfunction pick() { return a > 1 ? w : \"x\"; }\nfunction f({ x = \"d\" } = {}) { return x + \"!\"; }\nconsole.log(f({ x: pick() }));\n", "can be undefined", "x = \"d\""),
    ("arrow", INPUT + "const f = ({ x = 1 } = {}) => x;\nconsole.log(f({ x: a }));\n", "arrow function", "{ x = 1 }"),
    ("rest", INPUT + "function f({ x = 1, ...others } = {}) { return x + a; }\nconsole.log(f());\n", "rest element", "...others"),
    ("nested", INPUT + "function f({ x: { z = 1 } = {} } = {}) { return z + a; }\nconsole.log(f());\n", "nested pattern", "z = 1"),
    ("array", INPUT + "function f([x = 1] = []) { return x + a; }\nconsole.log(f());\n", "array pattern", "[x = 1]"),
    ("text_key", INPUT + "function f({ \"x\": z = 1 } = {}) { return z + a; }\nconsole.log(f());\n", "plain names", "\"x\""),
    ("inherited", INPUT + "function f({ toString = 1 } = {}) { return a; }\nconsole.log(f());\n", "Object.prototype", "toString"),
    ("built_in", INPUT + "function f({ Map = 1 } = {}) { return Map + a; }\nconsole.log(f());\n", "hides a built-in name", "Map = 1"),
    ("undefined_read", INPUT + "function f({ x, y = 1 } = {}) { return y + x; }\nconsole.log(f({ y: a }));\n", "has no default", "x; }"),
    ("dead_zone", "const y = 9;\n" + INPUT + "function f({ x = y, y = 1 } = {}) { return x + a; }\nconsole.log(f());\n", "read before its declaration", "y, y = 1"),
    ("own_default", "const x = 9;\n" + INPUT + "function f({ x = x } = {}) { return x + a; }\nconsole.log(f());\n", "read before its declaration", "x } ="),
    ("late_call", "const w = process.argv[2];\nlet n = 0;\nfunction up() { n += 1; return n; }\nfunction f({ x = up() } = {}) { return x + \"!\"; }\nconsole.log(f({ x: w }));\n", "missing at run time", "up() }"),
]

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="target") as tmp, ThreadPoolExecutor(4) as pool:
        folder = Path(tmp)
        for line in [*pool.map(compare, CASES), *pool.map(refuse, REFUSED)]:
            print(line)
