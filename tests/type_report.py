"""Check inventory rows against OXC spans or an optional previous coverage report."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("sources", type=Path, nargs="*")
parser.add_argument("--baseline", type=Path, help="previous types --json output")
args = parser.parse_args()
if not __debug__:
    raise RuntimeError("run without -O to validate results")


def read(path):
    rows = subprocess.check_output(
        ["target/osnovajs", "--types", path], text=True
    ).splitlines()
    summary, typed, total = rows.pop().split("\t")
    data = [row.split("\t") for row in rows]
    assert summary == "typed" and len(data) == int(total)
    assert sum(row[3] != "unknown" for row in data) == int(typed)
    for row in data:
        assert row[0] == str(path)
        assert row[3] in ("number", "string", "boolean", "null", "undefined", "unknown")
        if row[3] == "unknown":
            assert len(row) == 5 and row[4]
    return data


assert [row[3] for row in read(Path("tests/scalars.js"))] == [
    "number",
    "string",
    "boolean",
    "undefined",
    "unknown",
    "unknown",
]
baseline = {}
if args.baseline:
    baseline = {
        Path(f["file"]).resolve(): f
        for f in json.loads(args.baseline.read_text())["files"]
    }
typed = total = 0
for path in args.sources:
    rows = read(path)
    ref = Path("target/refs") / (path.name + ".tsv")
    spans = Counter(
        (a, b)
        for k, a, b in (line.split() for line in ref.read_text().splitlines())
        if k in ("Function", "ArrowFunctionExpression")
    )
    assert spans == Counter((r[1], r[2]) for r in rows), path
    known = sum(r[3] != "unknown" for r in rows)
    if baseline:
        old = baseline[path.resolve()]
        src = path.read_bytes()
        unknown = Counter(
            src.count(b"\n", 0, int(r[1])) + 1 for r in rows if r[3] == "unknown"
        )
        assert unknown == Counter(g["functionLine"] for g in old["issues"]), path
        assert known == old["typed"] and len(rows) == old["functions"], path
    print(path.name, known, len(rows))
    total += len(rows)
    typed += known
print("total", typed, total)
