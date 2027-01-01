"""From the repository root, run python3 tests/strict_comparison.py.

The programs compare values that are unknown during the translation with
=== and !==. OSNOVAJS and OSNOVA select the binaries, as in
lowering_differential.py, which builds the programs and runs Node.
"""
import os
from pathlib import Path
import subprocess
import tempfile

from lowering_differential import compare

numbers = [("1", "1"), ("1", "2"), ("-1", "1"), ("NaN", "NaN"), ("NaN", "1"), ("1", "NaN"),
           ("-0", "0"), ("0", "-0"), ("-0", "-0"), ("Infinity", "Infinity"),
           ("Infinity", "-Infinity"), ("-Infinity", "-Infinity"), ("Infinity", "1"),
           ("0.1", "0.10000000000000001"), ("0.3", "0.30000000000000004"),
           ("9007199254740992", "9007199254740993"), ("5e-324", "0"), ("0x10", "16"),
           ("", "0"), (" 4 ", "4"), ("x", "x"), ("7",), ()]
# No argument, an empty argument and the text "undefined" are three values.
texts = [(), ("",), ("", ""), ("undefined",), ("undefined", "undefined"), ("", "undefined"),
         ("null",), ("a",), ("a", "a"), ("a", "b"), ("b", "a"), ("A", "a"), ("a", ""), ("ab", "a"),
         ("a", "ab"), (" a", "a"), ("Ж", "Ж"), ("Ж", "ж"), ("橋", "橋"), ("😀", "😀"), ("😀", "😁"),
         ("é", "e\u0301"), ("e\u0301", "e\u0301"), ("😀", "\ue000"), ("NaN", "NaN"), ("0", "-0"),
         ("x" * 256, "x" * 256), ("x" * 256, "x" * 255 + "y")]

A = "const a = Number(process.argv[2]);\nconst b = Number(process.argv[3]);\n"
S = "const s = process.argv[2];\nconst t = process.argv[3];\n"


def both(rows, head, *pairs):
    """Print each pair with both operators and in both orders."""
    lines = [f"console.log({x} {op} {y});\n" for l, r in pairs for x, y in ((l, r), (r, l))
             for op in ("===", "!==")]
    return rows, head + "".join(lines)


programs = {
    "numbers": both(numbers, A, ("a", "b"), ("a", "1")),
    "number-constants": both(numbers, A, ("a", "-0"), ("a", "Infinity"), ("a + b", "a * b"), ("a", "a")),
    "text": both(texts, S, ("s", '"a"'), ("s", '""')),
    "text-words": both(texts, S, ("s", '"undefined"'), ("s", '"Ж"'), ("t", '"😀"'), ("t", "'e\u0301'")),
    "missing": both(texts, S, ("s", "undefined"), ("t", "undefined")),
    "arguments": both(texts, S, ("s", "t"), ("s", "s")),
    "same-argument": both(texts, "const s = process.argv[2];\n", ("s", "process.argv[2]")),
    "constants": both(texts, S + 'const key = "a";\nconst other = "😀";\n', ("key", "s"), ("key", "other"), ("key", '"a"')),
    "booleans": both(numbers, A, ("(a < 1)", "(b < 1)"), ("(a !== b)", "true"), ("(a === b)", "Number.isNaN(a)")),
    "chained": (numbers, A + "console.log(a !== b !== true);\nconsole.log(a === b !== false);\n"
                "console.log(!(a !== b));\nconsole.log(!(a === b) === (a !== b));\n"),
    "logical": (numbers, A + "const c = a !== b;\nconsole.log(c && b !== 1);\nconsole.log(a !== 1 || b !== 1);\n"
                "console.log(a !== a || b !== b);\nconsole.log(c);\n"),
    "conditional": (numbers, A + 'console.log(a !== b ? a : 42);\nconsole.log(a !== b ? a - b : a + b);\n'
                    'console.log(a !== 1 ? "other" : "one");\n'),
    "conditional-text": (texts, S + 'console.log(s !== undefined ? "given" : "missing");\n'
                         'console.log("a" !== s ? 1 : 2);\nconsole.log(s !== t ? "differ" : "same");\n'
                         'const kind = s !== "" ? 3 : 4;\nconsole.log(kind);\n'),
    "branches": (numbers, A + "let r = 0;\nif (a !== b) { r = 1; } else { r = 2; }\nif (r !== 2) { r += 10; }\n"
                 "if (b !== b) { r = r + 100; }\nconsole.log(r);\n"),
    "branches-text": (texts, S + "let r = 0;\nif (s !== undefined) { r += 1; }\nif (t !== undefined) { r += 2; }\n"
                      'if (s !== t) { r += 4; }\nif ("a" !== t) { r += 8; }\nconsole.log(r);\n'),
    "function": (numbers, "function differ(x, y) { return x !== y; }\n"
                 "function gap(x, y) { return x !== y ? x - y : 7; }\n"
                 "function fixed(x) { return -0 !== x; }\n" + A +
                 "console.log(differ(a, b));\nconsole.log(differ(b, 1));\nconsole.log(gap(a, b));\n"
                 "console.log(gap(b, a));\nconsole.log(fixed(a));\nconsole.log(differ(a, b) !== fixed(b));\n"),
    "function-text": (texts, 'function other(x) { return x !== "a"; }\nfunction given(x) { return undefined !== x; }\n' + S +
                      "console.log(other(s));\nconsole.log(other(t));\nconsole.log(given(s));\nconsole.log(given(t));\n"),
    # Each operand runs once, from left to right.
    "order": (numbers, A + "function start(cost) {\n  let left = 5;\n  return () => (left -= cost);\n}\n"
              "const next = start(a);\nconst last = start(b);\nconsole.log(next() !== last());\n"
              "console.log(next() - next() !== a);\nconsole.log(next() !== last());\nconsole.log(next());\nconsole.log(last());\n"),
    "characters": ([(s,) for s in ("", "a", "aba", "bbb", "a😀a", "Жa")], "const s = process.argv[2];\n"
                   "let n = 0;\nlet m = 0;\nfor (let i = 0; i < s.length; i++) {\n"
                   '  if (s[i] !== "a") n += 1;\n  if ("a" !== s[i]) m += 1;\n  if ("a" === s[i]) m += 100;\n}\n'
                   "console.log(n);\nconsole.log(m);\n"),
    "loop": (numbers, A + "let n = 0;\nfor (let i = 0; i < 6; i++) {\n  if (i !== a) n += 1;\n  if (b !== i) n += 10;\n}\n"
             "console.log(n);\n"),
    "map": (texts, S + 'const m = new Map([["a", 1], ["ab", 0]]);\nconst v = m.get(s);\n'
            "console.log(v === undefined);\nconsole.log(v !== undefined);\nconsole.log(undefined !== v);\n"),
}

# These stay unsupported. A wrong answer or a packet is a failure.
refused = {
    "loose": A + "console.log(a != b);\n",
    "loose-equal": A + "console.log(a == b);\n",
    "loose-missing": S + "console.log(s != undefined);\n",
    "loose-text": S + 'console.log(s != "a");\n',
    "loose-boolean": A + "console.log((a < 1) != (b < 1));\n",
    "number-text": A + 'console.log(a !== "1");\n',
    "number-argument": A + S + "console.log(a !== s);\n",
    "null": S + "console.log(s !== null);\n",
    "shadow-block": S + "{\n  const undefined = 1;\n  console.log(s !== undefined);\n}\n",
    "shadow-function": S + "function undefined() { return 1; }\nconsole.log(s !== undefined);\n",
    "shadow-function-equal": S + "function undefined() { return 1; }\nconsole.log(s === undefined);\nconsole.log(undefined === s);\n",
    "shadow-class": S + "class undefined {}\nconsole.log(s !== undefined);\n",
    "shadow-parameter": S + "function f(undefined) { return s !== undefined; }\nconsole.log(f(t));\n",
}


def refuse(programs):
    compiler = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
    failed = []
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp:
        for name, body in programs.items():
            source = Path(tmp) / f"{name}.mjs"
            packet = Path(tmp) / f"{name}.osnc"
            source.write_text(body, encoding="utf-8")
            # Every example must be a valid program in Node.
            subprocess.run(["node", source, "1", "2"], check=True, capture_output=True, timeout=5)
            done = subprocess.run([compiler, source.name, packet.name], cwd=tmp, env={"PATH": ""},
                                  capture_output=True, text=True, timeout=60)
            if done.returncode != 1 or packet.exists() or "error[" not in done.stdout + done.stderr:
                failed.append(name)
                print(name, "was not refused", done.returncode, packet.exists(), done.stdout, done.stderr)
    print(f"{len(programs) - len(failed)}/{len(programs)} programs refused without a packet")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    refuse(refused)
    compare(programs)
