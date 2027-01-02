"""Dynamic scalar self calls keep their JS locations in the package."""
import os
from pathlib import Path
import sys
import subprocess
import tempfile


def compile_source(folder, name, source):
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    subprocess.run(["target/osnovajs", src, package], env={"PATH": ""}, check=True)
    return src, package


def check_self_call(src, package, name, source, positive):
    if "--decode" in sys.argv:
        subprocess.run([decoder, package, name, "yes" if positive else "no"], check=True)
    call = source.index(name + "(", source.index("return"))
    line = source.count("\n", 0, call) + 1
    col = call - source.rfind("\n", 0, call)
    check = subprocess.run(["osnova", "check", package], capture_output=True, text=True)
    assert check.returncode == 1 and "error[A4]" in check.stderr, check
    assert f"--> {src}:{line}:{col}\n" in check.stderr, check.stderr


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    if "--decode" in sys.argv:
        release = Path(os.environ.get("OSNOVA_RELEASE", "../osnova/target/release"))
        decoder = folder / "branches"
        subprocess.run(["rustc", "--edition=2021", "tests/recursive_branches.rs",
                        "-L", f"dependency={release / 'deps'}", "--extern",
                        f"osnova={release / 'libosnova.rlib'}", "-o", decoder], check=True)
    for name, expr in [
        ("descend", "k < 1 ? 7 : 2 + descend(k - 2)"),
        ("repeat", "k > 0 ? repeat(k - 1) + 1 : 0"),
        ("walk", "k <= 0 ? 0 :\n    walk(k - 1)"),
    ]:
        source = (f"function {name}(k) {{\n  return {expr};\n}}\n"
                  f"console.log({name}(Number(process.argv[2])));\n")
        src, package = compile_source(folder, name, source)
        check_self_call(src, package, name, source, name == "repeat")

    # A parameter hides the function name and remains an ordinary number.
    src, package = compile_source(folder, "shadow",
        "function step(step) { return step + 1; }\nconsole.log(step(Number(process.argv[2])));\n")
    binary = folder / "shadow"
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    assert subprocess.check_output([binary, "41"]) == b"42\n"
    print("Three recursive call locations and a shadowed name passed")

    # A guard and a unit decrement let the translator preserve the bound.
    # Include fractional steps to distinguish repeated addition from multiplication.
    for name, expr in [
        ("sum", "v <= 0 ? 2 : 0.1 + sum(v - 1)"),
        ("cost", "v > 0 ? cost(v - 1) + 3 : 7"),
    ]:
        source = ("let count = Number(process.argv[2]);\n"
                  "if (!(Number.isInteger(count) && count >= 0 && count <= 12)) count = 8;\n"
                  f"function {name}(v) {{ return {expr}; }}\n"
                  f"console.log({name}(count));\n")
        src, package = compile_source(folder, name, source)
        binary = folder / name
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
        for arg in ("0", "1", "5", "12", "13", "-1", "3.5", "NaN"):
            expected = subprocess.check_output(["node", src, arg])
            got = subprocess.check_output([binary, arg], timeout=5)
            assert got == expected, (name, arg, got, expected)
        changed = source.replace("function ", "count = Number(process.argv[3]);\nfunction ")
        src, package = compile_source(folder, name + "-changed", changed)
        check_self_call(src, package, name, changed, name == "cost")
    print("Guarded additive recursion matched Node and writes invalidated the bound")
