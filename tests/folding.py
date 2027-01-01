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
    fields = ",".join(f"k{i}:{i}" for i in range(256))
    deep = "{p:" * 32 + "42" + "}" * 32
    exact = [
        (Path("tests/typed_score.js").read_text(), 42),
        ("function f(a){return a[1]+a.length} console.log(f([1,40,]))", 42),
        ("function f(a){return a.length} console.log(f([]))", 0),
        ("function f(a){return a[0]} console.log(f(new Float32Array([16777216])))", 16777216),
        ("function f(a){return a[0]} console.log(f(new Uint16Array([9007199254740991])))", 65535),
        ("function f(a){return a[4094]+a.length} console.log(f(new Uint16Array(4095)))", 4095),
        ("function f(a,b){return a.x*b[0]} console.log(f({x:7},[6]))", 42),
        (Path("tests/score.js").read_text(), 42),
        ("function f(a,b){return a.x*b.x} console.log(f({x:7},{x:6}))", 42),
        ("function f(a){return a.p.x+a.x} console.log(f({x:2,p:{x:40}}))", 42),
        ("function f(o){return o.x+o.x} console.log(f({x:21}))", 42),
        ("function f(o){return o.x} console.log(f({x:9007199254740991}))", 9007199254740991),
        ("function f(o){return o.k255} console.log(f({" + fields + "}))", 255),
        ("function f(o){return o" + ".p" * 32 + "} console.log(f(" + deep + "))", 42),
        (Path("tests/weighted.js").read_text(), 42),
        ("function f(a,b){return a*b+a} console.log(f(6,6))", 42),
        ("function f(a,aa){return aa * 10 + a} console.log(f(2,4))", 42),
        ("function f(x,y){return y+x} console.log(f((2+3)*8,1+1))", 42),
        ("function f(a,b){return b} console.log(f(3,0))", 0),
        (f"function f({names}){{return p15+p1}} console.log(f({values}))", 16),
        ("console.log(2 + 3 * 4)", 14),
        ("console.log(1 ** 2)", 1),
        ("console.log(9007199254740991 + 1)", 9007199254740992),
        ("console.log(4503599627370496 * 2)", 9007199254740992),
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
        ("function f(a){return a.length} console.log(f(new Uint16Array(4096)))", 4096),
        ("function f(a){return a[0]} console.log(f(new Float32Array([16777217])))", 16777216),
        ("function f(a){return 1} console.log(f(new Float32Array([1,16777217])))", 1),
        ("function f(a){return a[1+1]} console.log(f([0,1,2]))", 2),
        ("function f(o){return o.x} console.log(f({x:1,x:2}))", 2),
        ("function f(o){return o.x} console.log(f({x:1,y:9007199254740992}))", 1),
        ("function f(o){return o.x+1} console.log(f({x:9007199254740991}))", 9007199254740992),
        ("function f(o){return o.x} console.log(f({x:1,y:2+3}))", 1),
        ("function f(o){return o.x} console.log(f({x:1},2))", 1),
        ("function f(o){return 1} console.log(f({p:" + deep + "}))", 1),
        ("function f(a,b){return a} console.log(f(1,2,3))", 1),
        ("function f(a,b){return a} console.log(f(0,9007199254740991+1))", 0),
        ("function f(x,y){return x*y} console.log(f(4503599627370496,2))", 9007199254740992),
        (f"function f({names},more){{return more}} console.log(f({values},1))", 1),
        ("function f(x){return x*2} console.log(f(4503599627370496))", 9007199254740992),
        ("function f(x){return x*2*0} console.log(f(4503599627370496))", 0),
        ("function f(x){return 0} console.log(f(9007199254740991+1))", 0),
        ("function f(x){return x} console.log(f((1,2)))", 2),
        ("function f(){return 1} console.log(f(2+3))", 1),
        ("function f(){return 1} console.log(f()+f())", 2),
        ("function f(x){return x} console.log(f(1,2))", 1),
        ("function f(x){return\nx} console.log(f(1))", "undefined"),
        ("function f(x){return /*\n*/x} console.log(f(1))", "undefined"),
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
        ("function f(a){return a[0]} console.log(f([1,,2]))", "[unsupported]"),
        ("function f(a){return a[0]} console.log(f([1,side()]))", "[unsupported]"),
        ("function f(a){return a[0]} console.log(f(new Custom([1])))", "[binding]"),
        ("function Uint16Array(a){return a[0]} console.log(Uint16Array(new Uint16Array([1])))", "[binding]"),
        ("function f(a){return a.length} console.log(f([1] + [2]))", "[unsupported]"),
        ("function f(a){return a} console.log(f([1]))", "[binding]"),
        ("function f(o){return o.y} console.log(f({x:1}))", "no such field"),
        ("function f(o){return o} console.log(f({x:1}))", "got a record"),
        ("function f(o){return o.x} console.log(f({x:{a:1}}))", "got a record"),
        ("function f(o){return o.x} console.log(f({__proto__:1,x:1}))", "[binding]"),
        ("function f(o){return o.x} console.log(f({[key]:1}))", "[binding]"),
        ("function f(o){return o.x} console.log(f({x:1,y:run()}))", "[unsupported]"),
        ("function f(o){return o.k0} console.log(f({" + fields + ",a:1}))", "[capacity]"),
        (
            "function f(a,b){return a + c} console.log(f(3,4))",
            "cannot infer a constant value",
        ),
        ("function f(a,b){return a} console.log(f(1))", "[binding]"),
        ("function f(a,b){return a} console.log(f(1,))", "[binding]"),
        ("function f(a,b){return a} console.log(f(,2))", "[binding]"),
        ("function f(a,a){return a} console.log(f(1,2))", "duplicate parameter"),
        ("function f(a,b){return b} console.log(f(1,a+2))", "[binding]"),
        ("function f(a,b){return b} console.log(f((1,2)))", "[unsupported]"),
        ("function f(a,b){return a} console.log(f(1,sideEffect()))", "[unsupported]"),
    ]
    rejected.extend(
        (code, "error[")
        for code in [
            "function f(x){return f(x)} console.log(f(1))",
            "function f(x){return x} console.log(f(x+1))",
            "function f(x){return x} console.log(f(2+))",
            "function f(x){return x+y} console.log(f(1))",
            "function f(x){return x} console.log(g(1))",
            "function f(x){log(x); return x} console.log(f(1))",
            "function console(x){return x} console.log(console(1))",
            "function f(x){return x} console.log(f(1)); alert(1)",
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
    # A read outside the array is valid Core with an index that Osnova refuses.
    outside = [
        "function f(a){return a[1]} console.log(f([2]))",
        "function f(a){return a[0]} console.log(f(new Uint16Array(0)))",
    ]
    for code in outside:
        src.write_text(code)
        subprocess.run(["target/osnovajs", src, out], check=True)
        run = subprocess.run(["osnova", "check", out], capture_output=True)
        assert run.returncode and b"error[A4]" in run.stderr and b"case.js:1:" in run.stderr, code
        out.unlink()
print(f"{len(exact)} exact results and {len(rejected) + len(outside)} rejections passed")
