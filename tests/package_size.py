"""Check that a package has exactly the size of its measured parts.

The first part runs the writers of src/lower/packet.osn with synthetic
bytes. Those files are not executable packages. The second part compiles
JavaScript, checks the labels of the package and runs it with Osnova.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
OSNOVA = os.environ.get("OSNOVA_RELEASE", str(ROOT / "../osnova/target/release")) + "/osnova"
if not Path(OSNOVA).exists():
    OSNOVA = "osnova"
CYRILLIC, EMOJI = "модул.mjs", "малък/🎲.mjs"

# The old array of the compiler had 917504 bytes.
OLD = 917504
SINGLE, LINKED = ("вход.js", ""), ("", f"//\x01{CYRILLIC}\n1\n//\x01{EMOJI}\n2\n//\x01c.mjs\n3\n")
CASES = [
    (1, 0, 0, SINGLE), (100, 1, 0, SINGLE), (100, 0, 1, LINKED),
    *((total, 200000, 65536, files) for total in (OLD - 1, OLD, OLD + 1) for files in (SINGLE, LINKED)),
    (720000 + 2 * 262144, 262144, 262144, LINKED),
]
DRIVER = """use diagnostics { CompileError }
use std/fail { Fail }
use std/host { DiskError, HostIO, HostWait, pause, print_text }

fn fill(mut data: []u8, seed: u64) -> unit / {HostIO} {
    for i in 0..data.len { pause(); data[i] = u8((i *% 131 +% i / 256 *% 17 +% seed) % 251); }
}

fn attempt(label: []u8, room: u64, total: u64, lib: []u8, split: u64, boundary: u64, end: u64, body: []u8,
    functions: []u8, file: []u8, s: []u8) -> unit / {HostIO}
where split <= boundary, boundary <= end, end <= lib.len, room <= 2097152 {
    pause();
    let mut out = [room]0u8;
    let need = assemble(mut out,lib,split,boundary,end,body,functions,file,s);
    print_text(label);
    print_text(if need != total { " wrong need" } else if need == out.len { " exact" } else if need > out.len { " short" } else { " spare" });
}

fn case(output: []u8, total: u64, lib_len: u64, body_len: u64, functions_len: u64, file: []u8, s: []u8)
    -> unit / {HostIO, HostWait, Fail[DiskError | CompileError]}
where 1 <= total, total <= 2097151, lib_len <= 1048576, body_len <= 262144, functions_len <= 262144, s.len <= 4096 {
    pause();
    let mut lib = [lib_len]0u8;
    let mut body = [body_len]0u8;
    let mut functions = [functions_len]0u8;
    fill(mut lib,1);
    fill(mut body,2);
    fill(mut functions,3);
    let split = lib.len / 4;
    let boundary = lib.len / 2;
    let end = lib.len - lib.len / 4;
    if boundary <= end and split <= boundary {
        attempt("none",0,total,lib,split,boundary,end,body,functions,file,s);
        attempt(" minus",total - 1,total,lib,split,boundary,end,body,functions,file,s);
        attempt(" same",total,total,lib,split,boundary,end,body,functions,file,s);
        attempt(" plus",total + 1,total,lib,split,boundary,end,body,functions,file,s);
        pause();
        print_text(if save_package(output,lib,split,boundary,end,body,functions,file,s) == total { " saved" } else { " lost" });
    }
    print_text("\\n");
}

pub fn cases() -> unit / {HostIO, HostWait, Fail[DiskError | CompileError]} {
"""


def pattern(size, seed):
    return bytes((i * 131 + i // 256 * 17 + seed) % 251 for i in range(size))


def label(text):
    data = text.encode()
    return len(data).to_bytes(8, "little") + data


def labels(files):
    single, source = files
    if not source:
        return label(single)
    return b"".join(label(line[3:]) for line in source.split("\n") if line.startswith("//\x01"))


def synthetic(folder):
    (folder / "src/lower").mkdir(parents=True)
    for name in ("diagnostics", "numbers"):
        shutil.copytree(ROOT / "src" / name, folder / "src" / name)
    for name in ("packet.osn", "sources.osn"):
        shutil.copy(ROOT / "src/lower" / name, folder / "src/lower")
    text, want = DRIVER, []
    for i, (size, body, functions, files) in enumerate(CASES):
        names = labels(files)
        lib = max(size - body - functions - len(names), 0)
        total = lib + body + functions + len(names)
        quoted = [part.replace("\x01", "\\x01").replace("\n", "\\n") for part in files]
        text += f'    case("case{i}",{total},{lib},{body},{functions},"{quoted[0]}","{quoted[1]}");\n'
        data, split, half, end = pattern(lib, 1), lib // 4, lib // 2, lib - lib // 4
        want.append(data[:split] + pattern(body, 2) + data[split:half] + pattern(functions, 3)
                    + data[half:end] + names + data[end:])
        assert len(want[-1]) == total
    assert {OLD - 1, OLD, OLD + 1} < {len(data) for data in want}
    (folder / "src/lower/runtime_image.osn").write_text("const RUNTIME_BYTES:u64 = 1048576;\n")
    (folder / "src/lower/driver.osn").write_text(text + "}\n")
    (folder / "src/main.osn").write_text("""use diagnostics { CompileError }
use lower { cases }
use std/fail { Fail }
use std/host { DiskError, HostIO, HostWait }
fn main() -> unit / {HostIO, HostWait, Fail[DiskError | CompileError]} { cases() }
""")
    result = subprocess.run([OSNOVA, "build", "--forbid-busy", "-o", "writers", "src"], cwd=folder, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    run = subprocess.run([folder / "writers"], cwd=folder, capture_output=True, text=True)
    assert run.returncode == 0, run
    lines = run.stdout.splitlines()
    assert lines == ["none short minus short same exact plus spare saved"] * len(CASES), lines
    for i, data in enumerate(want):
        assert (folder / f"case{i}").read_bytes() == data, f"case {i}"
        kind = "three labels" if CASES[i][3][1] else "one label"
        print(f"synthetic: {len(data)} bytes, {kind}: exact size is accepted, one byte less is refused")


def sorts(counts, text=""):
    """Each sort expands to its comparisons, so about 500 characters give a package above 900000 bytes."""
    source = "const n = Number(process.argv[2]);\nconst w = 7;\n"
    want = ""
    for count in counts:
        factors = [i * 7 % count for i in range(count)]
        source += f"console.log([{', '.join(f'n * {k}' for k in factors)}].sort((a, b) => (a % w) - (b % w)).join(\" \"));\n"
        want += " ".join(str(5 * k) for k in sorted(factors, key=lambda k: 5 * k % 7)) + "\n"
    if text:
        source += f'console.log("{text}");\n'
        want += text + "\n"
    return source, want


PROGRAMS = {
    "single": ({"main.js": "console.log(Number(process.argv[2]) + 1);\n"}, "6\n"),
    "utf8 name": ({"вход🎲.js": "console.log(Number(process.argv[2]) + 1);\n"}, "6\n"),
    # An import accepts only ASCII, but the folder of the main file can have any name.
    "linked": (
        {"папка🎲/main.mjs": 'import { a } from "./lib/a.mjs";\nimport { b } from "./b.mjs";\nconsole.log(a(Number(process.argv[2])) + b);\n',
         "папка🎲/lib/a.mjs": "export function a(x) { return x * 2; }\n", "папка🎲/b.mjs": "export const b = 7;\n"},
        "17\n",
    ),
}


def compiled(folder):
    for number, (title, (files, want)) in enumerate(PROGRAMS.items()):
        base = folder / f"program{number}"
        for name, text in files.items():
            (base / name).parent.mkdir(parents=True, exist_ok=True)
            (base / name).write_text(text)
        source = next(iter(files))
        data = package(base, source)
        found = [data.find(label(name)) for name in files]
        assert all(at > 0 for at in found), (title, found)
        # The labels touch each other and end the list of source files.
        parts = sorted((at, len(label(name))) for at, name in zip(found, files))
        assert all(a + size == b for (a, size), (b, _) in zip(parts, parts[1:])), (title, parts)
        execute(base, want)
        print(f"compiled: {title}: {len(data)} bytes, output matches")


def package(base, source):
    (base / "out.osnc").unlink(missing_ok=True)
    run = subprocess.run([ROOT / "target/osnovajs", source, "out.osnc"], cwd=base, capture_output=True, text=True)
    assert run.returncode == 0, (source, run)
    return (base / "out.osnc").read_bytes()


def execute(base, want):
    subprocess.run([OSNOVA, "build", "-o", "out", "out.osnc"], cwd=base, check=True)
    got = subprocess.run([base / "out", "5"], capture_output=True, text=True, check=True).stdout
    assert got == want, (base, got)


def around_old_capacity(folder):
    """Compile real programs of 917503, 917504 and 917505 bytes, and a larger one."""
    def size(counts, text, name):
        base = folder / name
        base.mkdir(exist_ok=True)
        source, want = sorts(counts, text)
        (base / "main.js").write_text(source)
        return len(package(base, "main.js")), base, want

    # Every character of the last log adds one byte to the package.
    # The runtime image changes as math helpers are added. Choose a
    # program below the boundary before padding it to each exact size.
    for count in range(12, 0, -1):
        counts = [32, count]
        short, _, _ = size(counts, "x", "probe")
        if short < OLD:
            break
    else:
        raise AssertionError("no sort below the old capacity")
    wanted = [(f"real{total}", counts, "x" * (1 + total - short), total) for total in (OLD - 1, OLD, OLD + 1)]
    for name, counts, text, total in [*wanted, ("larger", [32, 20], "", None)]:
        found, base, want = size(counts, text, name)
        assert total in (None, found) and (total or found > OLD), (name, found)
        execute(base, want)
        print(f"compiled: {found} bytes near the old capacity of {OLD}, output matches")



def numeric_sorts(folder):
    # A numeric difference uses fewer bindings per comparison than a
    # remainder sort. Both calls fit together, even with 32 and 22 items.
    counts = [32, 22]
    source = sorts(counts)[0].replace("(a % w) - (b % w)", "a - b")
    (folder / "numeric.js").write_text(source)
    package(folder, "numeric.js")
    want = "".join(" ".join(str(5 * i) for i in range(n)) + "\n" for n in counts)
    execute(folder, want)
    print("numeric sorts of 32 and 22 items fit together and produce sorted values")


def body_capacity(folder):
    """Cross the former body limit during both emission and closing."""
    src = folder / "capacity.js"
    out = folder / "capacity.osnc"
    prefix = "const n = Number(process.argv[2]);\n"

    def refuse(source, reason):
        src.write_text(source)
        result = subprocess.run([ROOT / "target/osnovajs", src, out], capture_output=True)
        assert result.returncode == 1 and not out.exists(), result
        assert result.stderr.startswith(reason) and b" --> " in result.stderr, result.stderr[:250]

    for size in (29000, 30000):
        source, want = sorts([32, 20], "x" * size)
        src.write_text(source)
        package(folder, src.name)
        execute(folder, want)
    direct = 'function f(x){return (x+1)*2/2;}\nlet y=Number(process.argv[2]);\n'
    for size in (261700, 300000):
        src.write_text(direct + 'console.log("' + 'x' * size + '");\ny=f(y);\nconsole.log(y);\n')
        package(folder, src.name)
        execute(folder, "x" * size + "\n6\n")
    refuse(sorts([32, 20, 20])[0], b"error[capacity]: valueIds capacity exceeded (4096)")
    refuse(prefix + 'console.log(Math.max(n,"3"));\n', b"error[unsupported]")
    print("large bodies run across the old limit, value ID and argument refusals preserved")


def measured_body_limit(folder):
    """Expand one literal at nine call sites and vary the final byte."""
    src = folder / "expanded.js"
    out = folder / "expanded.osnc"
    limit = 15 * 1024 * 1024

    def compile_body(chunk, tail):
        src.write_text('const n = Number(process.argv[2]);\n'
                       'function show(x){console.log("' + "a" * chunk + '");console.log(x);}\n'
                       + "show(n);\n" * 9 + 'console.log("' + "x" * tail + '");\n')
        out.unlink(missing_ok=True)
        return subprocess.run([ROOT / "target/osnovajs", src, out], capture_output=True, text=True)

    def rejected(done, line):
        prefix = f"error[capacity]: bodyBytes capacity exceeded ({limit}): this program needs "
        assert done.returncode == 1 and not out.exists() and done.stderr.startswith(prefix), done
        assert f" --> {src}:{line}:1\n" in done.stderr and "  | ^" in done.stderr, done.stderr
        return int(done.stderr[len(prefix):].split()[0])

    # This body exceeds 9 MiB. The input itself is just over 1 MiB.
    done = compile_body(1024 * 1024, 1)
    assert done.returncode == 0 and out.stat().st_size > 9 * 1024 * 1024, done.stderr
    exe = folder / "expanded"
    subprocess.run([OSNOVA, "build", "--forbid-busy", "-o", exe, out], check=True)
    got = subprocess.check_output([exe, "5"], timeout=30)
    assert got == (b"a" * (1024 * 1024) + b"\n5\n") * 9 + b"x\n", len(got)
    print("expanded body above 9 MiB built and produced the exact output")

    chunk = 1800000
    overhead = rejected(compile_body(chunk, 1), 11) - 9 * chunk - 1
    assert 0 < overhead < 4096
    chunk, tail = divmod(limit - overhead - 9, 9)
    sizes = []
    for extra in (8, 9):
        done = compile_body(chunk, tail + extra)
        assert done.returncode == 0, done.stderr
        sizes.append(out.stat().st_size)
    assert sizes[1] == sizes[0] + 1
    assert rejected(compile_body(chunk, tail + 10), 12) == limit + 1
    print("body: exact 15 MiB accepted, one byte over reports the measured need")


if __name__ == "__main__":
    (ROOT / "target").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "target") as name:
        synthetic(Path(name))
        compiled(Path(name))
        around_old_capacity(Path(name))
        body_capacity(Path(name))
        measured_body_limit(Path(name))
        numeric_sorts(Path(name))
