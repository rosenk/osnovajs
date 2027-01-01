"""Group unknown return types by syntax obstacles, excluding nested bodies."""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
import struct
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument(
    "--reasons", action="store_true", help="group by actual --types diagnostics"
)
parser.add_argument("sources", nargs="+", type=Path)
opts = parser.parse_args()
primary, sole, present = Counter(), Counter(), Counter()
samples = defaultdict(list)
complete = known = unknown = sequences = 0


def analyze(path):
    global complete, known, unknown, sequences
    src = path.read_bytes()
    lines = [i for i, c in enumerate(src) if c == 10]
    tree = list(
        struct.iter_unpack(
            "<4I", subprocess.check_output(["target/osnovajs", "--nodes", path])
        )
    )
    rows = subprocess.check_output(
        ["target/osnovajs", "--types", path], text=True
    ).splitlines()
    summary, full, label, partial, end, total = rows.pop().split("\t")
    if (summary, label, end) != ("fully-typed", "result-only", "total") or len(rows) != int(total):
        raise ValueError(f"{path}: inconsistent inventory size")
    complete += int(full)
    count = int(full) + int(partial)
    known += count
    unknown += int(total) - int(count)

    def children(i):
        j = i - 1
        while j >= tree[i][3]:
            yield j
            j = tree[j][3] - 1

    def word(i):
        return src[tree[i][1] : tree[i][2]]

    functions = [i for i, n in enumerate(tree) if n[0] in (33, 37)]
    for i, row in zip(functions, rows, strict=True):
        _, a, b, result, *reason = row.split("\t")
        if tree[i][1:3] != (int(a), int(b)):
            raise ValueError(f"{path}: mismatched function at {a}")
        if result != "unknown":
            continue
        if opts.reasons:
            key = reason[0].split(" for this.", 1)[0]
            primary[key] += 1
            if len(samples[key]) < 3:
                samples[key].append(f"{path.name}:{1 + bisect_left(lines, int(a))}")
            continue
        body, params, *_ = children(i)
        names = {word(j) for j in range(tree[params][3], params) if tree[j][0] == 8}
        # Multiple statements are now visited in order. Retain the
        # population count independently from genuine inference gaps.
        if tree[body][0] == 17 and len(list(children(body))) > 1:
            sequences += 1
        issues = {}
        local = set()
        pending = [body]
        nodes = []
        while pending:
            j = pending.pop()
            nodes.append(j)
            if tree[j][0] == 8:
                local.add(word(j))
            if tree[j][0] not in (33, 37):
                pending.extend(children(j))
        for j in nodes:
            kind = tree[j][0]
            if kind in (33, 37):
                issues["nested function"] = True
            elif kind in (47, 48, 49, 50, 51, 52, 53, 54, 58, 60, 62):
                issues["control flow"] = True
            elif kind in (23, 27, 30, 55):
                issues["locals or mutation"] = True
            elif kind == 12:
                target = list(children(j))[-1]
                issues[
                    "method call" if tree[target][0] in (13, 21) else "other call"
                ] = True
            elif kind in (13, 21):
                base = list(children(j))[-1]
                if tree[base][0] == 4:
                    issues["this property"] = True
                elif tree[base][0] == 2 and word(base) in names:
                    issues["parameter property"] = True
                else:
                    issues["indexed access" if kind == 13 else "other property"] = True
            elif kind == 15:
                issues["construction"] = True
            elif kind in (14, 16, 43, 46, 63):
                issues["aggregate"] = True
            elif kind == 2 and word(j) not in names | local:
                issues["external binding"] = True
            elif kind in (56, 57):
                issues["template"] = True
            elif kind in (66, 67):
                issues["async or generator"] = True
        if tree[params][3] != params:
            issues["parameter types"] = True
        if any(tree[j][0] == 4 for j in nodes) and "this property" not in issues:
            issues["receiver value"] = True
        if set(issues) == {"this property"}:
            if reason[0].startswith("receiver field type requires a contract"):
                issues = {"receiver field contract": True}
            elif any(tree[j][0] in (26, 28) for j in nodes):
                issues = {"receiver operator constraints": True}
        if not issues:
            issues[reason[0]] = True
        key = next(iter(issues))
        primary[key] += 1
        present.update(issues.keys())
        if len(issues) == 1:
            sole[key] += 1
        for issue in issues:
            if len(samples[issue]) >= 3:
                continue
            samples[issue].append(f"{path.name}:{1 + bisect_left(lines, int(a))}")


for path in sorted(opts.sources):
    analyze(path)
if sum(primary.values()) != unknown:
    raise ValueError("unaccounted unknown functions")
print(f"fully-typed {complete}  result-only {known - complete}  unknown {unknown}  total {known + unknown}")
if opts.reasons:
    print("count\tdiagnostic\texamples")
    for key, count in primary.most_common():
        print(count, key, " ".join(samples[key]), sep="\t")
    raise SystemExit(0)
print(f"unknown bodies with multiple statements: {sequences}")
print("first\tonly\tany\tobstacle\texamples")
for key in sorted(present, key=lambda k: (-sole[k], -primary[k], k)):
    print(primary[key], sole[key], present[key], key, " ".join(samples[key]), sep="\t")
