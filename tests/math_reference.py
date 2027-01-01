"""Optional exact stdout comparison against Node for the runtime math examples."""
from pathlib import Path
import subprocess
import tempfile

def compare(src, cases):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        folder = Path(tmp)
        packet, exe = folder / "test.osnc", folder / "test"
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        for args in cases:
            want = subprocess.check_output(["node", src, *args], timeout=5)
            got = subprocess.check_output([exe, *args], timeout=5)
            assert got == want, (src, args, got, want)

examples = sorted(Path("tests/conformance/17-math").glob("*.mjs"))
for src in examples:
    args = next(s[9:].split() for s in src.read_text().splitlines() if s.startswith("// args: "))
    compare(src, [args])
with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path(tmp) / "extra.mjs"
    src.write_text("""
const x = Number(process.argv[2]);
const y = Number(process.argv[3]);
const {imul, clz32, fround, atan2} = Math;
console.log(imul(x,y));
console.log(clz32(x));
console.log(fround(y));
console.log(x >>> y);
console.log(x << y);
console.log(x ^ y);
console.log(x & y);
console.log(x | y);
console.log(x % y);
console.log(atan2(x,y));
console.log(Math.atan(x));
""")
    compare(src, [["-1", "3"], ["0", "-0"], ["0.5", "1"], ["-3", "-5"],
                  ["1e23", "7"], ["-37.25", "0.5"], ["Infinity", "-Infinity"],
                  ["NaN", "1"], ["1e-20", "0.03125"], ["4294967297", "31"]])
    src.write_text("""
const s = process.argv[2];
console.log(Number(s));
console.log(parseInt(s,10));
console.log(parseFloat(s));
""")
    compare(src, [[value] for value in ["", " ", "12e+", "1.e2", "  -12.34e+2px", "abc",
                                         "+Infinity!", "0x10", "0.25", ".75", "-0", "012x"]])
print(len(examples), "math fixtures and 22 extra input cases agree with Node")

with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path(tmp) / "hex.mjs"
    src.write_text("""
const x = Number(process.argv[2]);
console.log(x.toString(16));
console.log("#" + x.toString(16).padStart(6, "0"));
""")
    cases = [[v] for v in ["0", "-0", "1", "255", "-255", "0.1", "0.5", "-0.0625",
                           "5e-324", "1.7976931348623157e308", "Infinity", "-Infinity", "NaN"]]
    compare(src, cases)
    print(len(cases), "hexadecimal output cases agree with Node")
