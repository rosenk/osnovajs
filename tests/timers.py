"""From the repository root, run python3 tests/timers.py [NAME...].

Timers of programs that read process.argv must match Node. Different due
times stand at least 20 ms apart, so a slow machine does not change their
order in Node. The second half lists programs that the compiler must refuse,
with the message and the place of the diagnostic.

OSNOVAJS and OSNOVA select the binaries, as in lowering_differential.py.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile

COMPILER = os.environ.get("OSNOVAJS", "target/osnovajs")
OSNOVA = os.environ.get("OSNOVA", "osnova")
NUMBERS = [(), ("",), ("2",), ("0",), ("-0",), ("-1.5",), ("0.1",), ("1e308",), ("NaN",), ("Infinity",)]
SMALL = [("0",), ("1",), ("2",), ("3",)]

FRAMES = Path("tests/conformance/22-patterns/frames-by-timer.mjs").read_text()
HEAD = """const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
"""
CHAIN = HEAD + """let frame = 0;
let position = 0;
function tick() {
  position += a;
  BODY
}
setTimeout(tick, 0);
console.log("started");
"""


def chain(body):
    return CHAIN.replace("BODY", body)


PROGRAMS = {
    "fixture": (NUMBERS, FRAMES),
    **{f"frames-{count}": ([("2",), ("-0.5",)], FRAMES.replace("frame < 3", f"frame < {count}"))
       for count in [-1, 0, 1, 2, 4, 2.5, 60]},
    # Every form of a counter and of its limit.
    "at-most": (SMALL, chain('frame += 2; if (frame <= 7) { setTimeout(tick); } console.log(frame + ":" + position);')),
    "after": (SMALL, chain('if (frame < 4) setTimeout(tick, 1); frame = frame + 1; console.log(frame + ":" + position);')),
    "turned": (SMALL, chain('frame++; if (4 > frame) setTimeout(tick, 1); else console.log(frame + ":" + position);')),
    "else-arm": (SMALL, chain('frame++; if (frame >= 5) console.log(frame + ":" + position); else setTimeout(tick, 0);')),
    "both": ([("1", "9"), ("0", "9"), ("1", "-1")],
             chain('frame++; if (a > 0 && frame < 5 && b > 0) setTimeout(tick, 0); console.log(frame + ":" + position);')),
    "falling": (SMALL, HEAD + """let left = 6;
function tick() {
  left -= 2;
  console.log("left " + left + " " + a * left);
  if (left > 0) setTimeout(tick, 2);
}
setTimeout(tick, 2);
console.log("started");
"""),
    "named-limit": (SMALL, "const END = 4;\n" + chain('frame++; if (frame < END) setTimeout(tick, 0); else console.log(frame + ":" + position);')),
    # The number of frames is an input too.
    "input-limit": ([("2",), ("2", "0"), ("2", "1"), ("2", "7"), ("2", "19"), ("2", "20"), ("2", "1e9"), ("2", "-3"),
                     ("2", "NaN"), ("2", "2.5")], HEAD + """let count = Number(process.argv[3]);
if (!(count >= 0 && count < 20)) count = 5;
let frame = 0;
let position = 0;
function tick() {
  position += a;
  frame++;
  if (frame < count) setTimeout(tick, 0);
  else console.log(frame + ":" + position);
}
setTimeout(tick, 0);
console.log("started " + count);
"""),
    "smaller-limit": ([("2",), ("2", "0"), ("2", "3"), ("2", "12"), ("2", "Infinity"), ("2", "NaN")],
                      HEAD + "const end = Math.min(b, 10);\n" + CHAIN[len(HEAD):].replace(
                          "BODY", 'frame++; if (frame < end) setTimeout(tick, 0); else console.log(frame + ":" + position);')),
    # The earliest time runs first. Equal times keep the order of the calls.
    "order": ([(x, y) for x in "0123" for y in "0123"], HEAD + """let step = 0;
function one() { step++; console.log("one " + step); }
function two() { step++; console.log("two " + step); }
function three() { step++; console.log("three " + step); setTimeout(one, 50); }
setTimeout(one, a * 40);
setTimeout(two, b * 40);
setTimeout(three, 40);
setTimeout(two, 40);
console.log("started");
"""),
    "delays": ([("NaN",), ("-5",), ("0",), ("-0",), ("0.5",), ("1",), ("1.9",), ("Infinity",), ("-Infinity",),
                ("2147483647.5",), ("2147483648",), ("1e300",), ("5e-324",), ()], HEAD + """
function one() { console.log("one"); }
function two() { console.log("two"); }
setTimeout(two, 1);
setTimeout(one, a);
setTimeout(two);
setTimeout(one, 40);
"""),
    # A callback plans for its own time, not for the time of the module.
    "nested": (SMALL, HEAD + """let count = 0;
function late() { console.log("late " + count); }
function early() {
  count += 1;
  console.log("early " + count);
  if (count < 4) { setTimeout(early, 40); setTimeout(late, 20); }
}
setTimeout(late, 100);
setTimeout(early, 0);
console.log(a);
"""),
    "cancel": ([(x, y) for x in "0123" for y in "01"], HEAD + """let hits = 0;
function one() { hits += 1; console.log("one " + hits); }
function two() { hits += 10; console.log("two " + hits); }
const first = setTimeout(one, 20);
const second = setTimeout(two, 40);
let third = setTimeout(one, 60);
if (a === 0) clearTimeout(first);
if (a === 1) clearTimeout(second);
if (a === 2) { clearTimeout(third); clearTimeout(third); }
if (b > 0) { clearTimeout(first); third = setTimeout(two, 80); }
console.log("started");
"""),
    "cancel-inside": (SMALL, HEAD + """let frame = 0;
function never() { console.log("never"); }
function other() { console.log("other " + frame); }
let pending = setTimeout(never, 200);
let old = setTimeout(other, 0);
function tick() {
  frame++;
  clearTimeout(old);
  if (frame > a) clearTimeout(pending);
  if (frame < 4) setTimeout(tick, 20);
  else { clearTimeout(pending); setTimeout(other, 0); }
}
setTimeout(tick, 0);
console.log("started");
"""),
    "restart": (SMALL, HEAD + """let frame = 0;
let pending = setTimeout(done, 120);
function done() { console.log("done " + frame); }
function tick() {
  frame++;
  clearTimeout(pending);
  pending = setTimeout(done, 120);
  if (frame < 4) setTimeout(tick, 20);
}
setTimeout(tick, 0);
console.log(a);
"""),
    # Several timers wait together.
    "loop": (SMALL, HEAD + """let n = 0;
function show() { n++; console.log(n + ":" + n * a); }
for (let i = 0; i < 5; i++) setTimeout(show, i * 20);
for (let i = 0; i < 3; i++) { for (let j = 0; j < 2; j++) { setTimeout(show, 40); } }
console.log("started");
"""),
    "tree": (SMALL, HEAD + """let n = 0;
let total = 0;
function grow() {
  n++;
  total += n * a;
  if (n < 6) { setTimeout(grow, 0); setTimeout(grow, 0); }
  console.log(n + ":" + total);
}
setTimeout(grow, 0);
"""),
    "pair": (SMALL, HEAD + """let n = 0;
function ping() { n++; console.log("ping " + n); if (n < 7) setTimeout(pong, 1); }
function pong() { n++; console.log("pong " + n * a); if (n < 7) setTimeout(ping, 1); }
setTimeout(ping, 1);
"""),
    # A direct call runs at once. Helpers keep their own names and values.
    "direct": (SMALL, HEAD + """let n = 0;
let sum = 0;
function add(x) { sum += x; }
function plan() { setTimeout(tick, 0); }
function tick() {
  n++;
  const before = sum;
  let twice = a * 2;
  twice += before;
  add(n);
  if (before < 3) { const before = "inner "; console.log(before + twice); }
  for (let i = 0; i < 2; i++) { sum += 1; }
  if (n < 5) plan();
  console.log(before + ":" + twice + ":" + sum);
}
tick();
console.log("started");
"""),
    # A long chain keeps no memory and no work from the earlier callbacks.
    "long": ([("1",), ("0.5",)], chain("""frame++;
  let part = frame % 7;
  part += a;
  if (frame < 3000) setTimeout(tick, 0);
  else console.log(part + ":" + position);""")),
    "early-value": (SMALL, HEAD + """let n = 0;
function tick() {
  n++;
  if (a > 1) { console.log("big " + n); return 1; }
  if (n < 3) setTimeout(tick, 0);
  console.log("small " + n);
  return 2;
}
setTimeout(tick, 0);
"""),
}

INFER = "[infer]: cannot prove how often this timer starts; compare a module counter with a fixed limit"
CALL = "[unsupported]: function call"
REFUSED = {
    "endless": (INFER, chain("frame++; setTimeout(tick, 0);")),
    "open-limit": (INFER, HEAD + "const end = Number(process.argv[3]);\n" + CHAIN[len(HEAD):].replace(
        "BODY", "frame++; if (frame < end) setTimeout(tick, 0);")),
    "larger-limit": (INFER, HEAD + "const end = Math.max(b, 10);\n" + CHAIN[len(HEAD):].replace(
        "BODY", "frame++; if (frame < end) setTimeout(tick, 0);")),
    # A failed comparison with NaN must not count as a proof.
    "nan-limit": (INFER, HEAD + "const end = Math.min(b, 10);\n" + CHAIN[len(HEAD):].replace(
        "BODY", 'frame++; if (frame >= end) console.log(frame); else setTimeout(tick, 0);')),
    "no-step": (INFER, chain("if (frame < 3) setTimeout(tick, 0);")),
    "rare-step": (INFER, chain("if (a > 1) { frame++; } if (frame < 3) setTimeout(tick, 0);")),
    "wrong-way": (INFER, chain("frame -= 1; if (frame < 3) setTimeout(tick, 0);")),
    "two-ways": (INFER, chain("frame++; if (frame < 3) setTimeout(tick, 0); else frame = 0;")),
    "input-step": (INFER, chain("frame++; frame += a; if (frame < 3) setTimeout(tick, 0);")),
    # The step is not certain after this return.
    "return-between": (INFER, chain("if (frame < 3) { setTimeout(tick, 0); if (a > 1) return 1; } frame++; return 2;")),
    "inside-loop": (INFER, chain("frame++; for (let i = 0; i < 2; i++) { if (frame < 3) setTimeout(tick, 0); }")),
    "shadow": (INFER, chain("{ let frame = 0; frame++; if (frame < 3) setTimeout(tick, 0); }")),
    # The first call comes before the clamp of its limit.
    "early-clamp": (INFER, HEAD + """let end = b;
let frame = 0;
function tick() { frame++; if (frame < end) setTimeout(tick, 0); }
tick();
if (!(end < 9)) end = 9;
console.log("started");
"""),
    "equality": (INFER, chain("frame++; if (frame !== 3) setTimeout(tick, 0);")),
    "other-arm": (INFER, chain("frame++; if (frame < 3) console.log(frame); else setTimeout(tick, 0);")),
    "either": (INFER, chain("frame++; if (frame < 3 || a > 1) setTimeout(tick, 0);")),
    "local": (INFER, chain("let count = 0; count++; if (count < 3) setTimeout(tick, 0);")),
    "fraction": (INFER, chain("frame += 0.5; if (frame < 3) setTimeout(tick, 0);")),
    "large": (INFER, chain("frame++; if (frame < 1e300) setTimeout(tick, 0);")),
    "cycle": (INFER, HEAD + """let n = 0;
function ping() { n++; if (n < 7) console.log(n); setTimeout(pong, 1); }
function pong() { console.log("pong"); setTimeout(ping, 1); }
setTimeout(ping, 1);
"""),
    "arguments": (CALL, chain("frame++; if (frame < 3) setTimeout(tick, 0, 5);")),
    "parameter": (CALL, HEAD + 'function show(x) { console.log(x); }\nsetTimeout(show, 0);\nconsole.log(a);\n'),
    "text": (CALL, HEAD + 'setTimeout("1", 0);\nconsole.log(a);\n'),
    "handle": (CALL, HEAD + 'function show() { console.log(a); }\nconst id = setTimeout(show, 0);\nclearTimeout(a);\n'),
    "queue": ("[capacity]: timerQueue capacity exceeded (65536)",
              HEAD + 'function show() { console.log(a); }\nfor (let i = 0; i < 60000; i++) { setTimeout(show, 0); setTimeout(show, 0); }\n'),
    # The name of an unknown function, not an earlier read that compiles.
    "unknown": (CALL, HEAD + "let n = a;\nn += b;\nconsole.log(n);\nsetInterval(1);\n"),
}


def place(source, text):
    """The last call of this text, as a line and a column."""
    at = source.rindex(text)
    return source.count("\n", 0, at) + 1, at - source.rfind("\n", 0, at)


def build(name, source):
    path = folder / f"{name}.mjs"
    path.write_text(source)
    package, binary = path.with_suffix(".osnc"), folder / name
    subprocess.run([COMPILER, path, package], check=True, env={"PATH": ""})
    subprocess.run([OSNOVA, "build", "--forbid-busy", "-o", binary, package], check=True)
    return path, package, binary


def accepted(name):
    inputs, source = PROGRAMS[name]
    path, package, binary = build(name, source)

    def run(values):
        want = subprocess.run(["node", path, *values], capture_output=True, text=True, timeout=20)
        got = subprocess.run([binary.resolve(), *values], capture_output=True, text=True, timeout=20, env={})
        assert want.returncode == 0, want.stderr
        assert (got.returncode, got.stdout, got.stderr) == (0, want.stdout, ""), (name, values, want.stdout, got)

    for values in inputs:
        run(values)
    said = f"ok {name}: {len(inputs)} inputs"
    if name == "fixture":
        # A program with input also reads its arguments through these calls.
        text = subprocess.run([OSNOVA, "trust", package], check=True, capture_output=True, text=True).stdout
        calls, = (line.split(":")[1] for line in text.splitlines() if "asks the system only for" in line)
        assert set(calls.replace(" ", "").split(",")) == {"write", "read", "close", "open", "new_poll", "wait"}, calls
    return said


def refused(name):
    message, source = REFUSED[name]
    path = folder / f"{name}.mjs"
    path.write_text(source)
    package = path.with_suffix(".osnc")
    got = subprocess.run([COMPILER, path, package], capture_output=True, text=True, env={"PATH": ""})
    first = source.index("\n}\n") if "function tick() {\n" in source else len(source)
    calls = {"unknown": "setInterval", "handle": "clearTimeout", "queue": "setTimeout(show, 0); setTimeout"}
    line, column = place(source[:first], calls.get(name, "setTimeout"))
    if name == "cycle":
        line, column = place(source[:source.index("function pong")], "setTimeout")
    said = got.stdout + got.stderr
    assert got.returncode == 1 and not package.exists(), (name, got)
    assert message in said and f":{line}:{column}" in said, (name, (line, column), said)
    return f"ok {name}: refused"


def main():
    chosen = sys.argv[1:] or [*PROGRAMS, *REFUSED]
    # Few workers, so that the real time of Node stays true to its timers.
    with ThreadPoolExecutor(4) as pool:
        jobs = {name: pool.submit(accepted if name in PROGRAMS else refused, name) for name in chosen}
    failed = [name for name, job in jobs.items() if job.exception()]
    for name, job in jobs.items():
        print(f"FAILED {name}: {job.exception()}" if name in failed else job.result())
    runs = sum(len(PROGRAMS[name][0]) for name in chosen if name in PROGRAMS and name not in failed)
    print(f"{runs} runs matched Node, {len(failed)} programs failed")
    return 1 if failed else 0


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    status = main()
sys.exit(status)
