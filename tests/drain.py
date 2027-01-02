"""Guarded shifts must stop at the first unready record."""
from pathlib import Path
import subprocess
import tempfile

from lowering_differential import compare

source = Path("tests/conformance/20-collections/queue-drained-by-time.mjs").read_text()
cases = [(), ("NaN",), ("-Infinity",), ("-1",), ("0",), ("1",), ("1.5",),
         ("2",), ("2.5",), ("3",), ("5",), ("Infinity",)]
unordered = source.replace("at: 2", "at: 3").replace("at: 3, key: 32", "at: 2, key: 32")
empty = source[:source.index("[\n")] + "[]" + source[source.index("];") + 1:]
compare({
    "ready": (cases, source),
    "unordered": (cases, unordered),
    "empty": (cases, empty),
    "strict": (cases, source.replace("<= a", "< a").replace("last = key + at", "last += key")),
})

with tempfile.TemporaryDirectory(dir="target") as folder:
    js = Path(folder) / "unsafe.mjs"
    out = js.with_suffix(".osnc")
    for before, after in [
        ("queue.length && ", ""),
        ("queue.length &&", "queue.length ||"),
        ("queue[0]", "queue[1]"),
        ("queue.shift()", "queue.pop()"),
        ("last = key", "queue.shift(); last = key"),
        ("console.log(queue.length)", "console.log(queue[0].at)"),
    ]:
        body = source.replace(before, after)
        assert body != source
        js.write_text(body)
        run = subprocess.run(["target/osnovajs", js, out], text=True, capture_output=True, env={"PATH": ""})
        assert run.returncode > 0 and not out.exists() and "error[unsupported]" in run.stderr, (after, run)
print("6 unsafe or unsupported queue operations refused")
