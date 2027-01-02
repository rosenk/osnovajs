"""Verify the frontend/checker boundary with real, unmodified Core packages."""

import json
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")

cases = [
    ("index", 8, "A4", ["pixels.length", "4"], "[4]", "[3]"),
    ("float_index", 8, "A4", ["pixels.length", "4"], "[4]", "[3]"),
    ("word_index", 8, "A4", ["pixels.length", "4"], "[4]", "[3]"),
    ("budget", 10, "A4", ["tick", "2000000", "1000000"], "2000000", "8"),
    ("missing", 8, "type", ["player", "null", "?."], "player.", "player?."),
]


def invoke(command, package, output, *options):
    args = ["osnova", command, *options]
    if command == "build":
        args.extend(["-o", output])
    return subprocess.run([*args, package], text=True, capture_output=True)


with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    for key, col, code, terms, before, after in cases:
        source = Path("tests/diagnostics") / (key + ".js")
        package = base / (key + ".osnc")
        binary = base / key
        subprocess.run(
            ["target/osnovajs", source, package], check=True, env={"PATH": ""}
        )
        original = package.read_bytes()
        assert original.startswith(b"OSNC") and b"std/" not in original
        for command in ["check", "build", "trust"]:
            report = command == "trust" and key == "budget"
            human = invoke(command, package, binary, "--color=always")
            assert (human.returncode == 0) == report, human
            if report:
                assert "2000000" in human.stdout
            assert not binary.exists()
            assert "\x1b[" in human.stderr and "-->" in human.stderr, human
            assert f"{source}:2:{col}" in human.stderr, human
            machine = invoke(command, package, binary, "--diagnostics-format=json")
            assert (machine.returncode == 0) == report, machine
            diag = json.loads(machine.stderr)
            assert (diag["file"], diag["line"], diag["col"], diag["code"]) == (
                str(source),
                2,
                col,
                code,
            ), diag
            for term in terms:
                assert term in diag["message"] and term in human.stderr, diag
            for text in ["std/", "where", "one arm", "(start)", "arr.len"]:
                assert text not in machine.stderr and text not in human.stderr
            assert not binary.exists() and package.read_bytes() == original
        safe = base / source.name
        safe.write_text(source.read_text().replace(before, after))
        subprocess.run(["target/osnovajs", safe, package], check=True)
        for command in ["check", "trust", "build"]:
            result = invoke(command, package, binary)
            assert result.returncode == 0 and not result.stderr, result
        zero = {"index": "0u8", "float_index": "0.0f32", "word_index": "0u16"}.get(key)
        if zero:
            printed = invoke("print", package, binary)
            assert printed.returncode == 0 and f".array(4, {zero})" in printed.stdout, printed
        subprocess.run([binary], check=True)
        print(f"{key}: source locations, JSON, color and valid counterpart passed")
    for expr, tag in [
        ("a;" * 2048, "capacity"),
    ]:
        js = base / "frontend.js"
        js.write_text(expr)
        out = js.with_suffix(".osnc")
        run = subprocess.run(
            ["target/osnovajs", js, out], text=True, capture_output=True
        )
        assert (
            run.returncode and not out.exists() and f"error[{tag}]" in run.stderr
        ), run

with tempfile.TemporaryDirectory(dir="target") as folder:
    js = Path(folder) / "property.mjs"
    out = js.with_suffix(".osnc")
    for operand in ["p.x", 'p["x"]', "(p.x)"]:
        js.write_text(f"const p = {{ x: 1, y: 2 }};\n  delete {operand};\nconsole.log(p.y);")
        run = subprocess.run(["target/osnovajs", js, out], text=True, capture_output=True, env={"PATH": ""})
        assert run.returncode and not out.exists(), run
        assert "error[unsupported]: delete" in run.stderr and "property.mjs:2:3" in run.stderr, run

# A supported method in the guard must not steal an unknown constructor's site.
with tempfile.TemporaryDirectory(dir="target") as folder:
    js = Path(folder) / "constructor.mjs"
    out = js.with_suffix(".osnc")
    js.write_text("""let n = Number(process.argv[2]);
if (!(Number.isInteger(n) && n >= 1 && n <= 8)) n = 8;
const cells = new MissingArray(n * n);
console.log(cells.length);
""")
    run = subprocess.run(["target/osnovajs", js, out], text=True, capture_output=True, env={"PATH": ""})
    assert run.returncode and not out.exists(), run
    assert "error[unsupported]: constructor call" in run.stderr, run
    assert "constructor.mjs:3:15" in run.stderr and "new MissingArray" in run.stderr, run
