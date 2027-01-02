"""Check that the standalone functions of a program get an array of exactly their size.

The first part runs the writer of src/lower/functions.osn on the syntax
tree of a small source, without the rest of the compiler. The second part
measures the bytes of each kind of expression against its syntax nodes.
The third part runs programs with large functions.
"""
from pathlib import Path
import math
import re
import shutil
import subprocess
import tempfile

from package_size import OSNOVA, ROOT, execute, label, package

# The bound in src/lower/packet.osn.
RATE, = map(int, re.findall(r"^const FUNCTION_RATE:u64 = (\d+);$", (ROOT / "src/lower/packet.osn").read_text(), re.M))
SOURCE = "class A { area(x, ok) { return x; } }"
BASE, FILE, ROW, COL = 70000, 5, 9, 31
BODY = bytes(range(1, 101))
DRIVER = """use diagnostics { CompileError }
use lexer { equal, lex }
use numbers { peek }
use syntax { node_start, nodes, subtree }
use std/bytes { put_little_u32 }
use std/fail { Fail }
use std/fs { write_all }
use std/host { DiskError, HostIO, HostWait, pause, print_text }
use osnc { integer_atom, location, word }
use numbers { byte }
use diagnostics { row_file, row_line }

const RUNTIME_BYTES:u64 = 1048576;

PARTS

fn show(room: u64, need: u64) -> unit / {HostIO} {
    print_text(if need == room { "exact " } else if need > room { "short " } else { "spare " });
}

// Write a function with two parameters, a method with two fields and a
// function again. Each position follows from the one before it.
fn three(mut out: []u8, s: []u8, tree: []u8, types: []u8, loads: []u64, body: []u8, decl: u64) -> u64 / {HostIO}
where types.len == 4096, loads.len == 4096, body.len <= 262144 {
    let mut p = direct_decl(mut out,0,s,tree,decl,types,loads,0,BASE,1u8,body,body.len,FILE,ROW,COL);
    p = direct_decl(mut out,p,s,tree,decl,types,loads,2,BASE,3u8,body,body.len,FILE,ROW,COL);
    direct_decl(mut out,p,s,tree,decl,types,loads,0,BASE,1u8,"",0,FILE,ROW,COL)
}

pub fn cases(total: u64) -> unit / {HostIO, HostWait, Fail[DiskError | CompileError]}
where 1 <= total, total <= 65536 {
    let s = "SOURCE";
    let mut tokens = [32768]0u8;
    let used = lex("f.js",s,mut tokens);
    pause();
    let mut storage = [65536]0u8;
    let size = nodes("f.js",s,tokens[0..used],mut storage);
    pause();
    let tree = storage[0..size];
    let mut decl = 0;
    for i in 0..4096 { if peek(tree,i * 16) == 33u8 { decl = i; } }
    let mut types = [4096]0u8;
    let mut loads = [4096]0;
    let first = subtree(tree,subtree(tree,decl -% 1) -% 1);
    if first >= 4094 { return (); }
    types[first] = 1u8;
    types[first + 2] = 3u8;
    // The writer reads only the marks of the fields, not their syntax.
    loads[first] = 7;
    loads[first + 2] = 8;
    let body = BODY;
    for i in 0..3 {
        let room = if i == 0 { total - 1 } else if i == 1 { total } else { total + 1 };
        pause();
        let mut out = [room]0u8;
        let need = three(mut out,s,tree,types,loads,body,decl);
        if need != total { print_text("inconsistent size "); }
        show(room,need);
        pause();
        if i == 1 { write_all("functions",out); }
    }
    let mut none = [0]0u8;
    show(total,three(mut none,s,tree,types,loads,body,decl));
    // Nothing precedes node 0, so it has no parameters.
    print_text(if direct_decl(mut none,0,s,tree,0,types,loads,0,BASE,1u8,body,body.len,FILE,ROW,COL) == 0 { "refused" } else { "accepted" });
}
"""


def function(path, name):
    """The text of one function, so the driver does not copy its code."""
    found, = re.findall(rf"^(?:pub )?fn {name}\(.*?^}}$", (ROOT / "src/lower" / path).read_text(), re.M | re.S)
    return found.removeprefix("pub ")


def expected():
    def number(n, size=8):
        return n.to_bytes(size, "little")
    site = b"".join(number(n, 4) for n in (FILE, ROW, COL))

    def one(kinds, result, body, ids):
        types = {1: b"\x03\x01", 3: b"\x01"}
        arguments = b"".join(number(BASE + i, 4) + types[k] for i, k in zip(ids, kinds))
        return number(0) + label("area") + number(0) + number(len(kinds)) + arguments + types[result] + bytes(75) + body + site
    # The names of the class and the method are nodes 0 and 1. Each
    # parameter has a name and a wrapper.
    ids = 2, 4
    return one((1, 3), 1, BODY, ids) + one((1, 1), 3, BODY, ids) + one((1, 3), 1, b"", ids)


def writers(folder):
    (folder / "src/lower").mkdir(parents=True)
    for name in ("diagnostics", "lexer", "numbers", "osnc", "syntax"):
        shutil.copytree(ROOT / "src" / name, folder / "src" / name)
    for test in folder.glob("src/*/*_tests.osn"):
        test.unlink()
    for name in ("functions.osn", "packet.osn", "sources.osn"):
        shutil.copy(ROOT / "src/lower" / name, folder / "src/lower")
    parts = [function("lower.osn", name) for name in ("io_var", "io_id", "io_call", "io_span")]
    parts += [function("exports.osn", "export_type"), function("arrows.osn", "arrow_value")]
    text = DRIVER.replace("PARTS", "\n\n".join(parts)).replace("SOURCE", SOURCE)
    text = text.replace("= BODY;", '= "' + "".join(f"\\x{b:02x}" for b in BODY) + '";')
    for name, value in (("BASE", BASE), ("FILE", FILE), ("ROW", ROW), ("COL", COL)):
        text = re.sub(rf"\b{name}\b", str(value), text)
    (folder / "src/lower/driver.osn").write_text(text)
    want = expected()
    (folder / "src/main.osn").write_text(f"""use diagnostics {{ CompileError }}
use lower {{ cases }}
use std/fail {{ Fail }}
use std/host {{ DiskError, HostIO, HostWait }}
fn main() -> unit / {{HostIO, HostWait, Fail[DiskError | CompileError]}} {{ cases({len(want)}) }}
""")
    result = subprocess.run([OSNOVA, "build", "--forbid-busy", "-o", "writers", "src"], cwd=folder, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    run = subprocess.run([folder / "writers"], cwd=folder, capture_output=True, text=True)
    assert run.returncode == 0 and run.stdout == "short exact spare exact refused", run
    assert (folder / "functions").read_bytes() == want
    print(f"writer: three functions take exactly {len(want)} bytes, one byte less is refused")


# Each form adds one more piece to the body of a standalone function.
FORMS = {
    "number in Math.max": lambda k: f"return Math.max(x{', 1' * k});",
    "name in Math.min": lambda k: f"return Math.min(x{', x' * k});",
    "addition": lambda k: f"return x{' + 1' * k};",
    "remainder": lambda k: f"return x{' % 3' * k};",
    "shift": lambda k: f"return x{' >>> 1' * k};",
    "power": lambda k: f"return {'1 ** (' * k}x{')' * k};",
    "negation": lambda k: f"return {'- ' * k}x;",
    "complement": lambda k: f"return {'~' * k}x;",
    "parentheses": lambda k: f"return {'(' * k}x{')' * k};",
    "not": lambda k: f"return {'!' * k}(x < 1);",
    "logic": lambda k: f"return x < 1{' && true' * k};",
    "inequality": lambda k: f"return x < 1{' && x !== 1' * k};",
    "condition": lambda k: f"return {'x < 1 ? 1 : ' * k}x;",
    "unary function": lambda k: f"return {'Math.floor(' * k}x{')' * k};",
    "log1p": lambda k: f"return {'Math.log1p(' * k}x{')' * k};",
    "expm1": lambda k: f"return {'Math.expm1(' * k}x{')' * k};",
    "binary function": lambda k: f"return {'Math.pow(' * k}x{', 1)' * k};",
    "constant": lambda k: f"return x{' + Math.PI' * k};",
    "declaration": lambda k: "".join(f"const a{i} = 1; " for i in range(k)) + "return x;",
    "test of a number": lambda k: f"return x < 1{' && Number.isNaN(x)' * k};",
}


def size(base, source):
    """The bytes of the package and the number of its syntax nodes."""
    (base / "main.js").write_text(source)
    data = len(package(base, "main.js"))
    nodes = subprocess.run([ROOT / "target/osnovajs", "--nodes", "main.js"], cwd=base, capture_output=True, check=True).stdout
    return data, len(nodes) // 16


def rates(base):
    highest = 0
    for title, body in FORMS.items():
        # Number is not a parameter, so this body is expanded at the call.
        alone = "Number" not in body(1)
        sizes = [size(base, f"function f(x) {{ {body(k)} }}\nconsole.log(f(Number(process.argv[2])));\n") for k in (2, 12)]
        (small, few), (large, many) = sizes
        assert large - small <= RATE * (many - few), (title, sizes)
        if alone:
            highest = max(highest, (large - small) / (many - few))
    assert highest == RATE, highest
    # A longer name and more parameters or fields only extend the header.
    for make in (lambda k: f"function f{'x' * k}(x) {{ return x; }}\nconsole.log(f{'x' * k}(Number(process.argv[2])));\n",
                 lambda k: f"function f(x{''.join(f', a{i}' for i in range(k))}) {{ return x; }}\n"
                           f"const n = Number(process.argv[2]);\nconsole.log(f(n{', n' * k}));\n",
                 lambda k: f"class A {{ constructor(x) {{ this.x = x; }} f() {{ return this.x{' + this.x' * k}; }} }}\n"
                           "const a = new A(Number(process.argv[2]));\nconsole.log(a.f());\n"):
        (small, few), (large, many) = (size(base, make(k)) for k in (1, 11))
        # A name has at most 64 bytes. They fit in the share of the nodes that emit nothing.
        assert large - small <= RATE * max(many - few, 1), (make(1), small, large, few, many)
    print(f"rate: {len(FORMS)} forms take at most {RATE} bytes for each syntax node")


def programs(base):
    """Compile standalone functions, and compare the output of those that Osnova can build."""
    def source(bodies):
        text = "const n = Number(process.argv[2]);\n"
        text += "".join(f"function f{i}(x) {{ return {body}; }}\n" for i, body in enumerate(bodies))
        return text + "".join(f"console.log(f{i}(n));\n" for i in range(len(bodies)))

    def largest(count):
        return f"Math.max(x{',1' * count})"

    def compile_only(title, text):
        assert len(text.encode()) <= 4096, title
        data, nodes = size(base, text)
        print(f"program: {title}: {nodes} nodes, {data} bytes")
        return data

    def run(title, text, want):
        data = compile_only(title, text)
        execute(base, want)
        return data

    # The most expensive argument nearly fills the 4096 bytes of source.
    # Osnova cannot build a function that is this deep, so only its size
    # is exact here. The programs below have the same form and they run.
    for bodies in (1, 2, 8):
        few, many = 100 // bodies, 1700 // bodies
        small, large = (compile_only(f"{bodies} functions with {k} numbers", source([largest(k)] * bodies)) for k in (few, many))
        assert large - small == bodies * (many - few) * RATE, (bodies, small, large)
    run("one function with 200 numbers", source([largest(200)]), "5\n")
    run("two functions with 100 numbers", source([largest(100)] * 2), "5\n5\n")
    run("one function with 900 additions", source(["x" + "+1" * 900]), "905\n")
    run("functions, methods and an arrow", """const n = Number(process.argv[2]);
function area(w, h) { const a = w * h; return a < 0 ? -a : a; }
const half = (x) => x / 2;
function inside(x) { return x > 1 && x < 9; }
class Box { constructor(w) { this.w = w; this.h = 3; } size() { return this.w * this.h + Math.hypot(this.w, this.h); } }
const a = new Box(n);
const b = new Box(n + 1);
console.log(area(n, -2));
console.log(half(n));
console.log(inside(n));
console.log(area(half(n), 4));
console.log(a.size());
console.log(b.size());
""", f"10\n2.5\ntrue\n10\n{15 + math.hypot(5, 3)}\n{18 + math.hypot(6, 3)}\n")


if __name__ == "__main__":
    (ROOT / "target").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "target") as name:
        folder = Path(name)
        writers(folder / "writers")
        (folder / "js").mkdir()
        rates(folder / "js")
        programs(folder / "js")
