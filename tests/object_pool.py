"""From the repository root, run python3 tests/object_pool.py [NAME...].

A counted loop fills a list with fresh records. Each program builds once with
--forbid-busy and must match Node on every argument. The second half lists
programs that the compiler or Osnova must refuse, with the expected line.
The mark ^ shows this line. OSNOVAJS and OSNOVA select the binaries.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

compiler = os.path.abspath(os.environ.get("OSNOVAJS", "target/osnovajs"))
osnova = os.environ.get("OSNOVA", "osnova")
counts = ["0", "1", "3", "4", "5", "6", "100", "-0", "-1", "101", "2.5", "3.999", "4.0001", "99.5", "0.1",
          "NaN", "Infinity", "-Infinity", "1e-9", "0x6", "", " 6 ", "six"]
cases = [()] + [(x,) for x in counts]
pairs = [(), ("3",)] + [(x, y) for x in ["0", "1", "2.5", "4", "7", "NaN", "-2", "9"] for y in ["0", "1", "3", "6.5", "20", "NaN"]]
example = Path("tests/conformance/22-patterns/object-pool.mjs").read_text()
WANTED = """let wanted = Number(process.argv[2]);
if (!(wanted >= 0 && wanted <= 100)) wanted = 100;
"""
SPAWN = """function spawn(x) {
  for (const p of pool) {
    if (!p.alive) {
      p.alive = true;
      p.x = x;
      return true;
    }
  }
  return false;
}
"""
DUMP = "for (const p of pool) { console.log(p.alive); console.log(p.x); }\n"


def sized(size):
    text = example.replace("i < 4;", f"i < {size};").replace("pool[3].x", "pool.length")
    assert text != example
    return text + DUMP


programs = {
    "example": (cases, example),
    "size-0": (cases, sized(0)),
    "size-1": (cases, sized(1)),
    "size-7": (cases, sized(7)),
    "size-5000": (cases, WANTED + "const pool = [];\nfor (let i = 0; i < 5000; i++) pool.push({ x: i });\npool[4999].x += wanted;\nconsole.log(pool[4999].x + pool[4998].x);\n"),
    "spawn-5000": (cases, sized(5000).removesuffix(DUMP)),
    "size-150": (cases, sized(150)),
    # The name of the capacity, an inclusive bound, a start and a step.
    "named-size": (cases, "const SIZE = 5;\n" + sized("SIZE") + "console.log(pool[4].x);\n"),
    "bounds": (cases, WANTED + """const pool = [];
const more = [];
const none = [];
for (let i = 2; i <= 7; i += 2) { pool.push({ alive: i > 4, x: i }); }
for (let i = 0; i < 9; i += 4) more.push({ alive: !(i < 5), x: -i });
for (let i = 3; i < 3; i++) none.push({ alive: true, x: i });
""" + SPAWN + """console.log(spawn(wanted));
console.log(spawn(wanted + 1));
console.log(spawn(wanted + 2));
console.log(pool.length + more.length * 10 + none.length * 100);
for (const p of none) console.log(p.x);
for (const p of more) { console.log(p.alive); console.log(p.x); }
""" + DUMP),
    # The program reads the capacity. Each length has its own storage.
    "input-size": (pairs, """let size = Number(process.argv[2]);
if (!(size >= 0 && size <= 8)) size = 8;
let wanted = Number(process.argv[3]);
if (!(wanted >= 0 && wanted <= 100)) wanted = 100;
const pool = [];
for (let i = 0; i < size; i++) pool.push({ alive: i === 1, x: i / 4, id: i });
""" + SPAWN + """let made = 0;
for (let i = 0; i < wanted; i++) if (spawn(i * 2)) made++;
console.log(made);
console.log(pool.length);
for (let i = 0; i < pool.length; i++) { const p = pool[i]; console.log(p.x + p.id * 1000); }
"""),
    # A write reaches one record only, by each name of this record.
    "separate": (cases, WANTED + """const pool = [];
for (let i = 0; i < 3; i++) pool.push({ alive: false, x: 0, y: wanted });
pool[1].x = wanted;
pool[1].alive = true;
const p = pool[2];
p.y += 1;
p.y *= 2;
pool[2].y -= 0.5;
pool[0].y++;
console.log(pool[2].y);
console.log(pool[0] === pool[1]);
console.log(pool[2] === p);
console.log(pool[2] !== p);
for (const q of pool) { console.log(q.x); console.log(q.y); console.log(q.alive); console.log(q === p); }
"""),
    # Only a free slot is written. The log shows each record after each call.
    "busy-slots": (cases, WANTED.replace("100", "20") + """const pool = [];
for (let i = 0; i < 3; i++) pool.push({ alive: i === 1, x: -1, writes: 0 });
function spawn(x) {
  for (const p of pool) {
    if (!p.alive) { p.alive = true; p.x = x; p.writes++; return true; }
  }
  return false;
}
function release(x) {
  for (const p of pool) { if (p.alive && p.x === x) { p.alive = false; return true; } }
  return false;
}
for (let i = 0; i < wanted; i++) {
  console.log(spawn(i));
  if (i % 3 === 2) console.log(release(i - 1));
  for (const p of pool) { console.log(p.x); console.log(p.writes); console.log(p.alive); }
}
"""),
    # Numbers, several exits, exits in both arms and statements after an exit.
    "exits": (pairs, """const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const pool = [];
for (let i = 0; i < 4; i++) pool.push({ on: i > 0, v: i * 3, seen: 0 });
function find(x, y) {
  let steps = 0;
  for (const p of pool) {
    steps += 1;
    p.seen += 1;
    if (p.on) {
      if (p.v > x) return p.v;
      if (p.v === y) { p.v += 0.5; return -p.v; } else { steps += 10; }
      p.seen += 100;
    }
    steps += 1000;
  }
  if (steps > 5) return steps;
  return 0;
}
function first(x) { for (const p of pool) { p.seen += x; return p.seen; } return -1; }
function take(x, y) {
  let tried = 0;
  if (x > 1) {
    for (const p of pool) {
      tried += 1;
      if (p.v > y) { p.seen += tried; return true; }
    }
    pool[0].seen += tried;
  }
  return y > 2;
}
function either(x) { for (const p of pool) { if (p.v > x) return 1; else return 2; } return 3; }
console.log(find(a, b));
console.log(find(b, a));
console.log(first(a));
console.log(either(b));
console.log(take(a, b));
console.log(take(b, a));
for (const p of pool) { console.log(p.v); console.log(p.seen); }
"""),
    "two-loops": (pairs, """const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const left = [];
const right = [];
for (let i = 0; i < 3; i++) left.push({ v: i });
for (let i = 0; i < 2; i++) right.push({ v: i * 2, hits: 0 });
function pair(x) {
  for (const p of left) {
    for (const q of right) {
      q.hits += 1;
      if (p.v + q.v === x) return p.v * 10 + q.v;
    }
    p.v += 0;
  }
  for (const r of right) if (r.v > x) return -r.v;
  return 99;
}
function guarded(x, y) {
  if (x > 1) { for (const p of left) { if (p.v > y) return p.v; } x = 7; }
  return x;
}
console.log(pair(a));
console.log(pair(b));
console.log(guarded(a, b));
for (const q of right) console.log(q.hits);
"""),
    # A record and its list are arguments. A function without a result updates them.
    "arguments": (cases, WANTED + """const pool = [];
for (let i = 0; i < 4; i++) pool.push({ x: i, v: Math.sqrt(i) });
function move(p, d) { p.x += d * p.v; return p.x; }
function step(list, d) { for (const p of list) { const q = p; q.v = -q.v; move(q, d); } return list.length; }
function total() { let sum = 0; for (const p of pool) sum += p.x; return sum; }
console.log(step(pool, wanted));
console.log(total());
console.log(move(pool[3], 2));
console.log(total());
"""),
    # The functions come before the list. One of them has two names for it.
    "later-list": (cases, WANTED + SPAWN + """function count() { let n = 0; for (const p of pool) { if (p.alive) n++; } return n; }
const pool = [];
const other = [];
for (let i = 0; i < 4; i++) pool.push({ alive: false, x: 0 });
for (let i = 0; i < 2; i++) { other.push({ alive: true, x: 5 }); }
const same = pool;
let made = 0;
for (let i = 0; i < wanted; i++) if (spawn(i * 2)) made++;
console.log(made + count() * 10);
for (const p of same) console.log(p.x);
console.log(other[1].x);
"""),
    "indexes": (cases, WANTED + """const N = 6;
const pool = [];
for (let i = 0; i < N; i++) pool.push({ x: i * i, used: false });
for (let i = 0; i < N; i++) { pool[i].x += wanted; pool[i].used = pool[i].x > 20; }
for (let i = 0; i < 3; i += 2) pool[i].x = -1;
let used = 0;
for (let i = 0; i < pool.length; i++) { if (pool[i].used) used++; }
console.log(used);
for (const p of pool) console.log(p.x);
"""),
}

HEAD = "const a = Number(process.argv[2]);\nconst pool = [];\n"
FILL = "for (let i = 0; i < 4; i++) pool.push({ alive: false, x: 0 });\n"
LOG = "console.log(pool[0].x + a);\n"
# The owner of the refusal, its code and the program.
refused = {
    "shared": ("osnovajs", "unsupported", HEAD + "const one = { alive: false, x: 0 };\nfor (let i = 0; i < 4; i++) ^pool.push(one);\n" + LOG),
    "sees-list": ("osnovajs", "unsupported", HEAD + "for (let i = 0; i < 4; i++) ^pool.push({ x: pool.length });\n" + LOG),
    "calls": ("osnovajs", "unsupported", HEAD + "function size() { return pool.length; }\nfor (let i = 0; i < 4; i++) ^pool.push({ x: size() });\n" + LOG),
    "second-loop": ("osnovajs", "unsupported", HEAD + FILL + "for (let i = 0; i < 4; i++) ^pool.push({ alive: false, x: 0 });\n" + LOG),
    "late-push": ("osnovajs", "unsupported", HEAD + FILL + "^pool.push({ alive: false, x: 0 });\n" + LOG),
    "push-in-walk": ("osnovajs", "unsupported", HEAD + FILL + "for (const p of pool) ^pool.push({ alive: p.alive, x: 0 });\n" + LOG),
    "conditional": ("osnovajs", "unsupported", HEAD + "for (let i = 0; i < 4; i++) if (i > a) ^pool.push({ x: 0 });\n" + LOG),
    "text-field": ("osnovajs", "unsupported", HEAD + "for (let i = 0; i < 4; i++) ^pool.push({ x: 0, name: \"p\" });\n" + LOG),
    "new-field": ("osnovajs", "unsupported", HEAD + FILL + "for (const p of pool) ^p.y = a;\n" + LOG),
    "missing-field": ("osnovajs", "unsupported", HEAD + FILL + "^console.log(pool[0].y);\n"),
    "other-kind": ("osnovajs", "unsupported", HEAD + FILL + "^pool[0].alive = a;\n" + LOG),
    "no-bound": ("osnova", "A", HEAD + "for (let i = 0; i < a; i++) ^pool.push({ x: 0 });\nconsole.log(pool.length);\n"),
    "behind": ("osnova", "A4", HEAD + FILL + "^console.log(pool[4].x);\n"),
    "empty": ("osnova", "A4", HEAD + FILL.replace("< 4", "< 0") + "^console.log(pool[0].x);\n"),
    "input-index": ("osnova", "A4", HEAD + FILL + "^console.log(pool[a].x);\n"),
    "one-sided": ("osnova", "A4", HEAD + FILL + "if (a < 4) ^console.log(pool[a].x);\n"),
    "work": ("osnova", "A4", sized(5000).removesuffix(DUMP) + "^" + DUMP),
    "functions": ("osnovajs", "unsupported", HEAD + "for (let i = 0; i < 4; i++) ^pool.push(() => i);\nconsole.log(a);\n"),
}


def run(*args, **options):
    return subprocess.run(args, capture_output=True, timeout=120, **options)


def build(folder, name, text):
    """Return the tool, code, line and message of a refusal, or None."""
    source, package, program = folder / f"{name}.mjs", folder / f"{name}.osnc", folder / name
    source.write_text(text)
    for tool, command in [("osnovajs", [compiler, source, package]),
                          ("osnova", [osnova, "build", "--forbid-busy", "-o", program, package])]:
        result = run(*command)
        if result.returncode:
            error = re.sub(r"\x1b\[[0-9;]*m", "", result.stderr.decode(errors="replace"))
            found = re.search(r"error\[(\w+)\]: ([^\n]*)\n\s*--> [^\n]*?:(\d+):\d+", error)
            assert found and not (program if tool == "osnova" else package).exists(), (name, tool, error)
            return tool, found[1], int(found[3]), found[2]
    return None


def compare(folder, name):
    arguments, text = programs[name]
    failure = build(folder, name, text)
    if failure:
        return f"{name}: {failure}", 1
    wrong = []
    for args in arguments:
        want, got = run("node", folder / f"{name}.mjs", *args), run(folder / name, *args)
        if want.returncode or (want.returncode, want.stdout) != (got.returncode, got.stdout):
            wrong.append((args, want.stdout[:200], got.returncode, got.stdout[:200]))
    return f"{name}: {len(arguments) - len(wrong)}/{len(arguments)} matched Node {wrong[:2] or ''}", len(wrong)


def refuse(folder, name):
    tool, code, text = refused[name]
    line = text.count("\n", 0, text.index("^")) + 1
    found = build(folder, name, text.replace("^", ""))
    good = found is not None and found[0] == tool and found[1].startswith(code) and found[2] == line
    return f"{name}: " + (f"refused at line {line}: {found[3]}" if good else f"expected {tool} {code} at line {line}, got {found}"), int(not good)


if __name__ == "__main__":
    names = sys.argv[1:] or [*programs, *refused]
    wanted = subprocess.check_output(["node", "tests/conformance/22-patterns/object-pool.mjs", "6"])
    assert wanted == b"4\n6\n", wanted
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp:
        with ThreadPoolExecutor(3) as pool:
            jobs = [pool.submit(compare if name in programs else refuse, Path(tmp), name) for name in names]
            results = [job.result() for job in jobs]
    print(*(text for text, _ in results), sep="\n")
    failed = sum(wrong > 0 for _, wrong in results)
    print(f"{len(results) - failed}/{len(results)} object pool programs passed")
    raise SystemExit(failed > 0)
