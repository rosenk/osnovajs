"""Optional independent decimal comparison. Requires Node and native Osnova."""
from pathlib import Path
import random
import subprocess
import tempfile

rng = random.Random(44)
with tempfile.TemporaryDirectory(dir="target") as folder:
    root = Path(folder)
    source = root / "numbers.mjs"
    for batch in range(10):
        values = [f"{rng.randrange(10**22)}e{rng.randrange(-60, 16)}" for _ in range(60)]
        source.write_text("".join(f"console.log({x});" for x in values))
        packet, exe = root / f"{batch}.osnc", root / str(batch)
        subprocess.run(["target/osnovajs", source, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "-o", exe, packet], check=True)
        actual = subprocess.check_output([exe]).splitlines()
        expected = subprocess.check_output(["node", source]).splitlines()
        for value, got, want in zip(values, actual, expected, strict=True):
            if got != want:
                raise AssertionError((value, got, want))
print("600 decimal literals agree with Node")
