"""Measure the cost of 99 more calls while holding the input and file name fixed."""
from pathlib import Path
import subprocess
import tempfile


def measure(folder, body, count):
    src = folder / "calls.js"
    packet = folder / "calls.osnc"
    binary = folder / "calls"
    src.write_text(
        "function f(x){return " + body + ";}let y=Number(process.argv[2]);"
        + "y=f(y);" * count + "console.log(y);"
    )
    packet.unlink(missing_ok=True)
    subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
    core = subprocess.check_output(["osnova", "print", packet], text=True)
    assert core.count("fn f(") == 1
    assert core.count(" = f(") == count
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, packet], check=True)
    result = subprocess.check_output([binary, "0"], timeout=5)
    assert result == f"{count}\n".encode(), (body, count, result)
    return packet.stat().st_size


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp).relative_to(Path.cwd()) if Path(tmp).is_absolute() else Path(tmp)
    print("body | 1 call | 100 calls | extra bytes | bytes per extra call")
    growth = []
    for body in ("x + 1", "(x + 1) * 2 / 2"):
        one, many = (measure(folder, body, count) for count in (1, 100))
        growth.append(many - one)
        print(f"{body} | {one} | {many} | {many - one} | {(many - one) / 99:.2f}")
    assert growth[0] == growth[1], growth
