"""Optional comparison of generated array programs against JavaScript."""
from pathlib import Path
import subprocess
import tempfile

root = Path("tests/conformance")
lengths = [[v] for v in ("-1", "-0", "0.1", "2.5", "5", "16", "64", "65", "NaN", "Infinity")]
programs = {
    **{f"20-collections/{name}.mjs": [[v] for v in ("-10", "-0", "0", "1", "2", "3", "7", "10", "12", "15", "20", "NaN", "Infinity")]
       for name in ("filter-map-reduce", "search", "remove-at-checked-index")},
    **{f"16-input/{name}.mjs": [[v] for v in ("0", "-0", "10", "-10", "0.5", "Infinity", "NaN")]
       for name in ("closure", "try-catch", "two-classes")},
    "16-input/sort-with-any-comparator.mjs": [[v] for v in ("0", "-0", "10", "4", "-5", "0.3", "Infinity", "NaN")],
    "20-collections/map-with-checked-key.mjs": [[], ["a"], ["b"], ["c"], ["missing"], [""], ["Ж"]],
    "20-collections/set.mjs": [[v] for v in ("-0", "1", "2", "3", "4", "NaN", "Infinity", "-Infinity")],
    "21-simulation/next-gate.mjs": [[v] for v in ("-10", "0", "1", "3", "4.5", "10", "NaN", "Infinity")],
    "21-simulation/state-machine.mjs": [[v] for v in ("", "s", "sf", "sxsfs", "😀sЖfs", "sfs" * 20)],
    "21-simulation/best-time.mjs": [[v] for v in ("0", "12.5", "-10", "NaN", "Infinity")],
    "21-simulation/height-lookup.mjs": [[v] for v in ("-3", "0", "1.25", "7.25", "14", "16", "NaN", "Infinity")],
    "21-simulation/accumulator.mjs": [
        ["0.016", "0.1", "0.034"], ["0", "0", "0"], ["0.25", "0.25", "0.25"],
        ["-1", "NaN", "1"], ["0.1"],
    ],
    "16-input/array-with-clamped-length.mjs": lengths,
    "20-collections/array-length-clamped.mjs": lengths,
    "16-input/checked-index.mjs": [["0", "2"], ["-1", "3"], ["0.25", "NaN"], ["Infinity", "-0"]],
    "21-simulation/box-overlap.mjs": [
        "0 0 2 2 1 1 3 3".split(),
        "0 0 1 1 2 2 3 3".split(),
        "-2 -2 0 1 -3 -1 0 1".split(),
        ["1", "2"],
    ],
}
for name, cases in programs.items():
    src = root / name
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        packet, exe = Path(tmp) / "test.osnc", Path(tmp) / "test"
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        for args in cases:
            got = subprocess.check_output([exe, *args], timeout=5)
            want = subprocess.check_output(["node", src, *args], timeout=5)
            assert got == want, (src, args, got, want)
print(sum(map(len, programs.values())), "array cases agree with Node")
