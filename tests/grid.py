"""Check the binding and both loop bounds behind row-major byte stores."""
from pathlib import Path
import struct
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


def check_grid_spans():
    with tempfile.TemporaryDirectory(dir="target") as folder:
        root = Path(folder)
        (root / "first.mjs").write_text("console.log(11);\n")
        (root / "grid.mjs").write_text(source)
        main = root / "main.mjs"
        main.write_text('import "./first.mjs";\nimport "./grid.mjs";\nconsole.log(12);\n')
        packet = root / "main.osnc"
        subprocess.run(["target/osnovajs", main, packet], check=True, env={"PATH": ""})
        data = packet.read_bytes()
        # OSNC v1: the u8 store's value and span, then the unit alternative
        # and its span, followed by the enclosing conditional's span.
        literal = struct.pack("<BQQBB", 1, 1, 0, 8, 0)
        line, text = next((i, t) for i, t in enumerate(source.splitlines(), 1) if "cells[" in t)
        col = text.index("cells[") + 1
        sites = []
        start = 0
        while (at := data.find(literal, start)) >= 0:
            start = at + len(literal)
            if data[start + 12:start + 14] == b"\x00\x05":
                sites.append(tuple(struct.unpack_from("<III", data, start + offset) for offset in (0, 14, 26)))
        assert len(sites) == 1, sites
        store, empty, branch = sites[0]
        assert store[0] > 0 and store[1:] == (line, col) and store == empty == branch, sites

check_grid_spans()
