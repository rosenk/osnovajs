"""Optional callback statements must skip argument effects on the absent path."""
from pathlib import Path
import subprocess
import tempfile


def compare(name, source, expected):
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    binary = folder / name
    subprocess.run(["target/osnovajs", src, package], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for value, lines in expected.items():
        reference = subprocess.check_output(["node", src, value], timeout=5)
        got = subprocess.check_output([binary, value], env={"PATH": ""}, timeout=5)
        assert reference == got and got.decode().splitlines() == lines, (name, value, reference, got)
    print(name, "matched Node")


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    compare("absent", "function run(f) { f?.(1); } run();", {"0": []})
    sample = Path("tests/conformance/22-patterns/optional-callback.mjs").read_text()
    compare("optional", sample, {"4": ["3", "30", "1"], "5": ["1", "10", "1"]})
    effects = """
const a = Number(process.argv[2]);
let calls = 0;
let saved = 0;
function next() {
  calls += 1;
  return calls + a;
}
function notify(done) {
  done?.(next());
}
notify();
console.log(calls);
notify((x) => (saved = x * 2));
console.log(calls);
console.log(saved);
notify(undefined);
console.log(calls);
notify(null);
console.log(calls);
"""
    compare("effects", effects, {"3": ["0", "1", "8", "1", "1"], "0": ["0", "1", "2", "1", "1"]})
    rejected = {
        "unguarded": effects.replace("done?.(next());", "done(next());"),
        "mixed": effects.replace("done?.(next());", "done?.(next()); done(next());"),
        "non_callable": effects.replace("notify();", "notify(0);"),
    }
    for name, source in rejected.items():
        src = folder / f"{name}.mjs"
        src.write_text(source)
        package = src.with_suffix(".osnc")
        result = subprocess.run(["target/osnovajs", src, package], capture_output=True, env={"PATH": ""})
        assert result.returncode == 1 and not package.exists(), (name, result.stderr)
