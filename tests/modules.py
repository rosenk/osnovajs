"""Link ES modules, run the result and check the source location of each rejection.

Expected output comes from Node.js 22 for the same files.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import tempfile

# name: (files, arguments, expected output) or (files, tool, code, file, line)
ACCEPTED = {
    "order": (
        {
            "main.mjs": 'import "./a.mjs";\nimport "./b.mjs";\nconsole.log("main");\n',
            "a.mjs": 'import "./c.mjs"; console.log("a");',
            "b.mjs": 'import "./c.mjs"; import "./main.mjs"; console.log("b");',
            "c.mjs": 'console.log("c")',
        },
        [], "c\na\nb\nmain\n",
    ),
    "runtime": (
        {
            "main.mjs": 'import { clamp as limit, scale } from "./lib/num.mjs";\nimport plus from "./lib/plus.mjs";\n'
            "const x = Number(process.argv[2]);\nconsole.log(limit(x * scale));\nconsole.log(plus(x));\n",
            "lib/num.mjs": "export const scale = 4;\nexport function clamp(x) { return Math.min(x, 10); }\n",
            "lib/plus.mjs": 'import { scale } from "../lib/num.mjs";\nexport default function (v) { return v + scale; }\n',
        },
        ["5"], "10\n9\n",
    ),
    "live": (
        {
            "main.mjs": 'import { total, add } from "./b.mjs";\nconst x = Number(process.argv[2]);\n'
            "add(x);\nadd(x);\nconsole.log(total);\n",
            "b.mjs": "export let total = 0;\nexport function add(x) { total += x; }\n",
        },
        ["3"], "6\n",
    ),
    "private_names": (
        {
            "main.mjs": 'import { f } from "./b.mjs";\nlet n = 7;\n'
            "function g(n) { { const f$1 = n; return f$1 + 1; } }\nconsole.log(f(1));\nconsole.log(g(n));\n",
            "b.mjs": "const n = 50;\nconst g = 3;\nexport function f(x) { return n + g + x; }\n",
        },
        [], "54\n8\n",
    ),
    "captured_global": (
        {
            "main.mjs": 'import { r } from "./b.mjs";\nconst Math = 1;\nconsole.log(r(1.5));\n',
            "b.mjs": "export function r(x) { return Math.floor(x); }\n",
        },
        [], "1\n",
    ),
    "missing_semicolon": (
        {
            "main.mjs": 'import { a } from "./b.mjs"\n;[1, 2].map((x) => x);\nconsole.log(a)\n',
            "b.mjs": "export const a = 1",
        },
        [], "1\n",
    ),
    "reexport": (
        {
            "main.mjs": 'import { two } from "./b.mjs";\nconsole.log(two);\n',
            "b.mjs": 'export { one as two } from "./c.mjs";\n',
            "c.mjs": "const one = 11;\nexport { one };\n",
        },
        [], "11\n",
    ),
    "default_forms": (
        {
            "main.mjs": 'import K from "./b.mjs";\nimport v, { w } from "./c.mjs";\n'
            "console.log(new K(4).x);\nconsole.log(v + w);\n",
            "b.mjs": "export default class {\n  constructor(x) { this.x = x; }\n}\n",
            "c.mjs": "export const w = 2;\nexport default w * 10\n",
        },
        [], "4\n22\n",
    ),
    "recursion": (
        {
            "main.mjs": 'import { even } from "./b.mjs";\nfunction odd(n) { return n === 0 ? false : even(n - 1); }\n'
            "export { odd };\nconsole.log(even(8));\nconsole.log(even(5));\n",
            "b.mjs": 'import { odd } from "./main.mjs";\nexport function even(n) { return n === 0 ? true : odd(n - 1); }\n',
        },
        [], "true\nfalse\n",
    ),
}
A = {"a.mjs": "export const a = 1;\n"}
REJECTED = {
    "missing_name": ({"main.mjs": '\nimport { b } from "./a.mjs";\n', **A}, "osnovajs", "syntax", "main.mjs", 2),
    "missing_file": ({"main.mjs": '\nimport { b } from "./b.mjs";\n'}, "osnovajs", "syntax", "main.mjs", 2),
    "package": ({"main.mjs": '\nimport fs from "node:fs";\n'}, "osnovajs", "unsupported", "main.mjs", 2),
    "namespace": ({"main.mjs": '\nimport * as n from "./a.mjs";\n', **A}, "osnovajs", "unsupported", "main.mjs", 2),
    "redeclared": ({"main.mjs": '\nimport { a } from "./a.mjs";\nconst a = 2;\n', **A}, "osnovajs", "syntax", "main.mjs", 2),
    "assigned": ({"main.mjs": 'import { a } from "./a.mjs";\n\na = 2;\n', **A}, "osnovajs", "unsupported", "main.mjs", 3),
    "duplicate_export": (
        {"main.mjs": 'import { a } from "./b.mjs";\n', "b.mjs": "export const a = 1;\nexport { a };\n"},
        "osnovajs", "syntax", "b.mjs", 2,
    ),
    "export_cycle": (
        {"main.mjs": 'import { a } from "./b.mjs";\n', "b.mjs": 'export { a } from "./c.mjs";\n',
         "c.mjs": 'export { a } from "./b.mjs";\n'},
        "osnovajs", "syntax", "b.mjs", 1,
    ),
    "unsupported_call": (
        {"main.mjs": 'import { q } from "./b.mjs";\nconsole.log(q(Number(process.argv[2])));\n',
         "b.mjs": "// one\n\nexport function q(x) {\n  return [1, 2].find((y) => y === x);\n}\n"},
        "osnovajs", "unsupported", "b.mjs", 4,
    ),
    "bounds": (
        {"main.mjs": 'import { q } from "./b.mjs";\nconsole.log(q(Number(process.argv[2])));\n',
         "b.mjs": "// one\n\nexport function q(x) {\n  const xs = new Float32Array(3);\n"
                  "  for (let i = 0; i < 9; i++) xs[i] = x;\n  return xs[0];\n}\n"},
        "osnova", "A4", "b.mjs", 5,
    ),
    "read_before_evaluation": (
        {"main.mjs": 'import "./b.mjs";\nexport const a = 1;\nconsole.log(a);\n',
         "b.mjs": 'import { a } from "./main.mjs";\n\nconsole.log(a);\n'},
        "osnova", "A3", "b.mjs", 3,
    ),
}


def write(base, files):
    for name, text in files.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return base / "main.mjs", base / "case.osnc", base / "case"


def accepted(base, name):
    files, args, want = ACCEPTED[name]
    source, package, program = write(base, files)
    subprocess.run(["target/osnovajs", source, package], check=True)
    subprocess.run(["osnova", "build", "-o", program, package], check=True)
    got = subprocess.run([program, *args], capture_output=True, text=True, check=True).stdout
    assert got == want, (name, got)


def rejected(base, name):
    files, tool, code, file, line = REJECTED[name]
    source, package, _ = write(base, files)
    result = subprocess.run(["target/osnovajs", source, package], capture_output=True, text=True)
    if tool == "osnova":
        assert result.returncode == 0, (name, result)
        result = subprocess.run(["osnova", "check", package], capture_output=True, text=True)
    else:
        assert not package.exists(), name
    assert result.returncode == 1, (name, result)
    found = re.search(r"error\[([^]]+)\][^\n]*\n\s*--> (.+?):(\d+):\d+", result.stderr)
    assert found and found.groups() == (code, str(base / file), str(line)), (name, result.stderr)


def run(item):
    check, name = item
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder), name)
    return name


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O to validate results")
    work = [(accepted, name) for name in ACCEPTED] + [(rejected, name) for name in REJECTED]
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(run, work):
            print(f"{name}: passed")
