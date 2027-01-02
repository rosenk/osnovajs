"""Check parameter facts that cross explicit named imports."""
from pathlib import Path
import itertools
import re
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O")


def rows(folder, files, order=None):
    """Map each file to its functions: result, class and parameter kinds."""
    for name, source in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
    paths = [Path(folder) / name for name in (order or files)]
    text = subprocess.run(["target/osnovajs", "--project-types", *paths], check=True,
                          capture_output=True, text=True, timeout=60).stdout
    found = {name: [] for name in files}
    for line in text.splitlines():
        row = line.split("\t")
        if row[0] == "fully-typed":
            continue
        name = str(Path(row[0]).relative_to(folder))
        kinds = dict(part.split("=") for part in row[4:] if "=" in part)
        found[name].append((row[3], row[4] == "fully-typed", kinds))
    return found


def check(files, expected, name="a.js"):
    """Compare the first function of a file in every order of the files."""
    source = files[name]
    with tempfile.TemporaryDirectory() as folder:
        first = rows(folder, files)
        # Six orders of a positive case cover each place of the provider.
        orders = list(itertools.permutations(files))[:6] if expected != NOTHING else [list(files)[::-1]]
        for order in orders:
            assert rows(folder, files, order) == first, (files, order)
    result, full, kinds = first[name][0]
    names = {re.match(r"\w+", source[int(at):])[0]: kind for at, kind in kinds.items()}
    assert (result, full, names) == expected, (files, first)


ID = "export function f(x) { return x; }"
NUMBER = ("number", True, {"x": "number"})
NOTHING = ("unknown", False, {})

for label, files, expected in [
    ("direct", {"a.js": ID, "b.js": "import {f} from './a.js'; f(1);"}, NUMBER),
    ("import alias", {"a.js": ID, "b.js": "import {f as g} from './a.js'; g(1);"}, NUMBER),
    ("export alias", {"a.js": "function f(x) { return x; } export {f as g};",
                      "b.js": "import {g as h} from './a.js'; h(1);"}, NUMBER),
    ("plain export list", {"a.js": "function f(x) { return x; } export {f};",
                           "b.js": "import {f} from './a.js'; f(1);"}, NUMBER),
    ("default as a name", {"a.js": "function f(x) { return x; } export {f as default};",
                           "b.js": "import {default as f} from './a.js'; f(1);"}, NUMBER),
    ("constant arrow", {"a.js": "export const f = x => x;",
                        "b.js": "import {f} from './a.js'; f(1);"}, NUMBER),
    ("listed arrow", {"a.js": "const f = x => x; export {f};",
                      "b.js": "import {f} from './a.js'; f(1);"}, NUMBER),
    ("local call agrees", {"a.js": ID + " f(2);", "b.js": "import {f} from './a.js'; f(1);"}, NUMBER),
    ("import without a call", {"a.js": ID + " f(2);", "b.js": "import {f} from './a.js';"}, NUMBER),
    ("effect import", {"a.js": ID, "b.js": "import {f} from './a.js'; f(1);", "c.js": "import './a.js';"}, NUMBER),
    ("nested caller", {"a.js": ID, "b.js": "import {f} from './a.js'; function g() { { return f(1); } }"}, NUMBER),
    ("shadowed by a parameter", {"a.js": ID, "b.js": "import {f} from './a.js'; f(1); function g(f) { f('s'); }"}, NUMBER),
    ("shadowed in a block", {"a.js": ID, "b.js": "import {f} from './a.js'; f(1); { const f = y => y; f('s'); }"}, NUMBER),
    ("positions", {"a.js": "export function f(x, y) { return x; }",
                   "b.js": "import {f} from './a.js'; f(1, true);",
                   "c.js": "import {f} from './a.js'; f(2, 's');"}, ("number", False, {"x": "number"})),
    ("unknown position", {"a.js": "export function f(x, y) { return y; }",
                          "b.js": "import {f} from './a.js'; f(other, true);"}, ("boolean", False, {"y": "boolean"})),
    ("containers", {"a.js": "export function f(x, y) { return 1; }",
                    "b.js": "import {f} from './a.js'; f([1], {z: 2});"},
     ("number", False, {"x": "array", "y": "record"})),
    ("two public names", {"a.js": "function f(x) { return x; } export {f as g, f as h};",
                          "b.js": "import {g} from './a.js'; g(1);",
                          "c.js": "import {h} from './a.js'; h(2);"}, NUMBER),
    ("same name elsewhere", {"a.js": ID, "b.js": "import {f} from './a.js'; f(1);",
                             "c.js": "export function f(x) { return x; }",
                             "d.js": "import {f} from './c.js'; f('s');"}, NUMBER),
]:
    check(files, expected)
print("Aliases, shadowing, separate positions and file orders passed")

GOOD = "import {f} from './a.js'; f(1);"
for label, other in [
    ("conflict", "import {f} from './a.js'; f('s');"),
    ("missing argument", "import {f} from './a.js'; f();"),
    ("extra argument", "import {f} from './a.js'; f(1, 2);"),
    ("spread", "import {f} from './a.js'; f(...values);"),
    ("unknown argument", "import {f} from './a.js'; f(other);"),
    ("value", "import {f} from './a.js'; consume(f);"),
    ("callback", "import {f} from './a.js'; ['s'].map(f);"),
    ("property", "import {f} from './a.js'; f.call(null, 's');"),
    ("shorthand", "import {f} from './a.js'; consume({f});"),
    ("constructor", "import {f} from './a.js'; new f('s');"),
    ("template tag", "import {f} from './a.js'; f`s`;"),
    ("local name", "import {f} from './a.js'; const g = f; g('s');"),
    ("captured", "import {f} from './a.js'; function g() { return () => f('s'); }"),
    ("exported again", "import {f} from './a.js'; export {f};"),
    ("forwarded export", "export {f} from './a.js';"),
    ("renamed forward", "export {f as g} from './a.js';"),
    ("export star", "export * from './a.js';"),
    ("export namespace", "export * as ns from './a.js';"),
    ("namespace", "import * as ns from './a.js'; ns.f('s');"),
    ("default import", "import d from './a.js'; d('s');"),
    ("mixed import", "import d, {f} from './a.js'; f('s');"),
    ("dynamic import", "import('./a.js').then(m => m.f('s'));"),
    ("computed import", "import('./' + name).then(m => m.f('s'));"),
    ("template import", "import(`./${name}`).then(m => m.f('s'));"),
    ("worker", "new Worker(new URL('./a.js', import.meta.url));"),
    ("evaluated code", "eval(code);"),
    ("other spelling of the path", "import {f} from './x/../a.js'; f('s');"),
    ("query", "import {f} from './a.js?two'; f('s');"),
    ("absolute path", "import * as ns from '/src/a.js'; ns.f('s');"),
    ("package with the name", "import {f} from 'pkg'; f('s');"),
    ("string name", "import {'f' as g} from './a.js'; g('s');"),
    ("attributes", "import {f} from './a.js' with {type: 'x'}; f('s');"),
]:
    try:
        check({"a.js": ID, "b.js": GOOD, "c.js": other}, NOTHING)
    except AssertionError as error:
        raise AssertionError(label) from error
print("Conflicts, arity, escapes, other import forms and unresolved paths passed")

for label, files in [
    ("no importer", {"a.js": ID + " f(1);"}),
    ("importer outside the list", {"a.js": "function f(x) { return x; } export {f}; f(1);"}),
    ("local conflict", {"a.js": ID + " f('s');", "b.js": GOOD}),
    ("local escape", {"a.js": ID + " consume(f);", "b.js": GOOD}),
    ("reassigned", {"a.js": "function f(x) { return x; } export {f}; f = other;", "b.js": GOOD}),
    ("one open name", {"a.js": "function f(x) { return x; } export {f, f as g};", "b.js": GOOD}),
    ("conflict between names", {"a.js": "function f(x) { return x; } export {f, f as g};", "b.js": GOOD,
                                "c.js": "import {g} from './a.js'; g('s');"}),
    ("default export", {"a.js": "export default function f(x) { return x; }", "b.js": GOOD}),
    ("missing export", {"a.js": "function f(x) { return x; }", "b.js": GOOD}),
    ("default value", {"a.js": "export function f(x = 's') { return x; }", "b.js": GOOD}),
    ("inner name", {"a.js": "export const f = function g(x) { g('s'); return x; };", "b.js": GOOD}),
    ("rest", {"a.js": "export function f(...x) { return x; }", "b.js": GOOD}),
    ("missing provider", {"a.js": ID, "b.js": "import {f} from './z.js'; f(1);"}),
]:
    try:
        check(files, NOTHING)
    except AssertionError as error:
        raise AssertionError(label) from error
print("Open exports, local conflicts and unsupported declarations passed")

# A cycle alone proves nothing. A first call from outside does not prove the
# value that the cycle returns to itself either.
CYCLE = {"a.js": "import {g} from './b.js'; export function f(x) { return g(x); }",
         "b.js": "import {f} from './a.js'; export function g(x) { return f(x); }"}
check(CYCLE, NOTHING)
check(CYCLE, NOTHING, "b.js")
check({**CYCLE, "c.js": "import {f} from './a.js'; f(1);"}, NOTHING)
# A numeric step is a number for any operand, so this cycle has evidence.
check({"a.js": "import {g} from './b.js'; export function f(x) { g(x - 1); return x; }",
       "b.js": "import {f} from './a.js'; export function g(y) { f(y * 2); }",
       "c.js": "import {f} from './a.js'; f(1);"}, NUMBER)
print("Cycles with and without evidence passed")

# Parameter and result facts alternate over more modules than rounds.
chain = {"m0.js": "export function f0(x) { return x; }"}
for n in range(1, 31):
    chain[f"m{n}.js"] = (f"import {{f{n - 1}}} from './m{n - 1}.js'; "
                         f"export function f{n}(x) {{ return f{n - 1}(x); }}")
chain["m31.js"] = "import {f30} from './m30.js'; export function top() { return f30(1); }"
with tempfile.TemporaryDirectory() as folder:
    forward = rows(folder, chain)
    assert rows(folder, chain, list(chain)[::-1]) == forward
    for name, found in forward.items():
        assert found[0][0] == "number" and (name == "m31.js" or list(found[0][2].values()) == ["number"]), (name, found)
print("A chain through 32 modules converged in both directions")

# A second copy of a path and a path outside the folder add no false fact.
with tempfile.TemporaryDirectory() as folder:
    files = {"lib/a.js": ID, "lib/b.js": GOOD, "c.js": "import {f} from './lib/a.js'; f(2);"}
    assert rows(folder, files)["lib/a.js"] == [("number", True, {"18": "number"})]
    files["d/e.js"] = "import {f} from '../lib/a.js'; f(2);"
    assert rows(folder, files)["lib/a.js"] == [("unknown", False, {})]
print("Subfolders and parent paths passed")

# These pairs start at slot 49479 when a.js precedes b.js.
pair = {
    "a.js": "export function f5(x) { return x; }",
    "b.js": "export function f840(x) { return x; }",
    "main.js": "import {f5} from './a.js'; import {f840} from './b.js'; f5(1); f840('v');",
}
check(pair, NUMBER)
check(pair, ("string", True, {"x": "string"}), "b.js")
for spec in ("./%61.mjs", r"./\x61.mjs", "./a.mjs ", "./a\t.mjs"):
    aliases = {"a.mjs": ID, "main.mjs": f"""
        import {{f}} from './a.mjs';
        import * as other from '{spec}';
        f(1); other.f('s');
    """}
    check(aliases, NOTHING, "a.mjs")
    check({**aliases, "%61.mjs": "export const n = 1;"}, NOTHING, "a.mjs")
    check({"a.mjs": ID, "main.mjs": f"""
        import {{f}} from './a.mjs';
        f(1); import('{spec}').then(other => other.f('s'));
    """}, NOTHING, "a.mjs")
    check({"a.mjs": ID + " export default 0;", "main.mjs": f"""
        import {{f}} from './a.mjs';
        import d, * as ns from /* path */ '{spec}';
        f(1); ns.f('s');
    """}, NOTHING, "a.mjs")
check({"a.js": ID, "b.js": "import {f} from './a.js'; const note = 'two words'; f(1);"}, NUMBER)
print("Colliding module keys and encoded namespace aliases passed")
