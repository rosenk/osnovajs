"""Optional Node comparison for decimal conversion and tangent reduction."""
import json
import math
from pathlib import Path
import random
import subprocess
import tempfile

inputs = ["-0", "0", "NaN", "Infinity", "-Infinity", "1e-310", "-1e-10", "0.6744", "1", "-1",
          "1e-324", "2.4703282292062327e-324", "2.4703282292062328e-324", "5e-324",
          "2.2250738585072014e-308", "1.7976931348623157e308", "1.7976931348623159e308",
          "1e400", "-1e-400", "0e500"]
for x in [math.pi / 4, math.pi / 2, math.pi, 3 * math.pi / 2, 10000 * math.pi,
          799999.9, 800000.0, 1e6, 1e20, 1e100, 1e308]:
    inputs.extend(str(v) for v in [math.nextafter(x, 0), x, math.nextafter(x, math.inf), -x])
rng = random.Random(4)
inputs.extend(str(rng.uniform(-800000, 800000)) for _ in range(250))
inputs.extend(str(math.ldexp(rng.uniform(-1, 1), rng.randrange(21, 1024))) for _ in range(100))

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    src, packet, exe = folder / "test.js", folder / "test.osnc", folder / "test"
    src.write_text("const a=Number(process.argv[2]);console.log(a);console.log(Math.tan(a));")
    subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    reference = """
    for (const x of JSON.parse(process.argv[1])) {
        const a = Number(x);
        console.log(a);
        console.log(Math.tan(a));
    }
    """
    lines = subprocess.check_output(["node", "-e", reference, json.dumps(inputs)]).splitlines(keepends=True)
    assert len(lines) == 2 * len(inputs)
    for i, x in enumerate(inputs):
        expected = b"".join(lines[2*i:2*i+2])
        got = subprocess.check_output([exe, x], timeout=5)
        assert got == expected, (x, got, expected)
    src.write_text("const a=Number(process.argv[2]);\nMath.sin(a);\nMath.unknown(a);")
    packet.unlink()
    rejected = subprocess.run(["target/osnovajs", src, packet], capture_output=True)
    assert rejected.returncode and b"test.js:3:6" in rejected.stderr and not packet.exists(), rejected
print(len(inputs), "decimal inputs and tangent results agree with Node")
