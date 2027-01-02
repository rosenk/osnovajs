"""Check handler registration, shared state and dispatch order against Node."""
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
    sample = Path("tests/conformance/22-patterns/event-handlers.mjs").read_text()
    compare("events", sample, {"jump": ["2", "1"], "brake": ["0", "2"], "other": ["0", "1"]})
    ordered = """
const listeners = { start: [], stop: [] };
const state = { x: 0 };
listeners.start.push(() => (state.x = state.x * 10 + 1));
listeners.start.push(() => (state.x = state.x * 10 + 2));
function send(key) {
  const actions = key === "start" ? listeners.start : key === "stop" ? listeners.stop : [];
  for (const action of actions) action();
}
console.log(state.x);
send(process.argv[2]);
console.log(state.x);
send("start");
console.log(state.x);
"""
    compare("ordered", ordered, {"start": ["0", "12", "1212"], "stop": ["0", "0", "12"], "other": ["0", "0", "12"]})
    lazy = ordered.replace("function send", "let hits = 0; function probe() { hits += 1; return true; } function send")
    lazy = lazy.replace('key === "stop"', 'probe()') + "console.log(hits);"
    for name, source in {
        "lazy": lazy,
        "conditional": ordered.replace("listeners.start.push", "if (false) listeners.start.push"),
        "not_a_call": ordered.replace("action();", "console.log(action);"),
        "reentrant": ordered.replace("state.x = state.x * 10 + 1", "send('start')"),
    }.items():
        src = folder / f"{name}.mjs"
        src.write_text(source)
        package = src.with_suffix(".osnc")
        result = subprocess.run(["target/osnovajs", src, package], capture_output=True, env={"PATH": ""})
        assert result.returncode == 1 and not package.exists(), (name, result.stderr)
