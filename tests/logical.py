"""Check boolean record fields, including branch placement in Core v1."""

from itertools import product
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")


def literal(value):
    return "true" if value else "false"


with tempfile.TemporaryDirectory() as folder:
    js = Path(folder) / "logical.js"
    package = js.with_suffix(".osnc")
    binary = js.with_suffix(".bin")

    def verify(expr, fields, expected):
        js.write_text(f"const check = (v) => {expr}; console.log(check({{{fields}}}));")
        subprocess.run(["target/osnovajs", js, package], check=True, env={"PATH": ""})
        data = package.read_bytes()
        assert data[:8] == b"OSNC\x01\0\0\0" and b"std/" not in data
        code = subprocess.check_output(["osnova", "print", package], text=True)
        output = (literal(expected) + "\n").encode()
        assert subprocess.check_output(["osnova", "run", package]) == output, js.read_text()
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
        assert subprocess.check_output([binary]) == output, js.read_text()
        binary.unlink()
        package.unlink()
        return code

    for op, left, right in product(["&&", "||"], [False, True], [False, True]):
        fields = f"b:{literal(right)},count:7,a:{literal(left)}"
        result = (left and right) if op == "&&" else (left or right)
        code = verify(f"v.a {op} v.b", fields, result)
        assert "a: bool" in code and "b: bool" in code and "count: u64" in code, code
        assert code.index("v.a") < code.index("if field") < code.index("v.b"), code
        assert (code.index("v.b") < code.index("else")) == (op == "&&"), code

    verify("v.x || v.x", "x:false", False)
    verify("v.n >= 1", "flag:false,n:1", True)
    verify("v.a && v.b", "a:true," + "".join(f"k{i}:{i}," for i in range(30)) + "b:true", True)

    for expr, fields, reason in [
        ("v.a && v.b", "a:1,b:true", "boolean field"),
        ("v.a || v.b", "a:true,b:0", "boolean field"),
        ("v.a && v.b", "a:false", "no such field"),
        ("v.a || v.b", "b:true", "no such field"),
        ("v.a >= 1", "a:true", "numeric field"),
        ("v.a && w.b", "a:true,b:false", "[unsupported]"),
        ("v.a && v.b", "a:true,b:false,b:true", "duplicate record field"),
    ]:
        js.write_text(f"const check = (v) => {expr}; console.log(check({{{fields}}}));")
        run = subprocess.run(["target/osnovajs", js, package], capture_output=True)
        assert run.returncode and not package.exists() and reason.encode() in run.stderr, run.stderr
        assert b"^" in run.stderr
    js.write_text("const check = (v) => v.a && v.b(); console.log(check({a:true,b:false}));")
    subprocess.run(["target/osnovajs", js, package], check=True)
    run = subprocess.run(["osnova", "check", package], capture_output=True)
    assert run.returncode and b"TypeError" in run.stderr, run.stderr
print("11 boolean and mixed record cases and 8 refusals passed")
