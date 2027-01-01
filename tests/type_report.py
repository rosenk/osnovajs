"""Check inventory rows against OXC spans or an optional previous coverage report."""

import argparse
from collections import Counter
import hashlib
import json
import struct
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("sources", type=Path, nargs="*")
parser.add_argument("--baseline", type=Path, help="previous types --json output")
parser.add_argument("--expressions", type=Path, help="directory written by type_reference.cjs")
args = parser.parse_args()
if not __debug__:
    raise RuntimeError("run without -O to validate results")


def compare_expressions(paths, directory):
    """Match all TS positions, including unpaired and repeated spans."""
    names = {1: "number", 2: "string", 3: "boolean", 4: "null", 5: "undefined",
             23: "array", 24: "record", 25: "function", 26: "class"}
    if not paths or len({p.name for p in paths}) != len(paths):
        raise ValueError("supply sources with distinct reference basenames")
    tags = subprocess.check_output(["target/osnovajs", "--expression-types", *paths])
    cursor = 0
    total = Counter()
    conflicts = []
    missing = {"game": Counter(), "three": Counter()}
    classes = {group: Counter() for group in missing}
    categories = {
        2: "reference", 8: "binding", 3: "property-name", 4: "this",
        21: "field", 12: "call", 15: "new", 13: "index", 27: "assignment",
        31: "conditional", 11: "parentheses", 0: "unmatched",
        **dict.fromkeys((26, 28, 29, 30), "operator"),
    }
    columns = ["positions", "inferred", "agree", "conflict", "unverified",
               "missing", "both-unknown", "unmatched", "ambiguous"]
    manifest = json.loads((directory / "sources.json").read_text())
    print("expressions", *columns)
    for path in paths:
        data = path.read_bytes()
        if manifest[path.name] != hashlib.sha256(data).hexdigest():
            raise ValueError(f"{path}: stale expression reference")
        nodes = subprocess.check_output(["target/osnovajs", "--nodes", path])
        spans = {}
        kinds = {}
        group = "three" if path.name.startswith("three.") else "game"
        for k, a, b, _ in struct.iter_unpack("<4I", nodes):
            kinds.setdefault((a, b), k)
            actual = spans.setdefault((a, b), set())
            tag = tags[cursor]
            cursor += 1
            if tag:
                actual.add(names[tag])
        counts = Counter()
        for a, b, reference in json.loads((directory / (path.name + ".json")).read_text()):
            assert 0 <= a <= b <= len(data)
            counts["positions"] += 1
            facts = spans.get((a, b))
            if facts is None:
                counts["unmatched"] += 1
            elif len(facts) > 1:
                counts["ambiguous"] += 1
            if not facts or len(facts) != 1:
                counts["both-unknown" if reference == "?" else "missing"] += 1
                if reference != "?":
                    category = categories.get(kinds.get((a, b), 0), "other")
                    missing[group][category, reference.split(":")[0]] += 1
                    if reference.startswith("class:"):
                        classes[group][reference[6:]] += 1
                continue
            ours, = facts
            counts["inferred"] += 1
            if reference == "?":
                counts["unverified"] += 1
            elif reference.split(":")[0] == ours:
                counts["agree"] += 1
            else:
                counts["conflict"] += 1
                conflicts.append((path.name, a, b, ours, reference[:80]))
        assert counts["positions"] == counts["inferred"] + counts["missing"] + counts["both-unknown"]
        assert counts["inferred"] == counts["agree"] + counts["conflict"] + counts["unverified"]
        print(path.name, *(counts[k] for k in columns))
        total.update(counts)
    assert cursor == len(tags), (cursor, len(tags))
    print("total", *(total[k] for k in columns))
    assert sum(c.total() for c in missing.values()) == total["missing"]
    for group, matrix in missing.items():
        labels = sorted({t for _, t in matrix})
        print("missing", group, *labels, "total")
        rows = Counter()
        for (category, _), n in matrix.items():
            rows[category] += n
        for category, count in rows.most_common():
            print(category, *(matrix[category, t] for t in labels), count)
        print("subtotal", *(sum(matrix[c, t] for c in rows) for t in labels), rows.total())
        print("class names", *(f"{name}={count}" for name, count in classes[group].most_common()))
    if conflicts:
        raise AssertionError(f"{len(conflicts)} expression conflicts: {conflicts[:10]}")


if args.expressions:
    compare_expressions(args.sources, args.expressions)
    raise SystemExit(0)


def read(path):
    rows = subprocess.check_output(
        ["target/osnovajs", "--types", path], text=True
    ).splitlines()
    summary, full, label, partial, end, total = rows.pop().split("\t")
    data = [row.split("\t") for row in rows]
    assert (summary, label, end) == ("fully-typed", "result-only", "total")
    assert len(data) == int(total)
    assert sum(r[4] == summary for r in data) == int(full)
    assert sum(r[4] == label for r in data) == int(partial)
    assert sum(row[3] != "unknown" for row in data) == int(full) + int(partial)
    for row in data:
        assert row[0] == str(path)
        assert row[3] in ("number", "string", "boolean", "null", "undefined", "array", "record", "unknown")
        assert len(row) == 5 and row[4]
        assert (row[3] != "unknown") == (row[4] in (summary, label))
    return data


assert [row[3] for row in read(Path("tests/scalars.js"))] == [
    "number",
    "string",
    "boolean",
    "undefined",
    "unknown",
    "number",
]
assert read(Path("tests/twice.js"))[0][3] == "number"
with tempfile.TemporaryDirectory() as directory:
    case = Path(directory) / "direct.js"
    case.write_text("""
        function a() { return tag`text`; }
        const b = x => tag`text`;
        const c = x => `text${x}`;
        const d = x => ({value: x});
        const e = x => x ? [] : [x];
        function f(x) { while (x) { return 1; } return "a"; }
        const g = x => y => 1;
    """)
    assert [r[3] for r in read(case)] == [
        "unknown", "unknown", "string", "record", "array", "unknown", "number", "unknown"
    ], read(case)
    for setup, call, expected in [
        ("", "f(1)", "number"),
        ("var Math = other;", "f(1)", "unknown"),
        ("", "f(1); Math.min = custom", "unknown"),
        ("", "f(1); const m = Math", "unknown"),
        ("", "f(1); Math[key] = custom", "unknown"),
        ("", "f(1); f = other", "number"),
        ("", "f(1); consume(f)", "number"),
        ("", "f(1); f('str')", "number"),
    ]:
        case.write_text(setup + "var a = 1, f = x => Math.min(1, Math.max(x, 0)); " + call + ";")
        row = read(case)[0]
        assert row[3] == expected, (setup, call, row)
        assert (row[4] == "fully-typed") == (not setup and call == "f(1)"), row
    identity = "function f(x) { return x; } "
    for calls, expected in [
        ("f(1); f(2 + 3);", "number"),
        ("f('abc');", "string"),
        ("f(true);", "boolean"),
        ("f(null);", "null"),
        ("f(1); f('abc');", "unknown"),
        ("f(1); f();", "unknown"),
        ("f(1); f(2, 3);", "unknown"),
        ("f(1); use(f);", "unknown"),
        ("f(1); obj.method = f;", "unknown"),
        ("f(1); f = other;", "unknown"),
        ("f(1); export { f };", "unknown"),
        ("f(1); function other(f) { return f; }", "unknown"),
        ("f(1); eval(code);", "unknown"),
        ("nbb(1);", "unknown"),  # Same bucket as f.
        ("f(1); f(...args);", "unknown"),
        ("f(() => 3);", "unknown"),
        ("f((() => 3));", "unknown"),
        ("f(function() { return 1; });", "unknown"),
        ("f(123n);", "unknown"),
        ("f(1 /* comment */ < 2);", "unknown"),
        ("f(1 < 2);", "boolean"),
    ]:
        case.write_text(identity + calls)
        assert read(case)[0][3] == expected, (calls, read(case))
    for code in [
        "export " + identity + "f(1);",
        "export default " + identity + "f(1);",
        "function f(x) { return f(x); } f(1);",
        "function f(x) { return x++; } f(1);",
        "function f(x) { return x + y; } f(1);",
        "function f(x = 0) { return x; } f(1);",
        "function *f(x) { return x; } f(1);",
    ]:
        case.write_text(code)
        assert read(case)[0][3] == "unknown", (code, read(case))
    case.write_text("function f(x) { x = 's'; return x; } f(1);")
    assert read(case)[0][3] == "string"
print("Direct call inventory checks passed")
parameters = Path("tests/parameters.js")
code = parameters.read_bytes()
expected_calls = {
    "number": "order select forward scale outer sum right left reversed reverseTarget caller multiply literal",
    "string": "label",
    "boolean": "compare first second third noArgs",
    "unknown": "disagree arity extra leaked rest initial indirect cycle identity conflict mutual partner wrongArity asValue escaped",
}
cases = {
    name: result for result, names in expected_calls.items() for name in names.split()
}
for row in read(parameters):
    name = code[int(row[1]) : int(row[2])].split(b"(")[0].split()[1].decode()
    assert row[3] == cases.pop(name), (name, row)
assert not cases, cases
with tempfile.TemporaryDirectory() as directory:
    case = Path(directory) / "params.js"
    for count in (1, 2, 8, 16, 17):
        names = [f"a{i}" for i in range(count)]
        arguments = ["1"] * (count - 1) + ["true"]
        case.write_text(
            f"function f({','.join(names)}) {{ return {names[-1]}; }} f({','.join(arguments)});"
        )
        assert read(case)[0][3] == ("boolean" if count <= 16 else "unknown"), read(case)
    for count in (3, 25):
        functions = [f"function f{i}(x) {{ return f{i+1}(x); }}" for i in range(count)]
        functions.append(f"function f{count}(x) {{ return x; }}")
        for order in (functions, list(reversed(functions))):
            case.write_text("\n".join(order + ["f0(1);"]))
            rows = read(case)
            assert all(
                r[3] == "number" for r in rows
            ), rows
print("Argument order, arity, escapes and call chain checks passed")
arrays = read(Path("tests/typed_arrays.js"))
assert [r[3] for r in arrays] == [*["number"] * 3, *["unknown"] * 6], arrays
assert all(r[4] == "fully-typed" for r in arrays[:3])
assert read(Path("tests/typed_score.js"))[0][3:] == ["number", "fully-typed"]
with tempfile.TemporaryDirectory() as directory:
    case = Path(directory) / "shadow.js"
    for prefix in [
        "function Uint16Array(n) { return {}; }",
        "const Uint16Array = custom;",
        "globalThis.Uint16Array = custom;",
        "eval(code);",
        "import { Uint16Array } from './other.js';",
    ]:
        case.write_text(prefix + " function get(a) { return a[0]; } get(new Uint16Array(2));")
        assert read(case)[-1][3] == "unknown", (prefix, read(case))
print("Typed array lengths, bounds and constructor shadowing passed")
score = read(Path("tests/score.js"))
assert score[0][3:] == ["number", "fully-typed"], score
mixed = read(Path("tests/mixed.js"))
assert [r[3] for r in mixed] == [
    "number", "string", "null", *["unknown"] * 7,
], mixed
assert all(r[4] == "fully-typed" for r in mixed[:3])
print("Mixed argument order, shape, arity and escape checks passed")
fields = read(Path("tests/fields.js"))
expected_fields = {0: "number", 1: "boolean", 2: "number", 3: "string",
                   5: "number", 17: "number", 18: "number", 19: "boolean", 22: "boolean"}
assert len(fields) == 28, fields
for i, row in enumerate(fields):
    assert row[3] == expected_fields.get(i, "unknown"), (i, row)
    if i in expected_fields:
        assert row[4] == "fully-typed", row
with tempfile.TemporaryDirectory() as directory:
    case = Path(directory) / "constructor.js"
    for declaration, expected in [
        ("var z = 1, Pair = class {y=true;}, tail = 2;", "boolean"),
        ("const Pair = class Private {y=7;};", "number"),
        ("var A = class {y='a';}, Pair = class extends A {};", "string"),
        ("class A {y=1;} let Pair = class Child extends A {y=true;};", "boolean"),
        ("let Pair = class {y=true;}; Pair = other;", "unknown"),
        ("const Pair = class {y=true;}; escape(Pair);", "unknown"),
        ("const Pair = class extends Missing {y=true;};", "unknown"),
        ("function nested(){const Pair = class {y=true;};}", "unknown"),
    ]:
        case.write_text(declaration + " function get(){return new Pair().y;}")
        result = read(case)[-1]
        assert result[3] == expected, (declaration, result)
    for body, arguments, expected in [
        ("this.x = x; this.y = y;", "1, true", "boolean"),
        ("this.y = x; this.x = y;", "'s', true", "string"),
        ("this.y = 42; this.x = y;", "'s', true", "number"),
        ("this.x = x; this.y = y;", "1", "unknown"),
        ("this.x = x; this.y = y;", "1, other", "unknown"),
        ("this.y = x; this.y = y;", "1, true", "unknown"),
        ("this.y += x;", "1, true", "unknown"),
        ("this.y = x; escape(this);", "1, true", "unknown"),
        ("this.y = x; return other;", "1, true", "unknown"),
        ("this.__proto__ = x; this.y = y;", "1, true", "unknown"),
        ("this.y = x; this.read = y;", "1, true", "unknown"),
    ]:
        case.write_text(
            "class Pair { constructor(x,y) {" + body + "} read(){return this.y;} }"
            "class Child extends Pair {} "
            "function get(){return new Pair(" + arguments + ").read();}"
        )
        result = read(case)[-1]
        assert result[3] == expected, (body, arguments, result)
print("Instance fields, inheritance, constructor and fresh receiver checks passed")
forwarded = read(Path("tests/record_bindings.js"))
assert [r[3] for r in forwarded] == [
    "number", "number", "string", "string", *["unknown"] * 12,
], forwarded
assert all(r[4] == "fully-typed" for r in forwarded[:4]), forwarded
numeric = read(Path("tests/numeric_results.js"))
assert [r[3] for r in numeric] == [
    *["number"] * 4, *["unknown"] * 4, "number",
], numeric
assert all(r[4] == "result-only" for r in numeric if r[3] == "number")
print("Local record forwarding and independent numeric results passed")
records = read(Path("tests/record_shapes.js"))
assert [r[3] for r in records] == [
    "number", "string", *["unknown"] * 7, "boolean", *["unknown"] * 5,
    "string", "number", "number", *["unknown"] * 4,
], records
assert all(r[4] == "fully-typed" for r in records if r[3] != "unknown")
assert records[2][4] == "cannot infer missing record field"
for i in [3, 4, 14]:
    assert records[i][4] == "cannot infer closed record literal"
for i in [5, 6, 11, 12]:
    assert records[i][4].startswith("cannot infer record with mutation")
assert records[20][4] == "cannot infer array access within known length"
print("Nested records, repeated calls, mutation and escape checks passed")
arrows = read(Path("tests/arrows.js"))
assert [r[3] for r in arrows] == [
    *["number"] * 4,
    "string",
    "undefined",
    "unknown", "number", *["unknown"] * 7,
], arrows
assert arrows[6][-1] == "parameter types need direct call analysis"
assert arrows[8][-1] == arrows[9][-1] == "ambiguous binding or incompatible uses"
assert arrows[11][-1] == arrows[13][-1] == "async or generator result"
print("Const binding, arrow body, export and async checks passed")
independent = read(Path("tests/independent.js"))
assert [r[3] for r in independent] == [
    "boolean",
    "boolean",
    "string",
    "number",
    "undefined",
    "string",
    *["unknown"] * 7,
    "undefined",
    "boolean",
    "unknown",
    "unknown",
], independent
assert all(r[4] == "result-only" for r in independent if r[3] != "unknown")
assert read(Path("tests/twice.js"))[0][4] == "fully-typed"
print("Parameter-independent returns and call isolation passed")
results = read(Path("tests/results.js"))
assert all(r[4] == "result-only" for r in results[:8])
assert [r[3] for r in results] == [
    "string",
    "string",
    "string",
    "boolean",
    "boolean",
    "boolean",
    "string",
    "undefined",
    *["unknown"] * 3,
    "string",
    *["unknown"] * 5,
    "boolean",
], results
flow = Path("tests/flow.js")
source = flow.read_bytes()
expected = {
    "number": "choose both count sum skip local same loopExit guardedReturn scoped",
    "boolean": "stable",
    "cannot infer a single type across control-flow paths": "mismatch exit partial badLoop ternary logical repeat changedCounter mixedReturns different nested",
    "binding type unresolved": "hidden control loopScope",
    "cannot infer local declaration or assignment": "compound",
}
by_name = {name: tag for tag, names in expected.items() for name in names.split()}
for row in read(flow):
    text = source[int(row[1]) : int(row[2])]
    assert text.startswith(b"function ") and text.endswith(b"}"), text
    name = text[9 : text.index(b"(")].decode()
    assert (row[-1] if row[3] == "unknown" else row[3]) == by_name.pop(name), row
assert not by_name, by_name
print("Control-flow inventory checks passed")
locals_rows = read(Path("tests/locals.js"))
assert all(r[4] == "fully-typed" for r in locals_rows[:5])
assert [r[3] for r in locals_rows] == [
    "number",
    "number",
    "string",
    "undefined",
    "number",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
]
methods = read(Path("tests/receivers.js"))
assert methods[3][4].endswith("for this.value")
assert [r[3] for r in methods] == [
    "boolean",
    "number",
    "number",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
    "unknown",
]
baseline = {}
if args.baseline:
    baseline = {
        Path(f["file"]).resolve(): f
        for f in json.loads(args.baseline.read_text())["files"]
    }
print("file fully-typed result-only total")
typed = total = complete = 0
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
        assert unknown <= Counter(g["functionLine"] for g in old["issues"]), path
        assert known >= old["typed"] and len(rows) == old["functions"], path
    full = sum(r[4] == "fully-typed" for r in rows)
    complete += full
    print(path.name, full, known - full, len(rows))
    total += len(rows)
    typed += known
print("total", complete, typed - complete, total)
