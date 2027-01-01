"""Count argument syntax at bare calls without claiming binding identity."""

import argparse
from collections import Counter
import struct
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("sources", nargs="+", type=Path)
counts = Counter()
samples = []
for path in parser.parse_args().sources:
    src = path.read_bytes()
    raw = subprocess.check_output(["target/osnovajs", "--nodes", path])
    tree = list(struct.iter_unpack("<4I", raw))
    for i, (kind, start, end, first) in enumerate(tree):
        if kind != 12:
            continue
        cursor = i
        arity = -1
        while cursor > first:
            callee = cursor - 1
            cursor = tree[callee][3]
            arity += 1
        if arity < 0 or tree[callee][0] != 2:
            continue
        counts["bare calls"] += 1
        if arity != 1:
            continue
        counts["one argument"] += 1
        arg = tree[i - 1][0]
        category = {2: "identifier", 14: "array", 16: "object"}.get(arg, "other")
        counts[category] += 1
        if arg in (14, 16):
            samples.append((category, path.name, src.count(b"\n", 0, start) + 1))
for key in ("bare calls", "one argument", "identifier", "array", "object", "other"):
    print(key, counts[key], sep="\t")
for category, name, line in samples:
    print(category, f"{name}:{line}", sep="\t")
