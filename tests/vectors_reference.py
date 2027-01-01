"""Optional stdout comparison for vectors, a simulation and text switches."""
from pathlib import Path
import subprocess
import tempfile

root = Path("tests/conformance")
sources = sorted((root / "18-vectors").glob("*.mjs")) + [
    root / "21-simulation/bike-step.mjs",
    root / "16-input/switch-on-text.mjs",
    root / "20-collections/fixed-keys-chosen-by-text.mjs",
]
total = 0
for src in sources:
    args = next(x[9:].split() for x in src.read_text().splitlines() if x.startswith("// args: "))
    cases = [args]
    if src.stem in ("switch-on-text", "fixed-keys-chosen-by-text"):
        cases += [[], [""], ["low"], ["lean"], ["other"]]
    if src.stem == "matrix-product":
        cases += [[v] for v in ["0", "0.1", "-2", "1e-27", "1e+20", "NaN"]]
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        packet = Path(tmp) / "test.osnc"
        exe = Path(tmp) / "test"
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        for case in cases:
            got = subprocess.check_output([exe, *case], timeout=5)
            want = subprocess.check_output(["node", src, *case], timeout=5)
            assert got == want, (src, case, got, want)
            total += 1
print(total, "output comparisons match Node")
