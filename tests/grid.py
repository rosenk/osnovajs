"""Check the binding and both loop bounds behind row-major byte stores."""
from pathlib import Path
import subprocess
import tempfile

from lowering_differential import compare

source = Path("tests/conformance/20-collections/grid.mjs").read_text()
cases = [(str(i),) for i in range(1, 9)] + [
    (), ("",), ("-1",), ("0",), ("3.5",), ("9",), ("NaN",), ("Infinity",),
]
other = (source.replace("n >= 1", "n >= 0").replace("<= 8", "<= 5")
         .replace("n = 8;", "n = 5;").replace("] = 1;", "] = 511.5;"))
compare({"grid": (cases, source), "byte_conversion": (cases, other)})

with tempfile.TemporaryDirectory(dir="target") as folder:
    js = Path(folder) / "invalid.mjs"
    out = js.with_suffix(".osnc")
    for before, after in [
        ("for (let i", "n = 8;\nfor (let i"),
        ("for (let j", "n++;\n  for (let j"),
        ("i < n", "i <= n"),
        ("j < n", "j <= n"),
        ("i * n + j", "i * n + n"),
        ("i * n + j", "i * i + j"),
        ("n * n", "n * 2"),
    ]:
        body = source.replace(before, after)
        assert body != source
        js.write_text(body)
        run = subprocess.run(["target/osnovajs", js, out], text=True, capture_output=True, env={"PATH": ""})
        assert run.returncode > 0 and not out.exists() and "error[unsupported]" in run.stderr, (after, run)
print("7 invalid grid proofs refused")
