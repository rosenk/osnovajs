"""Check report facts for direct members of the global Number."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import itertools
import struct
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O")

METHODS = ["isFinite", "isInteger", "isNaN", "isSafeInteger"]
THREADS = 4
CONSTANTS = ["MAX_SAFE_INTEGER", "MIN_SAFE_INTEGER"]


def results(files, order=None):
    """Map each file to the result and coverage columns of its functions."""
    with tempfile.TemporaryDirectory() as folder:
        for name, source in files.items():
            (Path(folder) / name).write_text(source)
        paths = [Path(folder) / name for name in (order or files)]
        text = subprocess.run(["target/osnovajs", "--project-types", *paths], check=True,
                              capture_output=True, text=True, timeout=60).stdout
    found = {name: [] for name in files}
    for line in text.splitlines():
        row = line.split("\t")
        if row[0] != "fully-typed":
            found[Path(row[0]).name].append(row[3:])
    return found


def first(source):
    return results({"a.js": source})["a.js"][0]


def each(check, cases):
    """Run independent cases together. A failure stops the test."""
    with ThreadPoolExecutor(THREADS) as pool:
        list(pool.map(check, cases))


def tags(source, text):
    """Return the expression byte of each node with this text, outer node last."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "a.js"
        path.write_text(source)
        nodes = subprocess.check_output(["target/osnovajs", "--nodes", path])
        kinds = subprocess.check_output(["target/osnovajs", "--expression-types", path])
    return [tag for (_, a, b, _), tag in zip(struct.iter_unpack("<4I", nodes), kinds, strict=True)
            if source.encode()[a:b] == text.encode()]


def check_method(name):
    assert first(f"function f(){{return Number.{name}(2);}}") == ["boolean", "fully-typed"], name
    # The result is known, but the argument is not.
    assert first(f"function f(x){{return Number.{name}(x);}}") == ["boolean", "result-only"], name
    source = f"use(Number.{name}(x));"
    assert tags(source, f"Number.{name}(x)") == [3], name
    assert tags(source, f"Number.{name}") == [25], name


def check_constant(name):
    assert first(f"function f(){{return Number.{name};}}") == ["number", "fully-typed"], name
    assert tags(f"use(Number.{name});", f"Number.{name}") == [1], name


def check_result(case):
    source, expected = case
    assert first(source)[0] == expected, (source, first(source))


each(check_method, METHODS)
each(check_constant, CONSTANTS)
print("Direct methods and constants passed")

each(check_result, [
    ("function f(){return Number.isInteger();}", "boolean"),
    ("function f(...a){return Number.isInteger(...a);}", "boolean"),
    ("function f(x){return Number /* a */ . /* b */ isNaN(x);}", "boolean"),
    ("function f(x){return Number.isFinite(x) ? x + 's' : 'none';}", "string"),
    ("function f(x){return Number.isFinite(x) && Number.isInteger(x);}", "boolean"),
    ("function f(x){if(Number.isNaN(x)) return 1; return Number.MAX_SAFE_INTEGER;}", "number"),
    ("function f(){return -Number.MIN_SAFE_INTEGER + 1;}", "number"),
    ("function f(){const n=Number.MAX_SAFE_INTEGER; return n;}", "number"),
    ("const n=Number.MAX_SAFE_INTEGER; function f(){return n;}", "number"),
    ("function f(x){return x;} f(Number.isInteger(1)); f(true);", "boolean"),
    ("class A{f(x){return Number.isSafeInteger(x);}}", "boolean"),
    ("const f=x=>Number.isSafeInteger(x);", "boolean"),
    # The same facts stay available next to an unproven Math.
    ("function f(x){return Number.isNaN(x);} Math.sin=other;", "boolean"),
])
print("Arguments, conditions and local data flow passed")

USES = "function f(x){return Number.isInteger(x);} function h(){return Number.MAX_SAFE_INTEGER;} "
KNOWN = [["boolean", "result-only"], ["number", "fully-typed"]]


def check_harmless(rest):
    assert results({"a.js": USES + rest})["a.js"][:2] == KNOWN, rest
    assert results({"a.js": USES, "b.js": rest})["a.js"] == KNOWN, rest


def check_hidden(text):
    # A function of the added text can precede the checked ones.
    rows = results({"a.js": text})["a.js"]
    assert len(rows) >= 2 and all(row[0] not in ("boolean", "number") for row in rows), (text, rows)


def check_write(rest):
    check_hidden(USES + rest)
    check_hidden(rest + " " + USES)
    files = {"a.js": USES, "b.js": rest}
    for order in [["a.js", "b.js"], ["b.js", "a.js"]]:
        rows = results(files, order)["a.js"]
        assert len(rows) == 2 and all(row[0] == "unknown" for row in rows), (rest, order, rows)


def check_shadow(rest):
    check_hidden(USES + rest)
    check_hidden(rest + " " + USES)
    # The other module still sees the global value.
    for order in [["a.js", "b.js"], ["b.js", "a.js"]]:
        assert results({"a.js": USES, "b.js": rest}, order)["a.js"] == KNOWN, (rest, order)


# Other uses read from Number or from the global object on the spot.
each(check_harmless, [
    "Number(x);", "new Number(x);", "x.constructor===Number;", "x instanceof Number;", "typeof Number;",
    "Number.parseFloat(x)+Number.EPSILON;", "xs.every(Number.isInteger);", "const g=Number.isInteger;",
    "Number.isInteger.call(null,1);", "const {isInteger,isNaN:n}=Number;", "const {isInteger:g=other}=xs;",
    "typeof window;", "globalThis.AudioContext;", "window.testRide={};", "new x.constructor(1);",
    "x.constructor.name;", "switch(x.constructor){}", "class B{constructor(){} isNaN(x){return x;}}",
    "x.isInteger(1);", "y=x.isInteger;", "[Number.isInteger].length;", "for(const g of [Number.isInteger]){}",
    "xs[Number.MAX_SAFE_INTEGER]=1;", "y={a:[Number.isInteger]};", "[y=Number.isNaN]=xs;", "// Number.isInteger = other",
])
each(check_harmless, [
    "function make(x){const C=x.constructor;return new C(2);}",
    "function make(x){let C;C=x.constructor;return new C(2);}",
    "function make(xs){let C,n=2;for(let x of xs){if((C===void 0&&(C=x.data.constructor),C!==x.data.constructor))return null;}return new C(n);}",
])
print("Harmless reads passed")

# Each of these can change Number or hide what happens to it. The use can
# come first, last or in another module.
WRITES = [
    "function make(x){const C=x.constructor; C.isFinite=other;}",
    "function make(x){let C; C=x.constructor; consume(C);}",
    "function make(x){let C; consume(C=x.constructor);}",
    "function make(x){let C; return (C=x.constructor);}",
    "function make(x){const C=x.constructor; return C;}",
    "function make(x){const C=x.constructor; function nested(){consume(C);}}",
    "function make(x){const C=x.constructor; consume({C});}",
    "function make(x){const C=x.constructor; C[key]=other;}",
    "function make(x){const C=x.constructor; new Other(C);}",

    "Number=other;", "(Number)=other;", "Number++;", "({Number}=other);", "[Number]=other;", "({a:Number}=other);",
    "for(Number of xs){}", "for(Number in xs){}", "delete Number.isInteger;",
    *[template.replace("$", "Number." + name) for name in ["isInteger", "MAX_SAFE_INTEGER"] for template in [
        "$=other;", "($)=other;", "$ ||= other;", "$++;", "--$;", "[$]=other;", "[...$]=other;", "({a:$}=other);",
        "({a:$=1}=other);", "({...$}=other);", "[[$]]=other;", "({a:{b:[$]}}=other);", "[{a:$=1}]=other;",
        "for([$] of xs){}", "for($ of xs){}", "for($ in xs){}",
        "function later(){$=other;}"]],
    "Number['isInteger']=other;", "Number[key]=other;", "Number[`isInteger`]=other;", "Number[key];",
    "const N=Number; N.isInteger=other;", "const N=Number;", "let N; N=Number;", "consume(Number);", "consume({Number});",
    "consume([Number]);", "function g(){return Number;}", "const g=()=>Number;", "(flag?Number:x).isInteger=other;",
    "export const N=Number;", "Object.defineProperty(Number,'isInteger',{value:other});", "Object.assign(Number,other);",
    "Number.prototype.constructor.isInteger=other;", "Number.unknown();", "Number.__proto__;",
    "globalThis.Number=other;", "window.Number.isInteger=other;", "self['Number']=other;", "consume(globalThis);",
    "const {Number:N}=globalThis;", "const w=window;", "window.window.x;", "global[key]=other;", "window.eval(code);",
    "document.defaultView.Number.isInteger=other;", "top['Number']=other;", "eval(code);", "Function(code)();",
    "const N=(1).constructor; N.isInteger=other;", "const N=(1).constructor;", "N.isInteger=other;",
    "(1).constructor.isInteger=other;", "Object.assign((1).constructor,other);", "const {constructor:N}=x;", "function g({Number:N}){}",
    "Reflect.set(x,'isInteger',other);", "x['constructor'].y=other;", "import Number from './c.js';",
]
each(check_write, WRITES)
print("Writes, aliases and escapes before, after and in another module passed")

# A binding hides Number in its own module only.
each(check_shadow, [
    "const Number=other;", "let Number;", "var Number=other;", "function Number(){}", "class Number{}",
    "function g(Number){}", "const g=Number=>'s';", "function g(...Number){}",
    "{const Number=other;}", "try{}catch(Number){}", "for(const Number of xs){}", "const {a:Number}=xs;",
    "const [Number=1]=xs;", "import {a as Number} from './c.js';", "import * as Number from './c.js';",
])


def check_local(source):
    assert first(source)[0] not in ("boolean", "number"), source
    assert results({"a.js": source, "b.js": USES})["b.js"] == KNOWN, source


each(check_local, [
    "function f(Number){return Number.isInteger(1);}", "function f(Number){return Number.MAX_SAFE_INTEGER;}",
    "function f(){const Number={isInteger:x=>x}; return Number.isInteger(1);}",
    "function f(){const Number={MAX_SAFE_INTEGER:'s'}; return Number.MAX_SAFE_INTEGER;}",
])
print("Parameters, local variables and module bindings passed")


def check_unknown(source):
    assert first(source)[0] not in ("boolean", "number"), source


# Only the listed direct forms have a fact.
each(lambda body: check_unknown(f"function f(x){{return {body};}}"), [
    "Number.isInteger", "Number.isInteger.call(null,x)", "Number['isInteger'](x)", "Number.parseFloat(x)",
    "Number.EPSILON", "(0,Number.isInteger)(x)", "isNaN(x)", "other.isInteger(x)", "other.MAX_SAFE_INTEGER",
    "new Number.isInteger(x)", "Number.isInteger(x)(x)", "Number.MAX_SAFE_INTEGER()", "Number.isinteger(x)",
])
check_unknown("const {isInteger}=Number; function f(x){return isInteger(x);}")
print("Unsupported forms stay unknown")

files = {
    "a.js": "export function whole(x){return Number.isSafeInteger(x);} export function limit(){return Number.MAX_SAFE_INTEGER;}",
    "b.js": "import {whole as w,limit} from './a.js'; export function both(x){return w(x);} export function next(){return limit();}",
    "c.js": "import {both,next} from './b.js'; function read(x){return both(x);} function top(){return next();}",
}
expected = ["boolean", "number"]
for extra, known in [({}, True), ({"d.js": "function g(Number){return Number;} consume(Number.isNaN);"}, False),
                     ({"d.js": "function g(Number){return Number.x;}"}, False),
                     ({"d.js": "function g(Number){return Number.isNaN(1);}"}, True),
                     ({"d.js": "export function late(){Number.isSafeInteger=()=>'s';}"}, False)]:
    project = files | extra
    base = results(project)
    orders = list(itertools.permutations(project))
    for found in ThreadPoolExecutor(THREADS).map(lambda order: results(project, order), orders):
        assert found == base, (extra, found, base)
    for name in files:
        row = [entry[0] for entry in base[name]]
        assert row == (expected if known else ["unknown"] * 2), (extra, name, base)
print("Named imports and every order of the modules passed")

text = "function f(x){return Number.isNaN(x);} function g(){return Number.MIN_SAFE_INTEGER;}"
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "a.js"
    for rest, kinds in [("", ["boolean", "number"]), (" Number.isNaN=other;", ["unknown"] * 2)]:
        path.write_text(text + rest)
        rows = subprocess.check_output(["target/osnovajs", "--types", path], text=True).splitlines()
        assert [row.split("\t")[3] for row in rows[:2]] == kinds, rows
print("Single file report passed")
