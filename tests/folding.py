"""Check static evaluation through the independent Core reference machine."""

from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")

with tempfile.TemporaryDirectory() as directory:
    src = Path(directory) / "case.js"
    out = src.with_suffix(".osnc")
    for code, result in [
        ("console.log(2 + 3 * 4)", 14),
        ("function twice(x){return x*2} console.log(twice(3*7));", 42),
        ("function f(x){return x+x} console.log(f((1+2)*(3+4)));", 42),
        ("function f(x){return x} console.log(f(2+5*8));", 42),
        ("console.log((2 + 3) * 4)", 20),
        ("function f() { return 7 * 6 } console.log(f());", 42),
        ("function f(x) { return x * (x + 1); } console.log(f(6));", 42),
        ("function f(x) { return 2 + x * 3 + x; } console.log(f(10));", 42),
        ("console.log(9007199254740991 * 1)", 9007199254740991),
        ("console.log(0 * 9007199254740991)", 0),
        ("function f(x) { return x /* ok */ * 2; } console.log(f(0))", 0),
    ]:
        src.write_text(code)
        subprocess.run(["target/osnovajs", src, out], check=True)
        assert (
            subprocess.check_output(["osnova", "run", out]) == f"{result}\n".encode()
        ), code
        assert b"std/" not in out.read_bytes()
        out.unlink()
    for code in [
        "function f(x){return x*2} console.log(f(4503599627370496))",
        "function f(x){return x*2*0} console.log(f(4503599627370496))",
        "function f(x){return f(x)} console.log(f(1))",
        "function f(x){return 0} console.log(f(9007199254740991+1))",
        "function f(x){return x} console.log(f(x+1))",
        "function f(x){return x} console.log(f(2+))",
        "function f(x){return x} console.log(f((1,2)))",
        "function f(){return 1} console.log(f(2+3))",
        "function f(){return 1} console.log(f()+f())",
        "function f(x){return x+y} console.log(f(1))",
        "function f(x){return x} console.log(g(1))",
        "function f(x){return x} console.log(f(1,2))",
        "function f(x){return\nx} console.log(f(1))",
        "function f(x){return /*\n*/x} console.log(f(1))",
        "function f(x){log(x); return x} console.log(f(1))",
        "function console(x){return x} console.log(console(1))",
        "function f(x){return x} console.log(f(1)); alert(1)",
        "console.log(1 ** 2)",
        "console.log(1 * * 2)",
        "console.log(2 + () * 4)",
    ]:
        src.write_text(code)
        run = subprocess.run(["target/osnovajs", src, out], capture_output=True)
        assert (
            run.returncode
            and not out.exists()
            and b"case.js:" in run.stderr
            and b"^" in run.stderr
        ), code
print("11 exact results and 20 rejections passed")
