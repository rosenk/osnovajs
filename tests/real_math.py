"""Compare real math functions from local Three.js and game sources with Node.

python3 tests/real_math.py --three PATH/node_modules/three --game PATH/src --out target/real-math

Override OSNOVAJS and OSNOVA to test specific binaries. The sources stay
outside the repository. This file holds only names, dependencies and the
argument adapters. Every function body is copied byte for byte. Exported
functions are also compared with the original module in Node.

Each program is built once and then runs on inputs that are not known during
translation. The results are ok, unsupported (osnovajs refuses the program),
rejected (Osnova refuses the package), difference and broken (the harness or
the extraction is wrong). Unsupported functions do not affect the exit status
unless --minimum asks for more agreeing programs. ECMAScript lets each engine
round Math.exp and similar functions, so --steps can permit a few binary64
steps. Such results still count as differences in the report.
"""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import sys

COMPILER = os.path.abspath(os.environ.get("OSNOVAJS", "target/osnovajs"))
OSNOVA = os.environ.get("OSNOVA", "osnova")
OPEN, CLOSE = "([{", ")]}"


def skip(text, i):
    """Return the index after a string, template or comment at i, or i."""
    if text.startswith("//", i):
        return text.index("\n", i)
    if text.startswith("/*", i):
        return text.index("*/", i) + 2
    quote = text[i]
    if quote not in "'\"`":
        return i
    i += 1
    while text[i] != quote:
        if text[i] == "\\":
            i += 2
        elif quote == "`" and text.startswith("${", i):
            i = match(text, i + 1)
        else:
            i += 1
    return i + 1


def match(text, i):
    """Return the index after the bracket that closes the one at i."""
    depth = 0
    while True:
        j = skip(text, i)
        if j != i:
            i = j
            continue
        depth += (text[i] in OPEN) - (text[i] in CLOSE)
        i += 1
        if depth == 0:
            return i


def declarator_end(text, i):
    while text[i] not in ",;":
        j = skip(text, i)
        i = j if j != i else match(text, i) if text[i] in OPEN else i + 1
    return i


def unique(pattern, text, what):
    found = list(re.finditer(pattern, text, re.M))
    if len(found) != 1:
        raise ValueError(f"{what}: {len(found)} declarations")
    return found[0]


def extract(text, name):
    """Return (offset, declaration) for `name` or the nested `outer>name`."""
    base, limit, nested = 0, len(text), ">" in name
    if nested:
        outer, name = name.split(">")
        start = unique(rf"^function {re.escape(outer)}\s*\(", text, outer).start()
        base, limit = start, match(text, text.index("{", match(text, text.index("(", start))))
    body = text[base:limit]
    indent = r"^\s+" if nested else "^"
    if name.startswith("Math:"):
        # A file can destructure Math more than once, so name one of the bindings.
        local = re.escape(name[5:])
        at = unique(rf"\{{[^{{}}]*: {local}\b[^{{}}]*\}}(?= = Math\b)", body, name)
        return base + at.start(), f"const {at.group()} = Math;"
    if re.search(rf"{indent}function {re.escape(name)}\s*\(", body, re.M):
        at = unique(rf"{indent}function {re.escape(name)}\s*\(", body, name)
        start = body.index("function", at.start())
        end = match(body, body.index("{", match(body, body.index("(", start))))
        return base + start, body[start:end]
    prefix = r"^\s+(?:var |let |const )?" if nested else r"^(?:(?:var|let|const) |  )"
    at = unique(rf"{prefix}({re.escape(name)}) = ", body, name)
    kind = re.match(r"\s*(var|let|const) ", at.group())
    kind = "let" if kind and kind.group(1) == "let" and not nested else "const"
    start = at.start(1)
    return base + start, f"{kind} {body[start:declarator_end(body, start)]};"


SPECIAL = ["-0", "0", "1", "-1", "0.5", "-0.5", "2", "3", "NaN", "Infinity", "-Infinity",
           "5e-324", "-5e-324", "2.2250738585072014e-308", "1.7976931348623157e+308",
           "-1.7976931348623157e+308", "0.1", "1e-17", "4503599627370497.5",
           "9007199254740993", "2147483648", "-2147483649", "4294967296", "1e+21"]
UNIT, SIGNED, ANY = (0, 1), (-2, 2), (-50, 50)
T, F = ("1", "0"), None


class Case:
    def __init__(self, file, names, args, show=None, env="", title=None, original=True,
                 missing=True, slow=False):
        self.file, self.names, self.args = file, names.split(), args
        self.name = self.names[-1].split(">")[-1]
        plain = ", ".join(f"a{i}" for i in range(len(args)))
        self.show = show if show is not None else f"console.log({self.name}({plain}));"
        self.env, self.original, self.missing, self.slow = env, original, missing, slow
        self.title = title or self.names[-1].replace(">", ".")

    def adapter(self):
        lines = []
        for i, kind in enumerate(self.args):
            raw = f"process.argv[{i + 2}]"
            value = f"Number({raw})" if isinstance(kind, tuple) and not isinstance(kind[0], str) \
                else f'{raw} === "1"' if kind == T else raw
            lines.append(f"const a{i} = {value};")
        return "\n".join([*lines, self.show]) + "\n"

    def inputs(self, count):
        rng = random.Random(self.title)

        def typical(kind):
            if isinstance(kind[0], str):
                return rng.choice(kind)
            return repr(rng.uniform(*kind)) if rng.random() < .7 else str(rng.randint(*kind))

        def edge(kind):
            return rng.choice(kind) if isinstance(kind[0], str) else rng.choice(SPECIAL)

        width, rows = len(self.args), [()] if self.missing else []
        numeric = [not isinstance(k[0], str) for k in self.args]
        for signs in itertools.product(("-0", "0"), repeat=min(width, 5)):
            rows.append(tuple(s if n else typical(k) for s, n, k in zip(signs, numeric, self.args)))
        for i, kind in enumerate(self.args):
            for value in SPECIAL if numeric[i] else kind:
                row = [typical(k) for k in self.args]
                row[i] = value
                rows.append(tuple(row))
        for _ in range(count):
            rows.append(tuple(map(typical, self.args)))
            rows.append(tuple(edge(k) if rng.random() < .5 else typical(k) for k in self.args))
            # Equal arguments reach the boundaries of ranges.
            row = [typical(k) for k in self.args]
            if width > 1:
                i, j = rng.sample(range(width), 2)
                if numeric[i] and numeric[j]:
                    row[i] = row[j]
            rows.append(tuple(row))
        rows = list(dict.fromkeys(rows))
        # Each import of a slow program fills a table of 65536 numbers in Node.
        return rows[::max(1, len(rows) // 12)] if self.slow else rows


def three(names, args, **more):
    return Case("three:src/math/MathUtils.js", names, args, **more)


def game(file, names, args, **more):
    return Case(f"game:{file}", names, args, **more)


def arrays(name):
    kinds = ["Float32", "Uint32", "Uint16", "Uint8", "Uint8Clamped", "Int32", "Int16", "Int8"]
    return [three(name, [SIGNED], show=f"console.log({name}(a0, new {k}Array(1)));",
                  title=f"{name}-{k}") for k in kinds]


NEXT = "const next = {}(a0);\nconsole.log(next());\nconsole.log(next());\nconsole.log(next());"
KIND = ("sun", "blue", "", "Sun", "blue ")
ORDER = ("XYX", "YZY", "ZXZ", "XZX", "YXY", "ZYZ")
NOISE = "Xd go Hd pr Ye"
ROAD = "xo ni _2 _o"

CASES = [
    three("clamp", [ANY, SIGNED, ANY]),
    three("euclideanModulo", [ANY, ANY]),
    three("mapLinear", [ANY, ANY, ANY, ANY, ANY]),
    three("inverseLerp", [ANY, ANY, ANY]),
    three("lerp", [ANY, ANY, UNIT]),
    three("lerp damp", [ANY, ANY, (0, 20), UNIT]),
    three("euclideanModulo pingpong", [ANY], title="pingpong-default"),
    three("euclideanModulo pingpong", [ANY, ANY]),
    three("smoothstep", [SIGNED, (-2, 0), (0, 2)]),
    three("smootherstep", [SIGNED, (-2, 0), (0, 2)]),
    three("_seed seededRandom", [(0, 100000)]),
    three("_seed seededRandom", [(0, 100000)], title="seededRandom-sequence", original=False,
          show="console.log(seededRandom());\nconsole.log(seededRandom(a0));\n"
               "console.log(seededRandom());"),
    three("DEG2RAD degToRad", [(-720, 720)]),
    three("RAD2DEG radToDeg", [(-7, 7)]),
    three("isPowerOfTwo", [(0, 1025)]),
    three("ceilPowerOfTwo", [(0, 5000)]),
    three("floorPowerOfTwo", [(0, 5000)]),
    *arrays("denormalize"), *arrays("normalize"),
    three("setQuaternionFromProperEuler", [(-7, 7), (-7, 7), (-7, 7), ORDER], missing=False,
          env="function warn(text) { console.log(text); }\n",
          show="const q = { x: 0, y: 0, z: 0, w: 1, set(x, y, z, w) "
               "{ this.x = x; this.y = y; this.z = z; this.w = w; } };\n"
               "setQuaternionFromProperEuler(q, a0, a1, a2, a3);\n"
               "console.log(q.x);\nconsole.log(q.y);\nconsole.log(q.z);\nconsole.log(q.w);"),

    game("race.js", "Math:Ao De", [SIGNED], title="De-defaults"),
    game("race.js", "Math:Ao De", [SIGNED, (-2, 0), (0, 2)]),
    game("race.js", "Math:Ao Wm", [ANY, ANY, UNIT]),
    game("race.js", "Math:Ao Wm fc", [ANY, ANY, (0, 25), UNIT]),
    game("finish.js", "Jd", [SIGNED]),
    game("finish.js", "Jd mr", [ANY, ANY, ANY]),
    game("finish.js", "Rm", [(0, 2 ** 31)], show=NEXT.format("Rm")),
    game("terrain.js", "xo", [SIGNED]),
    game("terrain.js", "pr", [ANY, ANY, UNIT]),
    game("terrain.js", "xo Se", [ANY, ANY, ANY]),
    game("terrain.js", "ni", [(-4, 4)]),
    game("terrain.js", "xo _2", [ANY, ANY, ANY]),
    game("terrain.js", ROAD, [(-20, 330)]),
    game("terrain.js", ROAD + " qd", [(-20, 330)]),
    game("terrain.js", ROAD + " qd TA", [ANY, (-330, 20)]),
    game("terrain.js", "Am", [(-20, 330)]),
    game("terrain.js", "Xd", [(0, 2 ** 31)], show=NEXT.format("Xd")),
    game("terrain.js", NOISE, [ANY, ANY], slow=True),
    # Wd is true unless the address of the page asks for another time of day.
    game("terrain.js", f"{NOISE} {ROAD} Se Am y2", [ANY, (-330, 20)], env="const Wd = true;\n", slow=True),
    game("terrain.js", "Math:as Sm", [SIGNED]),
    game("terrain.js", "sn", [ANY, ANY, UNIT]),
    game("terrain.js", "Math:as Sm Ee", [ANY, ANY, ANY]),
    game("collectibles.js", "rp", [SIGNED]),
    game("collectibles.js", "rp E_", [KIND, UNIT]),
    game("collectibles.js", "rp E_ T_", [KIND, SIGNED, UNIT]),
    game("collectibles.js", "rp E_ C_", [KIND, SIGNED, (-1, 3)]),
    game("collectibles.js", "P_", [SIGNED]),
    game("collectibles.js", "P_ I_", [SIGNED]),
    game("collectibles.js", "F_", [SIGNED, (0, 17), T]),
    game("collectibles.js", "B_", [SIGNED, SIGNED, UNIT, UNIT]),
    game("collectibles.js", "O_", [SIGNED, (0, 17), T, UNIT, T]),
    game("rival.js", "Bm", [SIGNED]),
    game("rival.js", "KA", [(-20, 20)]),
    game("rider.js", "Math:ip lc", [SIGNED, (-2, 0), (0, 2)]),
    game("rider.js", "Math:ip lc Bs", [SIGNED]),
    game("controls.js", "qm", [SIGNED, (-2, 0), (0, 2)]),
    game("bike.js", "Math:xi _r", [SIGNED]),
    game("bike.js", "xr", [ANY, ANY, UNIT]),
    game("vegetation.js", "PA", [SIGNED]),
    game("village.js", "i_>u", [ANY]),
    game("village.js", "Q2>m", [SIGNED]),
    game("animation.js", "h_>h", [ANY, SIGNED, ANY]),
    game("audio.js", "Y_>A", [SIGNED]),
    game("ferry.js", "remainingTime", [(0, 12), (0, 200)],
         show="console.log(remainingTime({ ferryBonus: a0, time: a1 }));"),
    game("ferry.js", "remainingTime lg", [(0, 12), (0, 200), (0, 12), (0, 96)],
         show="const ride = { ferryBonus: a0, time: a1, blue: a2, sun: a3, stars: 0, "
              "caught: false };\nconsole.log(lg(ride));\nconsole.log(ride.caught);"),
    game("ferry.js", "cg", [(0, 13), (0, 13), UNIT],
         show="const ride = { chain: a0, ferryBonus: a1, charge: a2, ferryChains: 0 };\n"
              "console.log(cg(ride));\nconsole.log(ride.ferryBonus);\nconsole.log(ride.charge);"),
    game("main.js", "Yi", [(0, 400)]),
    game("wildlife.js", "$d", [(90, 200), (0, 1), (90, 200), (0, 2)],
         show="const follow = $d();\nconsole.log(follow(a0, a1));\nconsole.log(follow(a2, a3));"),
    game("animation.js", "l_", [(0, 1), (0, 4), T, (0, 1), (0, 4), T],
         show="const stop = l_();\n"
              "console.log(stop({ time: a0, speed: a1, brake: a2, resetPose: false }).amount);\n"
              "console.log(stop({ time: a3, speed: a4, brake: a5, resetPose: false }).amount);"),
]

# One Node process runs all programs. Each input imports a fresh copy of the file.
DRIVER = """
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
globalThis.location = { search: "" };
const log = console.log, all = [];
let lines;
console.log = (...xs) => { lines.push(...xs.map(x => Object.is(x, -0) ? "-0" : String(x))); };
for (const { file, rows } of JSON.parse(readFileSync(0, "utf8"))) {
  const url = pathToFileURL(file).href, out = [];
  for (const [i, row] of rows.entries()) {
    process.argv = [process.execPath, file, ...row];
    lines = [];
    try { await import(url + "?" + i); } catch (e) { lines.push("throws " + e.name + ": " + e.message); }
    out.push(lines);
  }
  all.push(out);
}
log(JSON.stringify(all));
"""


def node_outputs(jobs):
    done = subprocess.run(["node", "--input-type=module", "-e", DRIVER], text=True, timeout=300,
                          input=json.dumps(jobs), capture_output=True, check=True)
    return json.loads(done.stdout)


def key(x):
    n = struct.unpack("<q", struct.pack("<d", x))[0]
    return n if n >= 0 else -(n & 0x7fffffffffffffff)


def distance(a, b):
    """Return the distance in binary64 steps, or None if it is not a rounding matter."""
    try:
        x, y = float(a), float(b)
    except ValueError:
        return None
    if a in ("-0", "0") or b in ("-0", "0") or x != x or y != y or abs(x) == abs(y) == float("inf"):
        return None
    return abs(key(x) - key(y))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(case, roots, folder, count):
    """Write the program, and a second one that imports the original module."""
    kind, relative = case.file.split(":")
    source = roots[kind] / relative
    text = source.read_text()
    case.program = folder / (re.sub(r"\W", "_", f"{Path(relative).stem}-{case.title}") + ".mjs")
    parts = [part for _, part in sorted({extract(text, name) for name in case.names})]
    case.program.write_text(case.env + "\n".join(parts) + "\n" + case.adapter())
    case.rows = case.inputs(count)
    case.direct = None
    exports = " ".join(re.findall(r"^export \{([^}]*)\}", text, re.M))
    if case.original and re.search(rf"(?<![\w$]){re.escape(case.name)}(?![\w$])", exports):
        case.direct = case.program.with_suffix(".original.mjs")
        case.direct.write_text(f"import {{ {case.name} }} from {json.dumps(source.as_uri())};\n"
                               + case.adapter())


def translate(case, folder):
    """Compile once. A refused program needs inputs only for the check of the extraction."""
    package = case.program.with_suffix(".osnc")
    package.unlink(missing_ok=True)
    case.program.with_suffix("").unlink(missing_ok=True)
    done = subprocess.run([COMPILER, case.program.name, package.name], cwd=folder, text=True,
                          env={"PATH": ""}, capture_output=True, timeout=60)
    case.refusal = (done.stdout + done.stderr).strip() or "no diagnostic" if done.returncode else ""
    if case.refusal:
        case.rows = case.rows[::max(1, len(case.rows) // 30)]


def run_case(case, folder):
    result = {"function": case.title, "source": case.file, "inputs": 0,
              "original": case.direct is not None}

    def finish(status, detail="", **more):
        return {**result, "status": status, "detail": detail, **more}

    program, rows, want = case.program, case.rows, case.want
    if case.direct and case.reference != want:
        return finish("broken", "the extracted program differs from the original module")
    package, binary = program.with_suffix(".osnc"), program.with_suffix("")
    if case.refusal:
        known = re.search(r"error\[\w+\]", case.refusal)
        return finish("unsupported" if known else "broken", case.refusal)
    done = subprocess.run([OSNOVA, "build", "--forbid-busy", "-o", binary.name, package.name],
                          cwd=folder, text=True, capture_output=True, timeout=300)
    if done.returncode:
        return finish("rejected", (done.stdout + done.stderr).strip())
    bad, steps = [], 0
    for row, expected in zip(rows, want):
        ran = subprocess.run([binary, *row], text=True, capture_output=True, timeout=10)
        got = ran.stdout.splitlines()
        if got == expected and ran.returncode == 0:
            continue
        # Repeat in a separate Node process before reporting a difference.
        alone = subprocess.run(["node", program, *row], text=True, capture_output=True, timeout=20)
        if alone.returncode or alone.stdout.splitlines() != expected:
            return finish("broken", f"the driver disagrees with node {program} {row}")
        gaps = [distance(a, b) for a, b in zip(expected, got) if a != b]
        gap = (None if ran.returncode or None in gaps or not gaps or len(got) != len(expected)
               else max(gaps))
        steps = None if gap is None or steps is None else max(steps, gap)
        bad.append({"args": row, "node": expected, "native": got, "exit": ran.returncode,
                    "steps": gap})
    result["inputs"] = len(rows)
    if bad:
        return finish("difference", f"{len(bad)} of {len(rows)} inputs", steps=steps, cases=bad)
    return finish("ok")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--three", type=Path, required=True, help="the three package folder")
    parser.add_argument("--game", type=Path, help="the src folder of the game")
    parser.add_argument("--out", type=Path, required=True, help="folder for programs and results")
    parser.add_argument("--count", type=int, default=100, help="random inputs of each kind")
    parser.add_argument("--only", help="regular expression for function names")
    parser.add_argument("--minimum", type=int, default=0, help="required number of ok programs")
    parser.add_argument("--steps", type=int, default=0,
                        help="largest rounding difference that does not affect the exit status")
    options = parser.parse_args()
    if min(options.count, options.steps, options.minimum) < 0:
        parser.error("count, steps and minimum must be nonnegative")
    roots = {"three": options.three.resolve()}
    if options.game:
        roots["game"] = options.game.resolve()
    folder = options.out.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    cases = [c for c in CASES if c.file.split(":")[0] in roots
             and (not options.only or re.search(options.only, c.title))]
    used = sorted({c.file for c in cases})
    if not cases:
        parser.error("no functions selected")
    which = shutil.which(OSNOVA)
    if not which:
        parser.error(f"cannot find {OSNOVA}")
    manifest = {
        "osnovajs": sha(COMPILER), "osnova": sha(which),
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "three": json.loads((roots["three"] / "package.json").read_text())["version"],
        "sources": {name: sha(roots[name.split(":")[0]] / name.split(":")[1]) for name in used},
    }
    print(json.dumps(manifest, indent=2), flush=True)
    for case in cases:
        prepare(case, roots, folder, options.count)
        translate(case, folder)
    jobs = [{"file": str(c.program), "rows": c.rows} for c in cases]
    jobs += [{"file": str(c.direct), "rows": c.rows} for c in cases if c.direct]
    outputs = iter(node_outputs(jobs))
    for case in cases:
        case.want = next(outputs)
    for case in cases:
        if case.direct:
            case.reference = next(outputs)
    results = []
    for case in cases:
        result = run_case(case, folder)
        results.append(result)
        line = f"{result['status']:<12}{case.file.split('/')[-1].split(':')[-1]}:{case.title}"
        if result["status"] in ("ok", "difference"):
            line += f"  {result['inputs']} inputs"
        if result["status"] == "difference":
            first = result["cases"][0]
            line += (f", {len(result['cases'])} differ, max steps {result['steps']}, first "
                     f"{' '.join(first['args'])}: Node {first['node']} native {first['native']}")
        elif result["detail"]:
            line += "  " + result["detail"].replace("\n", "\n            ")
        print(line, flush=True)
    (folder / "results.json").write_text(json.dumps(
        {"manifest": manifest, "results": results}, indent=1, ensure_ascii=False))
    total = {s: sum(r["status"] == s for r in results)
             for s in ("ok", "unsupported", "rejected", "difference", "broken")}
    print(" ".join(f"{k}={v}" for k, v in total.items()),
          f"inputs={sum(r['inputs'] for r in results)}")
    # Variants such as normalize-Int8 test one function.
    by_function = {}
    for case, result in zip(cases, results):
        by_function.setdefault((case.file, case.names[-1]), set()).add(result["status"])
    agree = sum(states == {"ok"} for states in by_function.values())
    print(f"{agree} of {len(by_function)} distinct functions agree with Node in every variant")
    wrong = [r for r in results if r["status"] == "difference"
             and (r["steps"] is None or r["steps"] > options.steps)]
    bad = total["rejected"] + len(wrong) + total["broken"]
    return 1 if bad or total["ok"] < options.minimum else 0


if __name__ == "__main__":
    sys.exit(main())
