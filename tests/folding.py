"""Check static evaluation through the independent Core reference machine."""

from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")

with tempfile.TemporaryDirectory() as directory:
    src = Path(directory) / "case.js"
    out = src.with_suffix(".osnc")
    names = ",".join(f"p{i}" for i in range(16))
    values = ",".join(str(i) for i in range(16))
    exact = [
        (Path("tests/weighted.js").read_text(), 42),
        ("function f(a,b){return a*b+a} console.log(f(6,6))", 42),
        ("function f(a,aa){return aa * 10 + a} console.log(f(2,4))", 42),
        ("function f(x,y){return y+x} console.log(f((2+3)*8,1+1))", 42),
        ("function f(a,b){return b} console.log(f(3,0))", 0),
        (f"function f({names}){{return p15+p1}} console.log(f({values}))", 16),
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
    ]
    for code, result in exact:
        src.write_text(code)
        subprocess.run(["target/osnovajs", src, out], check=True)
        assert (
            subprocess.check_output(["osnova", "run", out]) == f"{result}\n".encode()
        ), code
        assert b"std/" not in out.read_bytes()
        out.unlink()
    rejected = [
        (
            "function f(a,b){return a + c} console.log(f(3,4))",
            "cannot infer a constant value",
        ),
        ("function f(a,b){return a} console.log(f(1))", "[binding]"),
        ("function f(a,b){return a} console.log(f(1,2,3))", "[binding]"),
        ("function f(a,b){return a} console.log(f(1,))", "[binding]"),
        ("function f(a,b){return a} console.log(f(,2))", "[binding]"),
        ("function f(a,a){return a} console.log(f(1,2))", "duplicate parameter"),
        (
            "function f(a,b){return a} console.log(f(0,9007199254740991+1))",
            "[precision]",
        ),
        (
            "function f(x,y){return x*y} console.log(f(4503599627370496,2))",
            "[precision]",
        ),
        ("function f(a,b){return b} console.log(f(1,a+2))", "[binding]"),
        ("function f(a,b){return b} console.log(f((1,2)))", "[syntax]"),
        ("function f(a,b){return a} console.log(f(1,sideEffect()))", "[syntax]"),
        (
            f"function f({names},more){{return more}} console.log(f({values},1))",
            "[capacity]",
        ),
    ]
    rejected.extend(
        (code, "error[")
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
        ]
    )
    for code, reason in rejected:
        src.write_text(code)
        run = subprocess.run(["target/osnovajs", src, out], capture_output=True)
        assert (
            run.returncode
            and not out.exists()
            and reason.encode() in run.stderr
            and b"case.js:" in run.stderr
            and b"^" in run.stderr
        ), code
print(f"{len(exact)} exact results and {len(rejected)} rejections passed")
