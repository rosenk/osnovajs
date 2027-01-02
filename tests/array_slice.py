"""Compare array copy boundaries and sharing with JavaScript."""
from pathlib import Path
import subprocess
import tempfile


def compare(name, source, cases):
    src = folder / f"{name}.mjs"
    src.write_text(source)
    package = src.with_suffix(".osnc")
    binary = folder / name
    subprocess.run(["target/osnovajs", src, package], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", binary, package], check=True)
    for args in cases:
        expected = subprocess.check_output(["node", src, *args])
        got = subprocess.check_output([binary, *args], env={"PATH": ""}, timeout=5)
        assert expected == got, (name, args, expected, got)
    print(name, len(cases), "matched Node")


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    edges = ["-Infinity", "-9", "-4", "-2.8", "-1", "-0.5", "-0", "0", "1.9", "3", "4", "8", "Infinity", "NaN"]
    compare("bounds", """
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const xs = [10, 20, 30, 40];
const copy = xs.slice(a, b);
console.log(xs.slice().join(","));
console.log(xs.slice(a).join(","));
console.log(xs.slice(undefined, b).join(","));
console.log(copy.length);
console.log(copy.join(","));
console.log(xs.join(","));
""", [(a, b) for a in edges for b in edges])
    compare("records", """
const a = Number(process.argv[2]);
const items = [{x: a}, {x: 2}, {x: 3}];
const copy = items.slice();
copy.reverse();
console.log(copy[0].x);
console.log(items[0].x);
console.log(copy[0] === items[2]);
console.log(copy[0] !== items[0]);
console.log(items.slice(-2)[0] === items[1]);
copy[0].x = a + 8;
console.log(items[2].x);
""", [("7",), ("3",)])
    compare("independent", """
const a = Number(process.argv[2]);
const xs = [1, a, 3];
const copy = xs.slice();
copy.reverse();
console.log(copy.join(","));
console.log(xs.join(","));
console.log(xs.slice(1, a).concat([8, 9]).reverse().join(":"));
console.log(xs.slice(2, 1).reverse().length);
""", [(a,) for a in edges])
    compare("ordered", """
const items = [{key: 1, title: "red"}, {key: 3, title: "blue"}, {key: 1, title: "green"}];
const scale = Number(process.argv[2]);
const sorted = items.slice().sort((u,v) => (u.key-v.key)*scale);
console.log(sorted.map((p) => p.title).join("|"));
console.log(items[0].title);
""", [(a,) for a in edges])
