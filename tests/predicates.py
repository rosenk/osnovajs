"""Check both sides of record comparisons against the Core reference machine."""

import operator
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")

operations = {
    "===": operator.eq,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}

with tempfile.TemporaryDirectory() as folder:
    js = Path(folder) / "predicate.js"
    package = js.with_suffix(".osnc")
    binary = js.with_suffix(".bin")
    for op, compare in operations.items():
        for actual in [17, 18, 19]:
            js.write_text(
                f"const check = (v) => v.count {op} 18;\n"
                f"console.log(check({{other:99,count:{actual}}}));"
            )
            subprocess.run(["target/osnovajs", js, package], check=True, env={"PATH": ""})
            expected = b"true\n" if compare(actual, 18) else b"false\n"
            assert b"std/" not in package.read_bytes()
            printed = subprocess.check_output(["osnova", "print", package], text=True)
            assert "check(input)" in printed and "v.count" in printed, printed
            assert subprocess.check_output(["osnova", "run", package]) == expected, js.read_text()
            subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
            assert subprocess.check_output([binary]) == expected, js.read_text()
            binary.unlink()
            package.unlink()
    for expr in [
        "p.x == 18", "p.x >= call()", "p.x >= 9007199254740992",
        "p.x >= 1 + 1", "other.x >= 2", "p.y >= 1", "p[x] >= 2",
    ]:
        js.write_text(f"const check = (p) => {expr}; console.log(check({{x:2}}));")
        result = subprocess.run(["target/osnovajs", js, package], capture_output=True)
        assert result.returncode and not package.exists() and b"^" in result.stderr, expr
    for gap in ["\n", "/*\n*/"]:
        js.write_text(f"const check = (p){gap}=> p.x >= 2; console.log(check({{x:2}}));")
        result = subprocess.run(["target/osnovajs", js, package], capture_output=True)
        assert result.returncode and not package.exists()
        assert b"unexpected line break before =>" in result.stderr, result.stderr
print("15 runtime comparisons and 9 refusals passed")
