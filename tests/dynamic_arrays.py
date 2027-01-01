"""Proven lengths, conditional loads, and numeric reductions in standalone OSNC."""
from pathlib import Path
import subprocess
import tempfile


def check(body, cases=None, *, reject=None):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        folder = Path(tmp)
        src, packet, exe = folder / "test.js", folder / "test.osnc", folder / "test"
        src.write_text("let n = Number(process.argv[2]);\n" + body)
        compiled = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""}, capture_output=True)
        if reject == "frontend":
            assert compiled.returncode and not packet.exists(), body
            return
        assert compiled.returncode == 0, compiled.stderr
        built = subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], capture_output=True)
        if reject == "A4":
            assert built.returncode and b"error[A4]" in built.stderr and not exe.exists(), built.stderr
            return
        assert built.returncode == 0, built.stderr
        for arg, expected in cases.items():
            got = subprocess.check_output([exe, arg], text=True, timeout=5)
            assert got == expected, (arg, got, expected)


check("console.log(Number.isInteger(n));", {
    "-0": "true\n", "-2": "true\n", "1e25": "true\n", "NaN": "false\n",
    "Infinity": "false\n", "-Infinity": "false\n", "0.5": "false\n",
})
check("""
if (!(Number.isInteger(n) && n >= 0 && n <= 7)) n = 3;
const xs = new Float32Array(n);
xs.fill(0.5);
console.log(xs.length);
console.log(xs.reduce((total, value) => total + value, 2));
""", {"0": "0\n2\n", "7": "7\n5.5\n", "8": "3\n3.5\n", "NaN": "3\n3.5\n", "-1": "3\n3.5\n", "1.5": "3\n3.5\n"})
check("const xs=[n,1,-1];console.log(xs.reduce((s,x)=>s+x,0));", {"1": "1\n", "1e-20": "0\n"})
for array in ["[1,2,3]", "new Float32Array([1,2,3])"]:
    check("const xs=" + array + ";console.log(Number.isInteger(n) && n>=0 && n<xs.length ? xs[n] : -1);",
          {"-0": "1\n", "2": "3\n", "3": "-1\n", "0.5": "-1\n", "NaN": "-1\n", "-1": "-1\n"})
check("const xs=new Float32Array(n);console.log(xs.length);", reject="A4")
check("const xs=[1,2];console.log(xs.reduce((a,b)=>a-b,0));", reject="frontend")
check("const xs=[1,2];console.log(xs.reduce((a,b)=>a+a,0));", reject="frontend")
check("""
if (!(Number.isInteger(n) && n >= 0 && n <= 7)) n = 3;
const xs = new Float32Array(n);
xs.fill(1);
console.log(Number.isInteger(n) && n >= 0 && n < xs.length ? xs[n] : -1);
""", {"0": "-1\n", "5": "-1\n"})
check("const xs=[1];const ys=[2,3];console.log(Number.isInteger(n)&&n>=0&&n<ys.length?xs[n]:-1);", reject="A4")
check("if(n>5)n=5;const xs=new Float32Array(n);console.log(xs.length);", reject="A4")
print("Dynamic length, guarded read and reduction checks passed")
