"""Read back emitted record types and calls using the stock Core reader."""

from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")


def compile_js(source, package, success=True):
    result = subprocess.run(
        ["target/osnovajs", source, package], capture_output=True, env={"PATH": ""}
    )
    assert (result.returncode == 0) == success, (source.read_text(), result.stderr)
    return result


with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    source = work / "point.js"
    package = work / "point.osnc"
    binary = work / "point"
    fields = ",".join(f"k{i}:{i}" for i in range(32))
    for code, expected in [
        (Path("tests/field_read.js").read_text(), ["point.y", "x: 40, y: 2"]),
        (Path("tests/projection.js").read_text(), [
            "project(input)", "fn project(point: Record) -> u64", "point.y",
        ]),
        ("function pick(p){return p.x} pick({y:1,x:2});", ["p.x", "y: 1, x: 2"]),
        ("const data={" + fields + "}; data.k31;", ["data.k31", "k31: 31"]),
    ]:
        source.write_text(code)
        compile_js(source, package)
        data = package.read_bytes()
        assert data[:8] == b"OSNC\x01\0\0\0" and b"std/" not in data
        package.unlink()
        compile_js(source, package)
        assert package.read_bytes() == data
        printed = subprocess.check_output(["osnova", "print", package], text=True)
        assert "struct Record {" in printed and all(x in printed for x in expected), printed
        subprocess.run(["osnova", "check", "--forbid-busy", package], check=True)
        subprocess.run(["osnova", "run", package], check=True)
        subprocess.run(["osnova", "build", "-o", binary, package], check=True)
        assert subprocess.check_output([binary]) == b""
        package.unlink()
        binary.unlink()
    for code, reason in [
        ("const point={x:1}; point.y;", "no such field"),
        ("const point={x:1,x:2}; point.x;", "duplicate record field"),
        ("const point={x:{y:1}}; point.x;", "nested runtime records"),
        ("const point={x:1}; other.x;", "[unsupported]"),
        ("const point={x:1}; point.x=3;", "[unsupported]"),
        ("const point={x:1}; point[x];", "[unsupported]"),
        ("const point={" + fields + ",k32:32}; point.k32;", "[capacity]"),
        ("function pick(p){return\np.x} pick({x:1})", "line break"),
        ("function pick(p){return q.x} pick({x:1})", "[unsupported]"),
        ("function pick(p){return p.x} other({x:1})", "[unsupported]"),
    ]:
        source.write_text(code)
        result = compile_js(source, package, False)
        assert not package.exists() and reason.encode() in result.stderr, result.stderr
        assert b"point.js:" in result.stderr and b"^" in result.stderr
print("Core record construction, projection, function calls and refusals passed")
