"""Check closed programs, system contracts and shared data functions.

The expected output of each program in `tests/environment` comes from
Node.js 22. Use `--node` to run the programs with Node.js again.
"""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PROGRAMS = Path("tests/environment")
# Calls of the system that each program keeps.
HOST = {"timers": "close new_poll wait write", "late": "clock close new_poll wait wall_clock write"}
# The code and line of the expected diagnostic.
REJECTED = {
    "missing_field": ("const o = { a: 1 };\nconsole.log(o.b);\n", "unsupported", 2),
    "missing_method": ("const a = [1];\na.shuffle();\n", "unsupported", 2),
    "missing_sum": ("const m = new Map();\nconsole.log(m.get(1) + 1);\n", "unsupported", 2),
    "printed_object": ("const o = { a: [1] };\nconsole.log(o);\n", "unsupported", 2),
    "late_text": ("const t = Date.now();\nconsole.log(t);\n", "unsupported", 2),
    "late_index": ("const a = [1, 2];\nconsole.log(a[Math.random()]);\n", "unsupported", 2),
    "null_read": ("const o = { a: null };\nconsole.log(o.a.b);\n", "A3", 2),
    "not_a_function": ("const o = { a: 1 };\nconsole.log(o.a());\n", "A3", 2),
    "thrown": ("const f = (x) => {\n  if (x > 1) throw new Error(\"big\");\n};\nf(1);\nf(2);\n", "A3", 2),
    "thrown_later": ("setTimeout(() => {\n  null.x;\n}, 1);\n", "A3", 2),
    "late_throw": ("const o = Math.random() < 0.5 ? { a: 1 } : null;\nconsole.log(o.a);\n", "A3", 2),
    "early_read": ("const f = () => x;\nf();\nconst x = 1;\n", "A3", 1),
    "constant": ("const x = 1;\nconst f = () => { x = 2; };\nf();\n", "A3", 2),
    "outside": ("const a = [1, 2];\nlet i = 1;\nconsole.log(a[i + 1]);\n", "A4", 3),
    "window": ("console.log(window.name);\n", "unsupported", 1),
    "guarded_by_other": ("/** @param {{id: number}[]} a\n * @param {number} i */\nexport function f(a, i) {\n"
                         "  const h = a.find((x) => x.id === i);\n  if (i > 0) return h.id;\n  return 0;\n}\n", "A3", 5),
    "other_length": ("/** @param {number[]} a\n * @param {number[]} b */\nexport function f(a, b) {\n  let s = 0;\n"
                     "  for (let i = 0; i < a.length; i++) s += b[i];\n  return s;\n}\n", "A4", 5),
}
DATA = """/**
 * @param {{id: number, name: string, on: boolean}[]} list
 * @param {number} id
 * @param {number[]} xs
 */
export function score(list, id, xs) {
  const hit = list.find((x) => x.id === id && x.on);
  if (hit === undefined) return -1;
  let best = 0;
  for (const r of list) { if (r.id > best) best = r.id; }
  for (let i = 0; i < xs.length; i++) { best += xs[i] * 2 - i; }
  return hit.id + best;
}
/** @param {{id: number, name: string}[]} list
 * @param {number} id */
export function nick(list, id) {
  const hit = list.find((x) => x.id === id);
  return hit?.name ?? "none";
}
/** @param {number[]} xs
 * @param {boolean} b */
export function place(xs, b) {
  const p = xs.find((x) => x < 0);
  if (p !== undefined) { return p; } else return b ? xs.findIndex((x, i) => x > i + 1) : -xs.length;
}
/** @param {number[]} xs */
export function fine(xs) { return xs.every((x) => x >= 1) || !xs.some((x) => x > 2) && xs.length !== 3; }
"""
ROWS = [{"id": 3, "name": "three", "on": True}, {"id": 8, "name": "eight", "on": False}, {"id": 3, "name": "again", "on": True}]
NAMES = [{"id": row["id"], "name": row["name"]} for row in ROWS]
LISTS = [[], [1, 2, 3], [-1, 5], [0, 1, 2, 9], [0.5, 7]]
CALLS = [("score", rows, n, xs) for rows in (ROWS, []) for n in (3, 8, 9) for xs in LISTS[:3]]
CALLS += [("nick", rows, n) for rows in (NAMES, []) for n in (3, 8, 9)]
CALLS += [("place", xs, on) for xs in LISTS for on in (True, False)] + [("fine", xs) for xs in LISTS]


def invoke(*command):
    return subprocess.run(command, capture_output=True, timeout=60)


def built(work, name, source):
    script, package = work / f"{name}.mjs", work / f"{name}.osnc"
    script.write_text(source)
    return script, package, invoke("target/osnovajs", script, package)


def program(work, path):
    name = path.stem
    script, package, result = built(work, name, path.read_text())
    assert not result.returncode, (name, result.stderr.decode())
    result = invoke("osnova", "build", "--forbid-busy", "-o", work / name, package)
    assert not result.returncode, (name, result.stderr.decode())
    want = path.with_suffix(".txt").read_bytes()
    # A program with late values must print the same text on every run.
    for _ in range(5 if name == "late" else 1):
        got = invoke(work / name)
        assert not got.returncode and got.stdout == want, (name, got.stdout.decode())
    certificate = json.loads(invoke("osnova", "trust", "--json", package).stdout)[0]
    assert sorted(certificate["outside"]) == HOST.get(name, "write").split(), (name, certificate["outside"])
    assert not certificate["rights"], name
    if "--node" in sys.argv:
        assert invoke("node", path).stdout == want, name


def rejected(work, name, source, code, line):
    script, package, result = built(work, name, source)
    if not result.returncode:
        result = invoke("osnova", "check", package)
    error = re.sub(r"\x1b\[[0-9;]*m", "", result.stderr.decode())
    found = re.search(r"error\[([^]]+)\][^\n]*\n\s*--> (.+?):(\d+):\d+", error)
    assert result.returncode and found, (name, error)
    assert (found[1], found[2], int(found[3])) == (code, str(script), line), (name, error)
    assert package.exists() == (code in ("A3", "A4")), name


def literal(value):
    """Write an argument in Osnova source."""
    if isinstance(value, bool) or isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, dict):
        return f"Record{3 - len(value) + 1} {{ " + ", ".join(f"{k}: {literal(v)}" for k, v in value.items()) + " }"
    return repr(float(value))


def source_form(text):
    """Turn printed Core into Osnova source, where regions are implicit.

    No function of this module performs the effect."""
    for pattern, new in [
        (r"effect TypeError \{.*?\n\}", ""), (r"struct (\w+)(\[region[^\]]*\])? :> Value", r"Value struct \1"),
        (r"\[region r1, region r2\]", ""), (r"(Record\d)\[r1, r2\]", r"\1"),
        (r"Ref\[\w+, Array\[\w+, (\w+)\]\]", r"[]\1"), (r"region \w+ \{(.*?)\n    \}\n\}", r"\1\n}"),
        (r"let (\w+) = \w+\.new\((.*?)\);", r"let mut \1 = \2;"), (r"(\w+)\.get\(\)", r"\1"),
        (r"let \w+ = (\w+)\.set\((\w+)\);", r"\1 = \2;"),
        (r"let \w+ = (for \w+ in 0\.\.\w+) with \w+ = \(\) \{", r"\1 {"),
    ]:
        text = re.sub(pattern, new, text, flags=re.S)
    return text


def data(work):
    """Print the package as Osnova source and call its functions there."""
    script, package, result = built(work, "data", DATA)
    assert not result.returncode, result.stderr.decode()
    assert not invoke("osnova", "check", package).returncode
    lines, results = [], json.loads((PROGRAMS / "data.json").read_text())
    if "--node" in sys.argv:
        calls = ", ".join(f"m.{name}(...{json.dumps(args)})" for name, *args in CALLS)
        got = invoke("node", "--input-type=module", "-e",
                     f"const m = await import({json.dumps(str(script.resolve()))}); console.log(JSON.stringify([{calls}]))")
        assert json.loads(got.stdout) == results, got.stdout
    assert len(results) == len(CALLS)
    empty = {"score": literal(ROWS[0]), "nick": literal(NAMES[0])}
    for i, ((name, *args), want) in enumerate(zip(CALLS, results)):
        for j, arg in enumerate(args):
            if isinstance(arg, list):
                first = literal(arg[0]) if arg else empty[name] if not j and name in empty else "0.0"
                lines.append(f"    let {'mut ' if arg[1:] else ''}a{i}_{j} = [{len(arg)}]{first};")
                lines += [f"    a{i}_{j}[{k}] = {literal(item)};" for k, item in enumerate(arg) if k]
            else:
                lines.append(f"    let a{i}_{j} = {literal(arg)};")
        call = f"{name}({', '.join(f'a{i}_{j}' for j in range(len(args)))})"
        test = f"equal({call}, {json.dumps(want)})" if isinstance(want, str) else f"{call} == {literal(want)}"
        lines.append(f'    print_text(if {test} {{ "1" }} else {{ "0" }});')
    source = "use std/host { HostIO, print_text }\nuse std/text { equal }\n" + source_form(invoke("osnova", "print", package).stdout.decode())
    path = work / "calls.osn"
    path.write_text(source + "\nfn main() -> unit / {HostIO} {\n" + "\n".join(lines) + "\n}\n")
    got = invoke("osnova", "run", path)
    assert got.stdout == b"1" * len(CALLS), (got.stdout, got.stderr.decode())


def main():
    with tempfile.TemporaryDirectory(dir="target") as tmp, ThreadPoolExecutor(4) as pool:
        work = Path(tmp)
        jobs = [pool.submit(program, work, path) for path in sorted(PROGRAMS.glob("*.mjs"))]
        jobs += [pool.submit(rejected, work, name, *case) for name, case in REJECTED.items()]
        jobs.append(pool.submit(data, work))
        for job in jobs:
            job.result()
    print(f"{len(list(PROGRAMS.glob('*.mjs')))} programs, {len(REJECTED)} rejections and {len(CALLS)} calls")


if __name__ == "__main__":
    main()
