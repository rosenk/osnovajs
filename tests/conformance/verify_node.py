#!/usr/bin/env python3
"""Check the expectations of the conformance examples against Node.js.

The script does not run the compiler. It parses every example, runs the
examples that expect output, and compares the output with the header.
"""
import pathlib
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent
failed = 0
count = {"run": 0, "accept": 0, "reject": 0}
for path in sorted(root.rglob("*.mjs")):
    lines = path.read_text().splitlines()
    head = [l[3:] for l in lines if l.startswith("// ")]
    expect = next((l[8:] for l in head if l.startswith("expect: ")), None)
    check = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
    if check.returncode:
        print(f"syntax error: {path.relative_to(root)}")
        failed += 1
        continue
    if expect is None:
        continue  # a helper module of a multi-file example
    kind = expect.split()[0]
    count[kind] += 1
    if kind == "reject" and not any(l.rstrip().endswith("//!") for l in lines):
        print(f"no marked line: {path.relative_to(root)}")
        failed += 1
    if kind != "run":
        continue
    want = [l[8:] for l in head if l.startswith("stdout: ")]
    args = next((l[5:].split() for l in head if l.startswith("args:")), [])
    got = subprocess.run(["node", str(path)] + args, capture_output=True, text=True, timeout=60)
    have = got.stdout.rstrip("\n").split("\n")
    if got.returncode or have != want:
        print(f"output differs: {path.relative_to(root)}\n  header {want}\n  node   {have}")
        failed += 1

print(f"{sum(count.values())} examples: {count['run']} run, {count['accept']} accept, "
      f"{count['reject']} reject, {failed} wrong")
sys.exit(1 if failed else 0)
