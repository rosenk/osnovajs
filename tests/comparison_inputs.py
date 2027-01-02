"""Check stale reports with the real CLI and no compiler or build."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import runtime_behavior as rb
from package_compare import write_comparison

if not __debug__:
    raise RuntimeError("run without -O")

with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp).resolve()
    tests = root / "tests"
    tests.mkdir()
    for module in ("runtime_behavior", "measurements", "long_sources", "conformance"):
        shutil.copyfile(Path(__file__).with_name(module + ".py"), tests / (module + ".py"))
    old, new = root / "old", root / "new"
    old.write_bytes(b"old")
    new.write_bytes(b"new")
    sources = [tests / name for name in ("selected.js", "other.js", "unused.js")]
    rows = ["\t".join(rb.HEADER)]
    for path, helper in zip(sources, ("js_exp", "js_math", "")):
        path.write_bytes(b"1;")
        rows.append(f"{path}\tsame\truntime\t123\t1\t1\tjs_math\t{helper}\t")
    report = root / "rows.tsv"
    data = ("\n".join(rows) + "\n").encode()
    write_comparison(report, data, [rb.digest(old), rb.digest(new)], list(map(rb.digest, sources)))

    def refused(message):
        proc = subprocess.run([sys.executable, tests / "runtime_behavior.py", old, new, report],
                              text=True, capture_output=True, timeout=10)
        assert proc.returncode == 2 and message in proc.stderr, proc
        print(proc.stderr.strip(), "exit 2")

    for path in (sources[0], sources[2]):
        path.write_bytes(b"2;")
        refused(path.name + " changed")
        path.write_bytes(b"1;")
    report.write_bytes(data.replace(b"\tjs_exp\t", b"\t\t", 1))
    refused("TSV changed")
    report.write_bytes(data)
    for path in (old, new):
        original = path.read_bytes()
        path.write_bytes(b"bad")
        refused("different compilers")
        path.write_bytes(original)
    manifest = root / "rows.tsv.sha256.json"
    manifest.write_text("{}")
    refused("TSV changed")
    manifest.unlink()
    refused("rows.tsv.sha256.json")
