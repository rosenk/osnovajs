"""Optional exact output comparison for numeric text and template expressions."""
from pathlib import Path
import subprocess
import tempfile

root = Path("tests/conformance/19-text")
numbers = [[v] for v in ("0", "-0", "0.5", "-0.5", "1.005", "-1.25", "0.125", "9.9999",
                          "0.1", "5e-324", "1e20", "1e21", "1.7976931348623157e308",
                          "-Infinity", "Infinity", "NaN")]
cases = {
    "digits": [[""], ["12345"], ["Б1😀23"], ["4" * 255]],
    "to-fixed": numbers,
    "to-fixed-digits-checked": [["3.14159", v] for v in ("0", "1", "20", "21", "-1", "NaN", "1.5")],
    "number-to-text": numbers,
    "template": [["0.1", "0.2"], ["-0", "0"], ["1e10", "-2"]],
    "lap-time": [["0"], ["1.02"], ["59.999"], ["126.7"], ["-5.01"]],
}
for name, inputs in cases.items():
    src = root / (name + ".mjs")
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        packet, exe = Path(tmp) / "test.osnc", Path(tmp) / "test"
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        for args in inputs:
            got = subprocess.check_output([exe, *args], timeout=5)
            want = subprocess.check_output(["node", src, *args], timeout=5)
            assert got == want, (src, args, got, want)
print(sum(map(len, cases.values())), "text cases agree with Node")

with tempfile.TemporaryDirectory(dir="target") as tmp:
    src = Path(tmp) / "code.mjs"
    src.write_text("""
const s = process.argv[2];
console.log(s.charCodeAt(0));
console.log(s.charCodeAt(1));
console.log(s.charCodeAt(2));
console.log(s.charCodeAt(-1));
console.log(s.charCodeAt(1.5));
""")
    packet, exe = Path(tmp) / "code.osnc", Path(tmp) / "code"
    subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    for arg in ["", "a", "😀a", "Ж😃", "橋Б", "ab"]:
        assert subprocess.check_output([exe, arg]) == subprocess.check_output(["node", src, arg]), arg
    print("UTF-16 code unit checks passed")
