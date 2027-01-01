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

# Compare all three shifts and the adjacent XOR operation on dynamic values.
# In particular, negative odd values must round down and counts wrap at 32.
with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path(tmp) / "shifts.mjs"
    src.write_text("""
const x = Number(process.argv[2]);
const y = Number(process.argv[3]);
console.log(x >> y);
console.log(x >>> y);
console.log(x << y);
console.log(x ^ y);
""")
    cases = [(x, y) for x in ("-3", "-0", "7.9", "-7.9", "2147483647", "2147483648",
                              "-2147483649", "4294967295", "4294967296", "NaN", "Infinity")
             for y in ("-1", "0", "1", "1.5", "31", "32", "33", "NaN", "Infinity")]
    compare(src, cases)
    print(len(cases), "shift and XOR cases agree with Node")

search = Path("tests/conformance/20-collections/binary-search.mjs")
queries = ["-Infinity", "-1", "0", "1", "2", "3", "4", "5.5", "8", "16", "32",
           "63", "64", "65", "Infinity", "NaN"]
compare(search, [[value] for value in queries])
print(len(queries), "binary search cases agree with Node")

# Different lengths, a different comparison, and block arms still halve
# the interval. Use both even and odd initial distances.
with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path(tmp) / "interval.mjs"
    for width in (3, 5, 6, 10, 17):
        src.write_text(f"""
const needle = Number(process.argv[2]);
const data = new Float32Array({list(range(width))});
let left = 0;
let right = data.length - 1;
while (right - left > 1) {{
  const pivot = (right + left) >> 1;
  if (data[pivot] > needle) {{ right = pivot; }} else {{ left = pivot; }}
}}
console.log(data[left]);
console.log(data[right]);
""")
        compare(src, [[str(x)] for x in (-1, 0, width / 2, width - 1, width)])
    print("25 more interval searches agree with Node")

# These edits invalidate the proof. They must never get the bounded loop
# or the in-range read solely from the original interval.
with tempfile.TemporaryDirectory(dir="target") as tmp:
    original = search.read_text()
    folder = Path(tmp)
    for name, program in {
        "grown": original.replace("new Float32Array([0, 1, 2, 4, 8, 16, 32, 64]);",
                                  "[0, 1, 2];\ntimes.push(4);"),
        "no-progress": original.replace("low = mid;", "low = low;"),
        "wrong-shift": original.replace(">> 1", ">> 2"),
        "wrong-start": original.replace("low = 0", "low = -1"),
        "wrong-end": original.replace("length - 1", "length - 0"),
        "late-write": original.replace("console.log(low);", "low = 8;"),
    }.items():
        src = folder / (name + ".mjs")
        src.write_text(program)
        packet = src.with_suffix(".osnc")
        made = subprocess.run(["target/osnovajs", src, packet], env={"PATH": ""}, capture_output=True)
        if made.returncode:
            assert b"error[" in made.stderr and not packet.exists(), (name, made.stderr)
        else:
            checked = subprocess.run(["osnova", "check", "--forbid-busy", packet], capture_output=True)
            assert checked.returncode and b"error[" in checked.stderr, (name, checked.stderr)
    print("6 invalid interval proofs rejected")
