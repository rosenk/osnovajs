"""Folding a constant arrow must preserve evaluation of its call argument."""

from itertools import product
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")

with tempfile.TemporaryDirectory() as folder:
    js = Path(folder) / "fixed.js"
    package = js.with_suffix(".osnc")
    binary = js.with_suffix(".bin")
    cases = {
        "!0": True, "!1": False, "!9007199254740991": False,
        "true": True, "false": False, "!false": True, "!true": False,
    }
    for param, arg, expr in product(["", "unused"], ["", "{x:1,y:{z:false}}"], cases):
        js.write_text(f"const test = ({param}) => {expr}; console.log(test({arg}));")
        subprocess.run(["target/osnovajs", js, package], check=True, env={"PATH": ""})
        data = package.read_bytes()
        assert data[:8] == b"OSNC\x01\0\0\0" and b"std/" not in data
        code = subprocess.check_output(["osnova", "print", package], text=True)
        assert "fn main() -> bool" in code and "Record" not in code, code
        expected = b"true\n" if cases[expr] else b"false\n"
        assert subprocess.check_output(["osnova", "run", package]) == expected, js.read_text()
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
        assert subprocess.check_output([binary]) == expected, js.read_text()
        binary.unlink()
        package.unlink()

    for expr, arg in [
        ("!0", "call()"), ("!0", "{x:call()}"), ("true", "{x:{y:call()}}"),
        ("!1", "{x:unknown}"), ("false", "{x:1,x:2}"), ("true", "{__proto__:1}"),
        ("!0", "{x:1}, call()"), ("true", "{x:9007199254740992}"),
        ("!9007199254740992", ""), ("!x", ""), ("!0 + 1", ""), ("1", ""),
    ]:
        js.write_text(f"const test = () => {expr}; console.log(test({arg}));")
        run = subprocess.run(["target/osnovajs", js, package], capture_output=True)
        assert run.returncode and not package.exists() and b"^" in run.stderr, js.read_text()
print("28 constant predicates and 12 refusals passed")
