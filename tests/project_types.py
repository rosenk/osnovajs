"""Check binding identity and the fixed point across explicit JS modules."""
from pathlib import Path
import subprocess
import struct
import tempfile

if not __debug__:
    raise RuntimeError("run without -O")


def project(paths):
    rows = subprocess.check_output(["target/osnovajs", "--project-types", *paths], text=True)
    found = {p.name: [] for p in paths}
    summaries = 0
    for line in rows.splitlines():
        row = line.split("\t")
        if row[0] == "fully-typed":
            summaries += 1
        else:
            found[Path(row[0]).name].append(row[3])
    assert summaries == len(paths), rows
    return found


with tempfile.TemporaryDirectory() as d:
    files = {
        "a.js": "function f(){return 2;} export {f as count};",
        "b.js": "import {count as size} from './a.js'; export function total(){return size();}",
        "c.js": "import {total} from './b.js'; function read(){return total();}",
        "d.js": "export function count(){return 's';}",
        "e.js": "import {count} from './d.js'; function read(){return count();}",
        "f.js": "import {count} from './missing.js'; function read(){return count();}",
        "g.js": "import {count} from './a.js'; function read(count){return count();}",
        "h.js": "import {j} from './j.js'; export function h(){return j();}",
        "j.js": "import {h} from './h.js'; export function j(){return h();}",
        "k.js": "function f(){return 2;} f = other; export {f};",
        "l.js": "import {f} from './k.js'; function read(){return f();}",
        "n.js": "const value = 2; function get(){return value;}",
    }
    paths = []
    for name, source in files.items():
        path = Path(d) / name
        path.write_text(source)
        paths.append(path)
    forward = project(paths)
    assert project(paths[::-1]) == forward, forward
    for name, row in forward.items():
        expected = "number" if name[0] in "abckn" else "string" if name[0] in "de" else "unknown"
        assert row == [expected], (name, row, expected)
    provider = Path(d) / "pair.js"
    caller = Path(d) / "consumer.js"
    provider.write_text(
        "class Pair {constructor(x,y){this.x=x;this.y=y;}}"
        "export function get(){return new Pair(1,true).y;}"
    )
    caller.write_text("import {get} from './pair.js'; function read(){return get();}")
    for order in [[caller, provider], [provider, caller]]:
        assert project(order) == {"pair.js": ["unknown", "boolean"], "consumer.js": ["boolean"]}
    assert project([paths[2]]) == {"c.js": ["unknown"]}
print("Named imports, aliases, cycles, mutation, shadowing and order passed")

with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "params.js"
    for calls, expected in [
        ("f(1, external); f(2, false);", ["11=number"]),
        ("f(2, false); f(1, external);", ["11=number"]),
        ("f(2, false); f('s', true);", ["14=boolean"]),
        ("f(2, false); f('s', 4);", []),
        ("f(2, false); f(1);", []),
        ("f(2, false); consume(f);", []),
        ("f(2, false); f = other;", []),
        ("f(2, false); f(...args);", []),
        ("f(2, false); export {f};", []),
        ("f([2], {x: 1});", ["11=array", "14=record"]),
    ]:
        path.write_text("function f(x, y) { return x; } " + calls)
        row = subprocess.check_output(
            ["target/osnovajs", "--project-types", path], text=True
        ).splitlines()[0].split("\t")
        assert row[5:] == expected, (calls, row)
print("Independent parameter positions, escape, arity and spread checks passed")


def facts(source):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "context.js"
        path.write_text(source)
        rows = subprocess.check_output(
            ["target/osnovajs", "--project-types", path], text=True
        ).splitlines()[:-1]
        return [r.split("\t")[3:] for r in rows]


for source, expected in [
    ("[1,2].map(x => x*2)", ["number"]),
    ("['a','b'].forEach((x,i) => x+i)", ["string", "number"]),
    ("[1,2].sort((a,b) => a-b)", ["number", "number"]),
    ("[1,2].filter(x => x>0)", ["number"]),
    ("function f(x){return x;} [1,2].map(f); f(3)", ["number"]),
    ("function f(x){return x;} [1,2].map(f); f('s')", []),
    ("function f(x){return x;} f('s'); [1,2].map(f)", []),
    ("function f(x){return x;} [1,2].map(f); consume(f)", []),
    ("function f(x){return x;} requestAnimationFrame(f)", ["number"]),
    ("const requestAnimationFrame=other; requestAnimationFrame(x=>x)", []),
    ("[1,'s'].map(x=>x)", []),
    ("obj.map(x=>x)", []),
    ("[1, ...xs].map(x=>x)", []),
]:
    row = facts(source)[0]
    assert [entry.split("=")[1] for entry in row[2:]] == expected, (source, row)
    if expected:
        assert row[1] == "fully-typed", (source, row)

for declaration, calls, expected in [
    ("class P { x=2; scale(n){return n*this.x;} }", "new P().scale(1)", True),
    ("class Base { x=2; } class P extends Base { scale(n){return n*this.x;} }",
     "new P().scale(1)", True),
    ("class P { constructor(x){this.x=x;} scale(n){return n+this.x;} }",
     "new P(2).scale(3)", True),
    ("class P { constructor(x){this.x=x;} scale(n){return n+this.x;} }",
     "new P(2).scale(3); new P('s').scale(3)", False),
    ("class P { x=2; scale(n){return n+this.x;} }",
     "new P().scale(1); new P().scale('s')", False),
    ("class P { x=2; scale(n){return n+this.x;} }",
     "new P().scale(1); consume(new P())", False),
    ("class P { x=2; scale(n){return n+this.x;} }",
     "new P().scale(1); consume(P)", False),
]:
    row = facts(declaration + calls)[-1]
    assert (row[1] == "fully-typed") == expected, (declaration, calls, row)
    assert (row[2:] == [str(declaration.index("(n)") + 1) + "=number"]) == expected, row
print("Callback and fresh method receivers passed")

for calls, expected in [
    ("read(new Point(1));", "number"),
    ("read(new Point(1)); read(new Point(3));", "number"),
    ("read(new Point(1)); read(new Point('x'));", "unknown"),
    ("read(new Point(1)); read(new Other());", None),
    ("read(new Point(1)); consume(read);", None),
    ("read(new Point(1)); read(other);", None),
]:
    src = ("class Point {constructor(x){this.x=x;}} class Other {x=2;} "
           "function read(p){return p.x;} " + calls)
    row = facts(src)[1]
    assert row[2:] == ([] if expected is None else [str(src.index("(p)") + 1) + "=class:Point"]), row
    assert row[0] == (expected or "unknown"), (calls, row)
print("Nominal arguments, conflicting constructors and escaped functions passed")

for body, expected in [
    ("const n=4, b=n; return choose(b);", "number"),
    ("const n='x', b=n; return choose(b);", "string"),
    ("let n=4, b=n; b=external; return choose(b);", "unknown"),
    ("{const n=4;} return choose(n);", "unknown"),
    ("const n=4, b=()=>n; return choose(b);", "unknown"),
]:
    rows = facts("function choose(x){return x;} function compute(){" + body + "}")
    assert rows[0][0] == expected, (body, rows)
print("Local initializer edges into direct calls passed")

for src, expected in [
    ("/** @param {number} x */ function id(x){return x;}", "number"),
    ("/** @param {number} other */ function id(x){return x;}", "unknown"),
    ("/** @param {number|string} x */ function id(x){return x;}", "unknown"),
    ("/** @param {number} x */ const n=1; function id(x){return x;}", "unknown"),
    ("/** @return {number} */ function id(){return external();}", "number"),
    ("class A {constructor(){/** @type {number} */ this.x=other;} get(){return this.x;}}", "number"),
    ("class A {constructor(){/** @type {number} */ this.x=other;} set(){this.x='s';} get(){return this.x;}}", "unknown"),
    ("class A {constructor(){/** @type {number} */ this.x=other;}} class B {get(){return this.x;}}", "unknown"),
    ("const x=1; function f(flag){if(flag){var x='s';}return x;}", "unknown"),
    ("const x=1; function f(flag){if(flag){let x='s';}return x;}", "number"),
    ("let y=1; function mutate(){((y))='s';} function read(){return y;}", "unknown"),
    ("function outer(){const n=4; function read(){return n;}}", "number"),
]:
    rows = facts(src)
    row = rows[0] if src.startswith("function outer") else rows[-1]
    assert row[0] == expected, (src, rows)

with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "conflict.js"
    p.write_text('/** @param {number} x */\nfunction id(x) { return x; }\nid(1);\nid("bad");')
    test = subprocess.run(["target/osnovajs", "--project-types", p], capture_output=True,
                          text=True, check=True)
    assert "warning[contract]" in test.stderr and "unknown" in test.stdout
    assert "conflict.js:4:4" in test.stderr and "conflict.js:2:13" in test.stderr
print("Lexical captures and documented parameter, property and return contracts passed")

for src, expected in [
    ("function f(x){return Math.expm1(x);}", "number"),
    ("const {expm1:m}=Math;function f(x){return m(x);}", "number"),
    ("function f(Math){return Math.expm1(1);}", "unknown"),
    ("function f(x){return Math.expm1(x);} Math.expm1=other;", "unknown"),
    ("var {sin:s,max,PI:pi}=Math;function f(x){return s(x)+max(x,pi);}", "number"),
    ("const {PI:p}=Math;function f(){return p;}", "number"),
    ("const {sin:s}=Math;function f(s){return s(1);}", "unknown"),
    ("let {sin:s}=Math;function f(){return s(1);} (s)=other;", "unknown"),
    ("let {sin:s}=Math;function f(){return s(1);} function change(){s=other;}", "unknown"),
    ("const {sin:s}=other;function f(){return s(1);}", "unknown"),
    ("const {sin:s}=Math;function f(){return s.call(null,1);}", "unknown"),
    ("const {sin:s}=Math;function f(){return s(1);} Math.sin=other;", "unknown"),
    ("const Math=other;const {sin:s}=Math;function f(){return s(1);}", "unknown"),
    ("const {[sin]:s}=Math;function f(){return s(1);}", "unknown"),
    ("const {sin:s}=Math;function f(){return s(1);} function g(s){return s();}", "number"),
]:
    row = facts(src)[0]
    assert row[0] == expected, (src, row)
print("Math aliases, shadowing, receiver identity and writes passed")


def expression_tags(source, text):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "expressions.js"
        path.write_text(source)
        nodes = subprocess.check_output(["target/osnovajs", "--nodes", path])
        tags = subprocess.check_output(["target/osnovajs", "--expression-types", path])
        return [tag for (kind, a, b, _), tag in zip(struct.iter_unpack("<4I", nodes), tags, strict=True)
                if kind in (2, 30) and source[a:b] == text]


for initial, body, expected in [
    ("0", "", 1),
    ("0", "function mutate(){i=other;}", 0),
    ("0", "i+=1;", 0),
    ("0", "i=external;", 0),
    ("0", "{let i=0;i=other;}", 1),
    ("external", "", 0),
    ("0n", "", 0),
]:
    for step in ("i++", "--i"):
        src = f"for(let i={initial};i<10;{step}){{consume(i);{body}}}"
        assert expression_tags(src, step) == [expected], src
        assert expression_tags(src, "i")[:3] == [expected] * 3, src
assert expression_tags("use(undefined);", "undefined") == [5]
assert expression_tags("function f(undefined){use(undefined);}", "undefined") == [0]
assert expression_tags("use(undefined);eval(code);", "undefined") == [0]
print("Numeric loop updates and global undefined checks passed")

scoped = facts("function a(){function f(x){return x;}return f(1);}"
               "function b(){function f(x){return x;}return f('a');}")
assert [r[0] for r in scoped[::2]] == ["number", "string"], scoped
assert [r[-1].split("=")[-1] for r in scoped[::2]] == ["number", "string"], scoped
for declaration, uses, expected in [
    ("const f=x=>x;", "f(1);", "number"),
    ("function f(x){return x;}", "f(1);f('s');", "unknown"),
    ("function f(x){return x;}", "consume(f);f(1);", "unknown"),
    ("function f(x){return x;}", "f(1);f=other;", "unknown"),
    ("function f(x){return x;}", "f(1);f(...values);", "unknown"),
    ("function f(x){return x;}", "f(1);f();", "unknown"),
    ("function f(x){return x;}", "f(1);f.call(obj,'a');", "unknown"),
    ("function f(x){return x;}", "f(1);eval(code);", "unknown"),
]:
    row = facts("function outer(){" + declaration + uses + "}")[0]
    assert row[0] == expected, (declaration, uses, row)
print("Nested direct calls, separate bindings, escapes and inconsistent arity passed")
row = facts('function wrap(){function f(x,y){return x;} f(1,true); f(2,"s");}')[0]
assert row[0] == "number" and row[2:] == ["27=number"], row
early = facts('function early(){g("str");function g(x){return x;}g(1);}')
assert early[0][0] == "unknown", early
private = facts("function named(){const f=function g(x){return x;}; g(1);}")
assert private[0][0] == "unknown", private
