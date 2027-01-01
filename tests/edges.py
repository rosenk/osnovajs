from pathlib import Path
import struct
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")
tmp = tempfile.TemporaryDirectory()
p = Path(tmp.name) / "edge.js"
source = b"const A = class extends Base {}, B = class Inner extends A {};"
p.write_bytes(source)
nodes = list(struct.iter_unpack(
    "<4I", subprocess.check_output(["target/osnovajs", "--nodes", p])
))
assert [source[a:b] for k, a, b, _ in nodes if k == 8] == [b"A", b"B", b"Inner"]
assert [source[a:b] for k, a, b, _ in nodes if k == 2] == [b"Base", b"A"]
print("Named and anonymous class expression bindings passed")
for src, msg in [
    (b" " * 2097153, b"sourceBytes"),
    (b"(" * 1025, b"nesting capacity"),
    (b";" * 262145, b"token capacity"),
    (b"a." * 131071 + b"a.a", b"token capacity"),
    (b"var a;" * 87381 + b"a", b"nodeCount"),
    (b"!" * 1025 + b"a", b"operatorDepth"),
    (b"\n" * 3000 + b"/*", b":3001:1"),
    (b" " * 2097151 + b")", b":1:2097152"),
]:
    p.write_bytes(src)
    r = subprocess.run(["target/osnovajs", "--nodes", p], capture_output=True)
    assert r.returncode and not r.stdout and msg in r.stderr, (msg, r.stderr[:180])
print("8 capacity/position checks passed")
for bad in [
    "console.log(1 + );",
    "console.log(1 ++ 2);",
    "console.log(1];",
    "console.log(/*",
    "console.log(9007199254740991+1);",
]:
    p.write_text(bad)
    out = p.with_suffix(".osnc")
    assert not out.exists()
    r = subprocess.run(["target/osnovajs", p, out], capture_output=True)
    assert (
        r.returncode
        and not out.exists()
        and b"edge.js:1:" in r.stderr
        and b"^" in r.stderr
    )
print("5 invalid programs rejected without output")
p.write_bytes(b"!" + b"a." * 131070 + b"a")
assert len(subprocess.check_output(["target/osnovajs", "--nodes", p])) == 4194304
print("exact capacity passed")

# The binary stream stays in the same postorder as --nodes, including
# non-expression records. Scope, mutation and property keys are distinct.
source = (
    b"const x=1; const y=x; const z=y+2; "
    b"function inside(){const x='s'; return x;} "
    b"let a=2; a='other'; const result=a; "
    b"const obj={'color': 2, flag: true, nested:{foo:3}}; "
    b"const add = (n) => n+1; add(2);"
)
p.write_bytes(source)
nodes = list(struct.iter_unpack(
    "<4I", subprocess.check_output(["target/osnovajs", "--nodes", p])
))
tags = subprocess.check_output(
    ["target/osnovajs", "--expression-types", p], env={"PATH": ""}
)
assert len(nodes) == len(tags)


def expression_tags(kind, text):
    return [t for (k, a, b, _), t in zip(nodes, tags, strict=True)
            if k == kind and source[a:b] == text]


assert expression_tags(2, b"x") == [1, 2]
assert expression_tags(26, b"y+2") == [1]
assert expression_tags(2, b"a") == [0, 0]
assert expression_tags(27, b"a='other'") == [2]
assert expression_tags(10, b"'color'") == [1]
assert expression_tags(3, b"flag") == [3]
assert expression_tags(3, b"nested") == [24]
assert expression_tags(2, b"add") == [25]
print("Postorder expression tags, scope, mutation and property bindings passed")
