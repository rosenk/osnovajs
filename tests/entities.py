"""Stable filtering of mutable class instances, including repeated references."""
from pathlib import Path
import subprocess
import tempfile


def compare(name, source):
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    binary = folder / name
    subprocess.run(["target/osnovajs", src, package], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for value in ["-3", "0", "1", "2.5", "3", "16", "31", "Infinity", "NaN"]:
        expected = subprocess.check_output(["node", src, value], timeout=5)
        got = subprocess.check_output([binary, value], env={"PATH": ""}, timeout=5)
        assert expected == got, (name, value, expected, got)
    print(name, "matched Node")


def reject(name, source):
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    result = subprocess.run(["target/osnovajs", src, package], capture_output=True, env={"PATH": ""})
    assert result.returncode == 1 and not package.exists(), (name, result.stderr)


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    sample = Path("tests/conformance/22-patterns/entities.mjs").read_text()
    compare("entities", sample)
    items = "[new Spark(1), new Spark(a), new Spark(a + 2)]"
    compare("empty", sample.replace(items, "[]"))
    shared = sample.replace("let sparks =", "const shared = new Spark(a);\nlet sparks =")
    shared = shared.replace(items, "[shared, new Spark(2), shared]")
    shared = shared.replace("this.life = life;", "this.life = life; this.calls = 0;")
    shared = shared.replace("this.life -= 1;", "this.calls += 1; this.life -= 1;")
    compare("shared", shared + "\nconsole.log(shared.calls);\nconsole.log(shared.life);\n")
    reject("counter", sample.replace("this.life -= 1;", "frames = 0;"))
    reject("constant", sample.replace("let sparks", "const sparks"))
    reject("no_return", sample.replace("s.update()", "{ s.update(); }"))
