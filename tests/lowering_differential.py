"""From the repository root, run python3 tests/lowering_differential.py.

Override OSNOVAJS and OSNOVA to test specific binaries. Each program builds
once. A failed run keeps its sources and binaries under the printed directory.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


# Passing no argument is different from passing an empty argument.
numbers = [(), ("",), ("-0",), ("0",), ("-3",), ("0.5",), ("1",), ("2",),
           ("3.5",), ("5",), ("6",), ("6.25",), ("7",), ("0x10",), ("NaN",),
           ("Infinity",), ("-Infinity",), (" 4 ",)]
pairs = [(), ("3",), ("", "2"), ("-0", "0"), ("0", "-0"), ("1", "1"),
         ("-4", "3"), ("2.5", "-1"), ("-0.5", "0.5"), ("0b11", "0o10"),
         ("NaN", "1"), ("4", "NaN"), ("-Infinity", "0"), ("1", "Infinity"),
         ("16777217", "2"), ("0.1", "4"), ("5e-324", "5"), ("6", "16777217")]
words = [("", ""), ("a", ""), ("", "a"), ("ab", "a"), ("a", "ab"),
         ("😀", "\ue000"), ("\ue000", "😀"), ("𐀀", "\ud7ff"), ("🐟", "🐠"),
         ("Ж", "Ж"), ("ß", "ss"), ("e\u0301", "é"), ("橋", "橋a"),
         ("\U0010ffff", "\uffff"), ("a" * 255 + "x", "a" * 255 + "y"),
         ("x😀", "x😀a")]
texts = [(s,) for s in ("", ":", "::", ":::", "::::", "a::b::", "::x", "😀",
                        "x😀y", "ab😀c", "😀::🐟", "Ж::ﬃ", "e\u0301", "aß橋",
                        "𐀀𐀁", "x" * 252 + "😀")]

programs = {
    "ring_buffer": (numbers, Path("tests/conformance/20-collections/ring-buffer.mjs").read_text()),
    "cyclic_samples": (numbers, """
let n = Number(process.argv[2]);
if (!(n >= 0 && n <= 10)) n = 10;
const samples = new Float32Array(3);
let pos = 1;
for (let i = 0; i < n; i++) {
    samples[pos] = i * 0.1;
    pos = (pos + 2) % 3;
}
console.log(samples[pos]);
console.log(samples.join("::"));
"""),
    "balances": (pairs, """
const debit = Number(process.argv[2]);
const fee = Number(process.argv[3]);
function account(cost) {
  let amount = 11;
  return () => (amount -= cost);
}
const first = account(debit);
const second = account(fee);
const shared = first;
console.log(shared());
second();
console.log(first());
console.log(second());
console.log(shared());
"""),
    "threshold": (numbers, """
const input = Number(process.argv[2]);
function margin(value) {
  if (value >= 5) throw new Error("limit reached");
  return 12 / (value - 2);
}
try { console.log(margin(input)); } catch (reason) { console.log(reason.message); }
console.log(input >= 5);
"""),
    "samples": (pairs, """
let count = Number(process.argv[2]);
const sample = Number(process.argv[3]);
if (!(Number.isInteger(count) && count >= 0 && count <= 6)) count = 3;
const data = new Float32Array(count);
data.fill(sample);
console.log(data.length);
console.log(data.reduce((acc, item) => acc + item, -2));
"""),
    "steps": (numbers, """
let end = Number(process.argv[2]);
if (!(end >= 0 && end <= 6)) end = 2;
const steps = [];
for (let k = 0; k < end; k++) steps.push(3 * k - 2);
let total = 1;
for (const delta of steps) total += delta;
console.log(steps.length);
console.log(total);
console.log(steps.length > 0 ? steps[steps.length - 1] : 42);
"""),
    "buckets": (numbers, """
const width = Number(process.argv[2]);
console.log([8, 2, 5, 14, 3, 0, 9].sort((a, b) => (b % width) - (a % width)).join("/"));
"""),
    "lookup": (pairs, """
const position = Number(process.argv[2]);
const value = Number(process.argv[3]);
const table = [value, 42, -7, value + 1];
console.log(Number.isInteger(position) && position >= 0 && position < table.length ? table[position] : 99);
console.log(table.reduce((sum, item) => sum + item, 1));
"""),
    "ordering": (words + [(), ("",), ("😀",)], """
const left = process.argv[2];
const right = process.argv[3];
console.log(left < right);
console.log(right <= left);
console.log(left !== right);
console.log([right, left, right, left].sort().join("/"));
"""),
    "segments": (texts, """
const label = process.argv[2];
console.log(label.length);
console.log(label.slice(0, 1));
console.log(label.slice(1, 4));
console.log(label.indexOf("::"));
console.log(label.split("::").join("+"));
console.log(label.toUpperCase());
"""),
    # The receiver is dynamic. Search patterns must be text constants.
    "units": (words, """
const key = process.argv[2];
const other = process.argv[3];
console.log(key.charCodeAt(0));
console.log(key.charCodeAt(key.length - 1));
console.log(other.charCodeAt(1));
console.log(key.indexOf("😀"));
console.log(other.indexOf("a"));
console.log(other.includes("😀"));
console.log(key.startsWith("a"));
console.log(key.endsWith("😀"));
"""),
    "precision": ([("1.125", "2"), ("1.375", "2"), ("-1.125", "2"), ("-0", "3"),
                   ("-0.25", "0"), ("0.5", "-0"), ("0.1", "20"), ("0.1", "100"),
                   ("5e-324", "100"), ("1e21", "1"), ("NaN", "3"), ("Infinity", "0"),
                   ("2", "-1"), ("2", "101"), ("2", "0.5"), ("2", "NaN"), ("2",)], """
const amount = Number(process.argv[2]);
const digits = Number(process.argv[3]);
console.log(Number.isInteger(digits) && digits >= 0 && digits <= 100 ? amount.toFixed(digits) : "invalid");
"""),
}


def run(command, folder, timeout, *, frontend=False):
    return subprocess.run(command, cwd=folder, capture_output=True, timeout=timeout,
                          env={"PATH": ""} if frontend else None)


def check(folder, name, cases, body):
    source = name + ".mjs"
    packet = name + ".osnc"
    (folder / source).write_text(body.lstrip(), encoding="utf-8")
    compiler = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
    osnova = os.environ.get("OSNOVA", "osnova")
    for stage, command, output in (
        ("frontend", [compiler, source, packet], packet),
        ("build", [osnova, "build", "--forbid-busy", "-o", name, packet], name),
    ):
        try:
            result = run(command, folder, 60, frontend=stage == "frontend")
        except (OSError, subprocess.TimeoutExpired) as error:
            print(name, stage, error)
            return None
        if result.returncode or not (folder / output).is_file():
            kind = "crash" if result.returncode < 0 or result.returncode == 101 else "rejection" if result.returncode else "missing output"
            print(name, stage, kind, result.returncode, result.stdout, result.stderr)
            return None

    passed = 0
    for args in cases:
        try:
            want = run(["node", source, *args], folder, 5)
            got = run(["./" + name, *args], folder, 5)
        except (OSError, subprocess.TimeoutExpired) as error:
            print(name, args, error)
            continue
        if want.returncode < 0:
            kind = "Node crash"
        elif want.returncode:
            kind = "Node failure"
        elif got.returncode < 0:
            kind = "native crash"
        elif got.returncode != want.returncode:
            kind = "wrong status"
        elif got.stdout != want.stdout:
            kind = "wrong stdout"
        else:
            passed += 1
            continue
        print(name, args, kind, "Node", want.returncode, want.stdout, want.stderr,
              "native", got.returncode, got.stdout, got.stderr)
    return passed


def compare(programs):
    folder = Path(tempfile.mkdtemp(prefix="lowering-", dir=os.environ.get("TMPDIR", "target")))
    passed = total = 0
    for name, (cases, body) in programs.items():
        count = check(folder, name, cases, body)
        total += len(cases)
        if count is None:
            print(f"{name}: {len(cases)} cases could not run", flush=True)
        else:
            print(f"{name}: {count}/{len(cases)} matched", flush=True)
            passed += count
    print(f"{len(programs)} programs, {passed}/{total} cases matched Node")
    if passed != total:
        raise SystemExit(f"Failures retained in {folder}")
    shutil.rmtree(folder)


if __name__ == "__main__":
    compare(programs)
