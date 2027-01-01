"""Check binding identity and the fixed point across explicit JS modules."""
from pathlib import Path
import subprocess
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
