"""Run the programs that reach a changed runtime function with two compilers.

usage: python3 tests/runtime_behavior.py OLD NEW COMPARISON [--report FILE] [--jobs N] [--timeout SECONDS]

COMPARISON is the report that tests/package_compare.py wrote for OLD, NEW
and the folders tests and examples. Keep its .sha256.json file beside it. That tool proves that the program code
of both packages is equal. This one runs the packages, because an equal
program can still get a wrong result from a changed runtime.

The rows with an entry in the column "changed helpers" select the programs.
A path in COMPARISON only names a source of this tree. This tool never opens
it and runs nothing that is not in tests or examples here.

1. Every selected program is translated by both compilers and built by Osnova.
   Output, errors and exit status of both executables must be identical for
   every input, and identical to Node and to the `// stdout:` lines.
2. A refusal counts as expected only if the header of the source asks for it
   and both diagnostics are identical. It is never counted as a success.
3. The operations of the changed helpers run on boundary values, also
   against Node.

Exit status: 0 no difference, 1 a difference, 2 something has no verdict.
OSNOVA selects the binary, OSNOVA_RELEASE its folder. This needs Node and
prlimit. A program starts only if `osnova trust` shows that it asks for
no more than the argument reader. It runs in an empty folder, with limits.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import contextlib
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import conformance
import long_sources
import measurements

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("tests", "examples")
HEADER = ["source", "verdict", "kind", "smaller package", "code lines", "functions", "helpers", "changed helpers", "notes"]
PROVEN = {"identical", "same", "renumbered"}
SIDES = ("old", "new")
# The argument reader opens /proc/self/cmdline, and no JavaScript can name another
# file. A program may ask for at most what the program READER asks for, and that
# must stay within these calls and rights.
READER = "console.log(process.argv[2]);\n"
CALLS = {"write", "read", "close", "open"}
RIGHTS = {"Disk", "HostIO", "HostWait"}
OUTPUT = 1 << 20
MEMORY = 1 << 30
BLOCK = 64


class Refused(Exception):
    """There is no basis for a verdict."""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# The selection

def catalogue(root):
    """The sources that this tool may run, by their path in the tree, as tests/package_compare.py finds them."""
    found = {}
    for folder in FOLDERS:
        for path in sorted((root / folder).rglob("*")):
            if path.suffix in (".js", ".mjs") and path.is_file() and not {"target", ".osnova"} & set(path.relative_to(root).parts):
                if path.resolve() != path:
                    raise Refused(f"{path} is a link")
                found[path.relative_to(root).as_posix()] = path
    return found


def select(comparison, root=ROOT, *, data=None, hashes=None):
    """Return the selected rows, each with a source of this tree."""
    try:
        lines = (comparison.read_bytes() if data is None else data).decode("utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise Refused(f"cannot read the comparison: {error}") from None
    if not lines or lines[0].split("\t") != HEADER:
        raise Refused(f"{comparison} is not a report of tests/package_compare.py")
    if hashes is not None and len(hashes) != len(lines) - 1:
        raise Refused("wrong number of source hashes")
    known = catalogue(root)
    rows, bases, seen = [], set(), set()
    for number, line in enumerate(lines[1:], 2):
        cells = line.split("\t")
        if len(cells) != len(HEADER):
            raise Refused(f"{comparison}:{number}: {len(cells)} columns instead of {len(HEADER)}")
        row = dict(zip(HEADER, cells))
        names = [name for name in known if row["source"].endswith("/" + name)]
        if len(names) != 1:
            raise Refused(f"{comparison}:{number}: {row['source']!r} is not one source of {root}")
        name, = names
        if name in seen:
            raise Refused(f"{comparison}:{number}: {name} appears twice")
        seen.add(name)
        if hashes is not None and digest(known[name]) != hashes[number - 2]:
            raise Refused(f"{name} changed since the comparison")
        bases.add(row["source"].removesuffix("/" + name))
        if row["verdict"] not in PROVEN:
            raise Refused(f"{comparison}:{number}: {name} is {row['verdict']}, so its program code is not proven equal")
        helpers = [helper for helper in row["changed helpers"].split(",") if helper]
        if helpers and (row["kind"] != "runtime" or not row["smaller package"].isdigit()
                        or not all(re.fullmatch(r"\w+", helper) for helper in helpers)):
            raise Refused(f"{comparison}:{number}: {name} has an inconsistent row")
        if helpers:
            rows.append({"name": name, "source": known[name], "helpers": helpers, "size": int(row["smaller package"])})
    if len(bases) != 1:
        raise Refused(f"the paths of the comparison belong to {len(bases)} trees")
    if seen != set(known):
        raise Refused(f"the comparison does not cover {', '.join(sorted(set(known) - seen)[:5])}")
    if not rows:
        raise Refused("the comparison names no program with a changed helper")
    return rows, len(lines) - 1


def measured():
    """The inputs that other tests already have for programs without a header."""
    found = {ROOT / measurements.SOURCE: (
        [*measurements.KNOWN, *measurements.EDGES, *measurements.generated(160)],
        {args: text.encode() for args, text in measurements.KNOWN.items()})}

    def collect(main, out, inputs=((),)):
        found[main] = list(inputs), {}
        return len(inputs)

    # examples() gives each program and its inputs to matches(). Take them without a build.
    kept = long_sources.sizes, long_sources.matches
    long_sources.sizes = lambda main: {"linked bytes": 4097, "node bytes": 0}
    long_sources.matches = collect
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            long_sources.examples(Path("unused"))
    finally:
        long_sources.sizes, long_sources.matches = kept
    return found


def describe(source, others):
    """Return the expectation, the inputs and the known output of each input."""
    lines = source.read_text().splitlines()
    expect = next((s[11:] for s in lines if s.startswith("// expect: ")), None)
    if expect is None:
        inputs, known = others.get(source, ([], {}))
        return {"expect": "run", "marked": [], "inputs": inputs, "known": known, "lines": lines}
    marked = [i for i, s in enumerate(lines, 1) if s.rstrip().endswith("//!")]
    args = next((tuple(s[8:].split()) for s in lines if s.startswith("// args:")), ())
    want = "".join(s[11:] + "\n" for s in lines if s.startswith("// stdout: ")).encode()
    return {"expect": expect, "marked": marked, "lines": lines,
            "inputs": [args] if expect == "run" else [], "known": {args: want} if expect == "run" else {}}


# Processes

def diagnostic(error):
    """Return code, source, line and message of the first error, as tests/conformance.py reads them."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", error)
    found = re.search(r"error\[([^]]+)\]:? ?([^\n]*)\n\s*--> (.+?):(\d+):\d+", text)
    return found and (found[1], found[3], int(found[4]), found[2])


class Bench:
    """Two compilers, Osnova and Node, and a folder for all results."""

    def __init__(self, old, new, work, jobs=4, timeout=20):
        self.compilers = dict(zip(SIDES, (Path(old).resolve(), Path(new).resolve())))
        release = os.environ.get("OSNOVA_RELEASE")
        names = {"osnova": os.environ.get("OSNOVA") or (f"{release}/osnova" if release else "osnova"),
                 "node": "node", "prlimit": "prlimit"}
        self.tools = {}
        for name, value in names.items():
            path = shutil.which(value)
            if not path:
                raise Refused(f"{value} does not exist")
            self.tools[name] = str(Path(path).absolute())
        for path in self.compilers.values():
            if not path.is_file():
                raise Refused(f"{path} does not exist")
        if self.compilers["old"] == self.compilers["new"]:
            raise Refused("both compilers are the same file")
        self.work, self.jobs, self.timeout = Path(work).resolve(), jobs, timeout
        self.empty = self.work / "empty"
        for folder in (self.empty, *(self.work / side for side in SIDES)):
            folder.mkdir()
        self.allowed = dict.fromkeys(SIDES, (CALLS, RIGHTS))
        source = self.work / "reader.mjs"
        source.write_text(READER)
        for side in SIDES:
            built = self.build(side, source, "reader")
            if built["stage"] != "run":
                raise Refused(f"{side}: the argument reader gives no safe program: {built['stage']} {built['error']}")
            self.allowed[side] = built["asks"]

    def process(self, command, cwd, env=None, memory=None, timeout=None):
        """Return status, standard output and errors. A status below 0 is a signal."""
        limits = [self.tools["prlimit"], f"--cpu={math.ceil(timeout or self.timeout)}", "--core=0", f"--fsize={OUTPUT}"]
        if memory:
            limits.append(f"--as={memory}")
        with tempfile.TemporaryFile(dir=self.work) as out, tempfile.TemporaryFile(dir=self.work) as err:
            try:
                status = subprocess.run([*limits, *map(str, command)], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=err, timeout=timeout or self.timeout).returncode
            except subprocess.TimeoutExpired:
                status = "timeout"
            out.seek(0)
            err.seek(0)
            return status, out.read(), err.read()

    def native(self, program, args):
        return self.process([program, *args], self.empty, {"PATH": ""}, MEMORY)

    def node(self, source, args):
        # The program may read the sources of this tree and nothing else.
        allowed = [f"--allow-fs-read={ROOT / folder}/*" for folder in FOLDERS]
        return self.process([self.tools["node"], "--permission", *allowed, source, *args], self.empty,
                            {"PATH": "", "NODE_OPTIONS": ""})

    def batch(self, name, source, rows):
        """Run one text of this file in Node for many rows of arguments.

        Node writes half of a surrogate pair as U+FFFD, as toWellFormed does.
        """
        body = f"""
        const rows = {json.dumps(rows)}, log = console.log, all = [];
        for (const row of rows) {{
          const process = {{ argv: ["", "", ...row] }}, lines = [];
          console.log = x => lines.push(Object.is(x, -0) ? "-0" : String(x).toWellFormed());
          {{ {source} }}
          all.push(lines);
        }}
        log(JSON.stringify(all));
        """
        path = self.work / f"{name}-node.mjs"
        path.write_text(body)
        try:
            done = subprocess.run([self.tools["node"], "--permission", f"--allow-fs-read={path}", path],
                                  capture_output=True, text=True, timeout=self.timeout * 3, env={"PATH": "", "NODE_OPTIONS": ""})
        except subprocess.TimeoutExpired:
            raise Refused("Node does not finish a boundary program") from None
        if done.returncode:
            raise Refused(f"Node does not run a boundary program: {done.stderr}")
        return json.loads(done.stdout)

    def build(self, side, source, name):
        """Return the stage that stopped, the diagnostic, the size and the program."""
        folder = self.work / side
        package, program = folder / f"{name}.osnc", folder / name
        if len(os.fsencode(package)) > 256:
            raise Refused(f"the compiler reads at most 256 bytes of a path: {package}")
        status, out, err = self.process([self.compilers[side], source.name, package], source.parent, {"PATH": ""})
        if status or not package.is_file() or out or err:
            stage = "osnovajs" if status == 1 and not package.exists() and diagnostic(err.decode(errors="replace")) else "invalid"
            return {"stage": stage, "status": status, "error": err.decode(errors="replace"), "size": 0}
        result = {"size": package.stat().st_size, "package": package, "program": program, "status": 0, "error": ""}
        command = [self.tools["osnova"], "build", "--forbid-busy", "-o", program.name, package.name]
        status, _, err = self.process(command, folder, timeout=60)
        error = err.decode(errors="replace")
        if status or not program.is_file():
            stage = "osnova" if status == 1 and not program.exists() and diagnostic(error) else "invalid"
            return {**result, "stage": stage, "status": status, "error": error}
        # A program with any other call of the system never starts.
        status, out, err = self.process([self.tools["osnova"], "trust", "--json", package.name], folder, timeout=60)
        try:
            cert, = json.loads(out)
            outside, rights = set(cert["outside"]), set(cert["rights"])
        except (ValueError, KeyError, TypeError):
            return {**result, "stage": "invalid", "error": f"osnova trust gives no certificate: {err.decode(errors='replace')}"}
        calls, allowed = self.allowed[side]
        if status or not outside <= calls or not rights <= allowed:
            return {**result, "stage": "unsafe", "error": "not started: it asks for more than the argument reader: "
                    f"calls {sorted(outside - calls)}, rights {sorted(rights - allowed)}"}
        return {**result, "stage": "run", "asks": (outside, rights)}


# The selected programs

def show(outcome):
    status, out, err = outcome
    return f"status {status}, output {out[:160]!r}, errors {err[:160]!r}"


def judge_refusal(case, builds):
    """Judge a program that at least one side did not build."""
    stages = [builds[side]["stage"] for side in SIDES]
    texts = [builds[side]["error"] for side in SIDES]
    for side in SIDES:
        if builds[side]["stage"] in ("invalid", "unsafe"):
            case["notes"].append(f"{side}: {builds[side]['stage']}, status {builds[side]['status']}: {texts[SIDES.index(side)].strip()}")
    if stages[0] != stages[1] or texts[0] != texts[1]:
        case["notes"] += [f"{side}: {builds[side]['stage']}: {text.strip()}" for side, text in zip(SIDES, texts)]
        return "different"
    if stages[0] in ("invalid", "unsafe"):
        return "unclear"
    case["refusal"] = texts[0].strip()
    code, source, line, _ = diagnostic(texts[0])
    kind, *reject = case["expect"].split()
    place = f"{stages[0]} {code} at {source}:{line}"
    if kind != "reject":
        case["notes"].append(f"both sides refuse a program that must run: {place}")
        return "unclear"
    owner, expected = reject
    if owner not in (stages[0], "either") or expected not in (code, "-") or source != case["source"].name or line not in case["marked"]:
        case["notes"].append(f"{place}, but the header expects {case['expect']} at line {case['marked']}")
        return "different"
    return "refused"


def judge_runs(case, runs):
    """Judge all runs of one program. Each one is (args, old, new, Node)."""
    verdicts = set()
    for args, old, new, node in runs:
        known = case["known"].get(args)
        notes = []
        if old != new:
            notes.append(("different", f"old {show(old)}; new {show(new)}"))
        elif not isinstance(old[0], int) or old[0] < 0:
            notes.append(("unclear", f"both sides end with {show(old)}"))
        if not isinstance(node[0], int) or node[0] < 0:
            notes.append(("unclear", f"Node ends with {show(node)}"))
        elif node != new:
            notes.append(("different", f"Node {show(node)}; new {show(new)}"))
        if known is not None and (new[0], new[1]) != (0, known):
            notes.append(("different", f"the reference is {known!r}; new {show(new)}"))
        verdicts.update(verdict for verdict, _ in notes)
        case["notes"] += [f"{list(args)}: {note}" for _, note in notes]
    case["runs"] = len(runs)
    case["references"] = sum(args in case["known"] for args, *_ in runs)
    return "different" if "different" in verdicts else "unclear" if verdicts else "passed"


def hidden(bench, number, case):
    """The package must not depend on the expected output in the comments."""
    if not any(s.startswith(("// args:", "// stdout:")) for s in case["lines"]):
        return None
    folder = bench.work / f"blank{number}"
    folder.mkdir()
    source = folder / case["source"].name
    source.write_text("\n".join("" if s.startswith(("// args:", "// stdout:")) else s for s in case["lines"]) + "\n")
    for side in SIDES:
        package = folder / f"{side}.osnc"
        bench.process([bench.compilers[side], source.name, package], folder, {"PATH": ""})
        if not package.is_file() or package.read_bytes() != (bench.work / side / f"{number}.osnc").read_bytes():
            return f"{side}: the package changes without the lines // args: and // stdout:"
    return None


def run_cases(bench, rows):
    others = measured()
    cases = [{**row, **describe(row["source"], others), "notes": [], "runs": 0, "references": 0} for row in rows]
    with ThreadPoolExecutor(bench.jobs) as pool:
        built = list(pool.map(lambda job: {side: bench.build(side, job[1]["source"], str(job[0])) for side in SIDES}, enumerate(cases)))
        blank = list(pool.map(lambda job: hidden(bench, *job) if all(built[job[0]][side]["size"] for side in SIDES) else None, enumerate(cases)))
        jobs = []
        for number, (case, builds) in enumerate(zip(cases, built)):
            case["sizes"] = [builds[side]["size"] for side in SIDES]
            if case["expect"] == "run" and all(builds[side]["stage"] == "run" for side in SIDES):
                jobs += [(number, args) for args in dict.fromkeys(map(tuple, case["inputs"]))]

        def one(job):
            number, args = job
            return (args, *(bench.native(built[number][side]["program"], args) for side in SIDES), bench.node(cases[number]["source"], args))

        runs = {}
        for (number, _), run in zip(jobs, pool.map(one, jobs)):
            runs.setdefault(number, []).append(run)
    for number, (case, builds) in enumerate(zip(cases, built)):
        if not all(builds[side]["stage"] == "run" for side in SIDES):
            verdict = judge_refusal(case, builds)
        elif case["expect"].startswith("reject"):
            verdict = "different"
            case["notes"].append(f"both sides build it, but the header expects {case['expect']}")
        elif case["expect"] != "run":
            verdict = "unclear"
            case["notes"].append(f"built but not run: the header says {case['expect']}")
        elif number not in runs:
            verdict = "unclear"
            case["notes"].append("no test has inputs for this program")
        else:
            verdict = judge_runs(case, runs[number])
        # These show that the comparison belongs to other compilers or sources.
        stale = []
        if blank[number]:
            stale.append(blank[number])
        if all(case["sizes"]) and min(case["sizes"]) != case["size"]:
            stale.append(f"the smaller package has {min(case['sizes'])} bytes, but the comparison says {case['size']}")
        if all(case["sizes"]) and builds["old"]["package"].read_bytes() == builds["new"]["package"].read_bytes():
            stale.append("both packages are identical, but the comparison names a changed helper")
        case["notes"] += stale
        case["verdict"] = "unclear" if stale and verdict != "different" else verdict
    return cases


# The boundary values

def number(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def text(x):
    """Return a decimal text that JavaScript reads back as the same value."""
    return "NaN" if x != x else repr(x).replace("inf", "Infinity")


def around(x, count=2):
    """Return x and its nearest binary64 neighbours on both sides."""
    result, low, high = [x], x, x
    for _ in range(count):
        low, high = math.nextafter(low, -math.inf), math.nextafter(high, math.inf)
        result += [low, high]
    return result


def steps(a, b):
    """The count of binary64 steps between two texts, or None if one is not finite."""
    try:
        values = [float(a), float(b)]
    except ValueError:
        return None
    if not all(map(math.isfinite, values)):
        return None
    places = [struct.unpack("<q", struct.pack("<d", abs(x)))[0] * (-1 if math.copysign(1, x) < 0 else 1) for x in values]
    return abs(places[0] - places[1])


def arguments():
    """Values where runtime/math.osn and src/numbers/expm1.osn take another path."""
    ln2 = math.log(2)
    values = [0.0, -0.0, math.nan, math.inf, -math.inf]
    edges = [5e-324, 2.2250738585072014e-308, 1.7976931348623157e308, 0.5, 1.0, 2.0, 8.0, 10.0, 1000.0,
             # Overflow and underflow of Math.exp.
             709.782712893384, 745.1332191019411, 708.3964185322641, 744.4400719213812,
             # The intervals of Math.atan and Math.log1p, and the integer operations.
             0.4375, 0.6875, 1.1875, 2.4375, 0.292893648147583, 0.4142136573791504, 2.0 ** -29,
             2.0 ** 31, 2.0 ** 32, 2.0 ** 52, 2.0 ** 53, 2.0 ** 84]
    # The high words in js_exp, expm1 and ln2_count: x itself, no reduction, one ln(2), and -1.
    edges += [number(word << 32) for word in (0x3c900000, 0x3e300000, 0x3fd62e43, 0x3ff0a2b2, 0x4043687a, 0x40862e42)]
    values += [s * v for x in edges for v in around(x) for s in (1, -1)]
    # ln2_count changes near each odd half of ln(2). expm1 has other sums from 2, 20, 57 and 1024,
    # and js_exp has another scale below -1021 and at 1024.
    for k in (*range(1, 9), 19, 20, 21, 55, 56, 57, 58, 1020, 1021, 1022, 1023, 1024, 1073, 1074, 1075):
        for half in (k - 0.5, k):
            values += [s * x for s in (1, -1) for x in around(half * ln2, 1)]
    return list(dict.fromkeys(map(text, values)))


def unary(names):
    return "const x = Number(process.argv[2]);\n" + "".join(
        f"console.log(Math.{name}(x));\nconsole.log(1 / Math.{name}(x));\n" for name in names)


def series(name):
    return (f"const start = Number(process.argv[2]);\nconst step = Number(process.argv[3]);\n"
            f"for (let i = 0; i < {BLOCK}; i++) {{\n  console.log(Math.{name}(start + i * step));\n}}\n")


def boundaries():
    """Return (name, helpers, text, rows, labels) of each boundary program.

    js_unary computes every operation of the first two programs. The other
    changed helpers turn a number into a position. A label names one line
    of the output. The results of EXACT must be those of Node. The other
    operations may round in another way, but then both sides do the same.
    """
    values = arguments()
    rows = [[x] for x in values]
    rng = random.Random(29)
    ranges = {"exp": [(-746, 710, 20), (-2, 2, 20), (-745.2, -708, 5), (709, 709.79, 5)],
              "expm1": [(-40, 40, 20), (-2, 2, 20), (0, 710, 5), (-1e-7, 1e-7, 5)]}
    blocks = {name: [[text(rng.uniform(low, high)), text(rng.uniform(0, (high - low) / BLOCK))]
                     for low, high, count in parts for _ in range(count)] for name, parts in ranges.items()}
    literal = ["0 / 0" if x == "NaN" else x for x in values[::5]]
    found = []

    def pair(names):
        return [f"{prefix}{name}" for name in names for prefix in ("", "1 / ")]

    known = ["exp", "log1p", "atan", "fround", "cbrt", "log", "log2", "log10", "asin", "acos"]
    found.append(("the operations of js_unary", ["js_math"], unary(known) + "console.log(Math.clz32(x));\nconsole.log(~x);\n",
                  rows, [*pair(known), "clz32", "~"]))
    found.append(("Math.expm1", ["js_math"], unary(["expm1"]), rows, pair(["expm1"])))
    for name in ranges:
        found.append((f"Math.{name} in steps", ["js_math"], series(name), blocks[name], [name] * BLOCK))
        for start in range(0, len(literal), 32):
            part = literal[start:start + 32]
            source = "const x = Number(process.argv[2]);\n" + "".join(f"console.log(Math.{name}({x}));\n" for x in part)
            found.append((f"Math.{name} of constants {start // 32 + 1}", ["js_math"], source + f"console.log(Math.{name}(x));\n",
                          [["0.5"]], [f"{name}"] * (len(part) + 1)))
    # The compiler computes this program itself, with the same source file as the runtime.
    found.append(("Math.expm1 in the compiler", ["js_math"], f"const all = [{', '.join(literal[:48])}].map(x => Math.expm1(x));\n"
                  "for (const y of all) {\n  console.log(y);\n  console.log(1 / y);\n}\n", [[]], ["expm1", "1 / expm1"] * len(literal[:48])))
    places = [[s, p] for s in ("abcdef", "aю🙂z", "")
              for p in ("0", "-0", "-1", "1", "1.5", "-0.5", "-1.5", "3", "5", "5.999999999999999", "6", "7", "0.9999999999999999",
                        "4503599627370495.5", "4503599627370496", "9007199254740991", "1e21", "-1e21", "5e-324", "NaN", "Infinity", "-Infinity")]
    found.append(("positions in a text", ["js_integer", "js_char_code", "js_slice"],
                  "const s = process.argv[2];\nconst p = Number(process.argv[3]);\nconsole.log(Number.isInteger(p));\n"
                  "console.log(s.charCodeAt(p));\nconsole.log(s.slice(p, 4));\nconsole.log(s.slice(-3, p));\n",
                  places, ["isInteger", "charCodeAt", "slice from", "slice to"]))
    return found


EXACT = {"exp", "expm1", "log1p", "atan", "fround", "clz32", "~", "isInteger", "charCodeAt", "slice from", "slice to"}
ROUNDING = 4


def run_boundary(bench, pool, index, program):
    name, helpers, source, rows, labels = program
    result = {"name": name, "helpers": helpers, "notes": [], "agree": 0, "equal": Counter(), "rounding": Counter(), "apart": 0, "lines": 0}
    path = bench.work / f"b{index}.mjs"
    path.write_text(source)
    builds = {side: bench.build(side, path, f"b{index}") for side in SIDES}
    stages = [builds[side]["stage"] for side in SIDES]
    sides = [side for side in SIDES if builds[side]["stage"] == "run"]
    # An operation that only the new compiler knows has no old result.
    if stages[1] != "run" or stages[0] not in ("run", "osnovajs"):
        result["notes"] += [f"{side}: {builds[side]['stage']}: {builds[side]['error'].strip()}" for side in SIDES]
        result["verdict"] = "different" if stages[0] != stages[1] else "unclear"
        return result
    if sides == ["new"]:
        result["refusal"] = builds["old"]["error"].strip()
    got = {side: list(pool.map(lambda row: bench.native(builds[side]["program"], row), rows)) for side in sides}
    want = bench.batch(f"b{index}", source, rows)
    verdicts = set()

    def note(verdict, message):
        verdicts.add(verdict)
        if len(result["notes"]) < 5:
            result["notes"].append(message)

    for number, row in enumerate(rows):
        runs = [got[side][number] for side in sides]
        new = runs[-1]
        if runs[0] != new:
            note("different", f"{row}: old {show(runs[0])}; new {show(new)}")
        try:
            lines = new[1].decode().split("\n")
        except UnicodeDecodeError:
            lines = []
        if new[0] != 0 or new[2] or lines[-1:] != [""] or len(lines) != len(labels) + 1 or len(want[number]) != len(labels):
            note("different" if isinstance(new[0], int) and new[0] >= 0 else "unclear", f"{row}: Node {want[number][:5]}; new {show(new)}")
            continue
        for label, mine, node in zip(labels, lines, want[number]):
            result["lines"] += 1
            operation = label.removeprefix("1 / ")
            if mine == node:
                result["agree"] += 1
                result["equal"][operation] += 1
                continue
            apart = steps(mine, node)
            if operation in EXACT or len(sides) < 2 or runs[0] != new or apart is None or apart > ROUNDING:
                note("different", f"{label} of {row}: new {mine}, Node {node}")
            else:
                result["rounding"][operation] += 1
                result["apart"] = max(result["apart"], apart)
    result["rows"] = len(rows)
    result["verdict"] = "different" if "different" in verdicts else "unclear" if verdicts else "new only" if sides == ["new"] \
        else "rounding" if result["rounding"] else "passed"
    return result


def run_boundaries(bench):
    with ThreadPoolExecutor(bench.jobs) as pool:
        return [run_boundary(bench, pool, index, program) for index, program in enumerate(boundaries())]


# The report

def unreached(cases, checks):
    """Helpers that no started program calls, with the reason."""
    started = {helper for item in [*cases, *checks] if item["verdict"] in ("passed", "rounding", "new only") for helper in item["helpers"]}
    missing = {}
    for case in cases:
        for helper in case["helpers"]:
            if helper not in started:
                missing.setdefault(helper, []).append(case)
    return missing


def status(cases, checks):
    verdicts = {item["verdict"] for item in [*cases, *checks]}
    if "different" in verdicts:
        return 1
    # A helper that only refused programs call cannot run at all. Every other gap has no verdict.
    gaps = [helper for helper, users in unreached(cases, checks).items() if any(user["verdict"] != "refused" for user in users)]
    return 2 if "unclear" in verdicts or gaps or not cases or not checks else 0


def indent(message):
    return "\n".join(f"        {line}" for line in message.splitlines())


def print_results(cases, checks):
    print(f"== Selected programs: {len(cases)}")
    for number, case in enumerate(cases, 1):
        facts = f"{case['runs']} inputs, {case['references']} with a reference" if case["runs"] else "not run"
        print(f"{number:3} {case['verdict'].upper():9} {case['name']} [{','.join(case['helpers'])}] {facts}, packages {case['sizes'][0]} and {case['sizes'][1]}")
        if "refusal" in case:
            print(f"      the same diagnostic from both sides, header: {case['expect']}\n{indent(case['refusal'])}")
        for message in case["notes"][:10]:
            print(indent(message))
    print("== Boundary values")
    for check in checks:
        print(f"    {check['verdict'].upper():9} {check['name']}: {check.get('rows', 0)} inputs, {check['agree']} of {check['lines']} lines agree with Node")
        if len(check["equal"]) > 1:
            print("        equal to Node: " + ", ".join(f"{name} {count}" for name, count in check["equal"].items()))
        if check["rounding"]:
            print(f"        NOT equal to Node, but the same from both sides, at most {check['apart']} binary64 steps apart: "
                  + ", ".join(f"{name} {count}" for name, count in check["rounding"].items()))
        if "refusal" in check:
            print(f"        the old compiler refuses it, so only Node is the reference:\n{indent(check['refusal'])}")
        for message in check["notes"]:
            print(indent(message))
    print("== Changed helpers that no program runs")
    for helper, users in unreached(cases, checks).items():
        print(f"    {helper}: {', '.join(user['name'] + ' is ' + user['verdict'] for user in users)}")
    count = Counter(case["verdict"] for case in cases)
    print("== Summary")
    for verdict, meaning in (("passed", "programs with the same behaviour as before, as Node and as the references"),
                             ("refused", "expected refusals, not counted as successes"),
                             ("different", "programs with a difference"), ("unclear", "programs without a verdict")):
        print(f"{count[verdict]:6} {meaning}")
    print(f"{sum(case['runs'] for case in cases):6} inputs of programs, {sum(case['references'] for case in cases)} with a reference")
    print(f"{sum(check['agree'] for check in checks):6} boundary lines equal to Node, "
          f"{sum(sum(check['rounding'].values()) for check in checks)} with the same other rounding on both sides, "
          f"{sum(check['verdict'] in ('different', 'unclear') for check in checks)} programs of {len(checks)} failed")


def write_report(path, cases, checks):
    def clean(value):
        return " | ".join(str(value).split("\n")).replace("\t", " ")
    lines = ["part\tname\tverdict\tchanged helpers\tinputs\treferences\told package\tnew package\tdiagnostic\tnotes"]
    for part, items in (("program", cases), ("boundary", checks)):
        for item in items:
            notes = item["notes"] + ([f"same rounding on both sides: {dict(item['rounding'])}"] if item.get("rounding") else [])
            lines.append("\t".join(map(clean, [
                part, item["name"], item["verdict"], ",".join(item["helpers"]), item.get("runs", item.get("rows", 0)), item.get("references", ""),
                *item.get("sizes", ["", ""]), item.get("refusal", ""), " | ".join(notes)])))
    path.write_text("\n".join(lines) + "\n", errors="backslashreplace")


def verified_selection(old, new, comparison):
    # Verify the same bytes we parse and every input, including unselected rows.
    data = comparison.read_bytes()
    manifest = json.loads(comparison.with_name(comparison.name + ".sha256.json").read_text())
    if not isinstance(manifest, dict) or manifest.get("tsv") != hashlib.sha256(data).hexdigest():
        raise Refused("comparison TSV changed since generation")
    compilers = [digest(Path(old)), digest(Path(new))]
    if manifest.get("compilers") != compilers:
        raise Refused("comparison belongs to different compilers")
    hashes = manifest.get("sources")
    if not isinstance(hashes, list):
        raise Refused("wrong number of source hashes")
    rows, total = select(comparison, data=data, hashes=hashes)
    return rows, total, manifest


def compare(old, new, comparison, jobs=4, timeout=20):
    rows, total, manifest = verified_selection(old, new, comparison)
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or ROOT / "target", prefix="rb") as name:
        bench = Bench(old, new, name, jobs, timeout)
        before = [manifest["tsv"], *manifest["compilers"]]
        print(f"old {bench.compilers['old']} {before[1]}\nnew {bench.compilers['new']} {before[2]}")
        print(f"comparison {comparison} {before[0]}: {len(rows)} of {total} sources have a changed helper")
        for tool in ("osnova", "node"):
            version = subprocess.run([bench.tools[tool], "--version"], capture_output=True, text=True, timeout=timeout).stdout.strip()
            print(f"{tool} {bench.tools[tool]} {version or digest(Path(bench.tools[tool]))}", flush=True)
        cases = run_cases(bench, rows)
        checks = run_boundaries(bench)
        if list(bench.empty.iterdir()):
            raise Refused(f"a program wrote files: {list(bench.empty.iterdir())}")
        if verified_selection(old, new, comparison)[2] != manifest:
            raise Refused("a compiler, the comparison or a source changed during the run")
    return cases, checks


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(usage=__doc__.split("\n\n")[1].removeprefix("usage: "))
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("comparison", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=20)
    options = parser.parse_args()
    try:
        cases, checks = compare(options.old, options.new, options.comparison, options.jobs, options.timeout)
    except (Refused, OSError, ValueError) as reason:
        print(f"REFUSED: {reason}", file=sys.stderr)
        return 2
    print_results(cases, checks)
    if options.report:
        write_report(options.report, cases, checks)
    return status(cases, checks)


if __name__ == "__main__":
    sys.exit(main())
