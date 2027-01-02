"""Statements that only name a literal, and commas beside one value.

Run python3 tests/literal_statements.py from the repository root. The tree has
no expression statement around `0;`, and the children of `return 1, 2` have
no node for the comma. OSNOVAJS and OSNOVA select the binaries.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")
TOOL = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
OSNOVA = os.environ.get("OSNOVA", "osnova")


def run(*command, **options):
    return subprocess.run(command, capture_output=True, timeout=100, **options)


def late(body):
    """Only the evaluator of programs with a clock accepts this program."""
    return "const now = Date.now();\nlet x = 0;\n" + body + "\nif (now > 0) { console.log(x); }\n"


EACH = "for (const v of [1, 2, 3]) "
ACCEPTED = {
    "strict": "'use strict';\n" + late("x = 4;"),
    "number": EACH + "{ 0; x += v; }",
    "text": EACH + "{ 'a'; x += v; }",
    "words": EACH + "{ true; null; x += v; }",
    "template": EACH + "{ `a`; `a${v}b`; x += v; }",
    "sum": EACH + "{ 1 + v; x += v; 'a' + v + 1; }",
    "logical": EACH + "{ 0 || (x += v); 1 && (x += v); 0 ? 1 : x++; }",
    "property": EACH + "{ 'abc'.length; x += v; }",
    "comma": EACH + "{ 1, x += v; }",
    "block": EACH + "{ { 1; } x = x * 10 + v; }",
    "nested": EACH + "{ for (const w of [3, 4]) { 1; x += v * w; } }",
    "continue": EACH + "{ if (v === 2) { 9; continue; } x += v; }",
    "break": EACH + "{ 9; if (v === 2) { 9; break; } x += v; }",
    "branch": EACH + "{ if (v > 1) 1; else 2; x += v; }",
    "body-of": EACH + "0;",
    "body-for": "for (let i = 0; i < 3; i++) 0;\nfor (; x < 3; x++) 'a';",
    "body-while": "while (x++ < 5) 0;",
    "body-do": "do 'a' + x; while (x++ < 5);",
    "case": EACH + "{ switch (v) { case 1: 1; x += 1; case 2: 0; x += 2; break; default: 5; x += 7; } }",
    "function": "function f(a) { 3; 'b'; return a + 1; }\nx = f(1) + f(2);",
    "arrow": "const f = () => 5, g = a => 'a' + a;\nx = f() + g(1);",
    # 70000 values do not fit in the stack of the evaluator.
    "many": "for (let i = 0; i < 70000; i++) { 0; }",
}
# The one value would be the first operand, which is not the value in JS.
REFUSED = {
    "return": "function f() { return 1, 2; }\nx = f();",
    "return-name": "const f = () => { return x, 7; };\nx = f();",
    "case": "switch (2) { case 1, 2: x = 5; }",
    "case-comment": "switch (2) { case x /* , */ , 2: x = 5; }",
    "throw": "if (x > 0) { throw 1, 2; }",
}


def accepted(base, name):
    main = base / f"{name}.mjs"
    main.write_text(ACCEPTED[name] if "now" in ACCEPTED[name] else late(ACCEPTED[name]))
    packet, binary = base / f"{name}.osnc", base / name
    done = run(TOOL, main, packet, env={"PATH": ""})
    assert done.returncode == 0 and not done.stderr, (name, done)
    done = run(OSNOVA, "build", "--forbid-busy", "-o", binary, packet)
    assert done.returncode == 0, (name, done.stderr.decode())
    want, got = run("node", main), run(binary, env={"PATH": ""})
    assert want.returncode == 0, (name, want)
    assert (got.returncode, got.stdout, got.stderr) == (0, want.stdout, b""), (name, want, got)


def refused(base, name):
    main, packet = base / f"no-{name}.mjs", base / f"no-{name}.osnc"
    main.write_text(late(REFUSED[name]))
    assert run("node", main).returncode == 0, name
    done = run(TOOL, main, packet)
    assert done.returncode == 1 and not packet.exists(), (name, done)
    line = REFUSED[name].splitlines()[0]
    column = line.rindex(",") + 3
    expected = f"error[unsupported]: comma expression in return, throw or case\n --> {main}:3:{column}\n"
    assert done.stderr.decode().startswith(expected), (name, done.stderr)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda name: accepted(base, name), ACCEPTED))
            print(len(ACCEPTED), "programs matched Node")
            list(pool.map(lambda name: refused(base, name), REFUSED))
            print(len(REFUSED), "values with a comma were refused")
