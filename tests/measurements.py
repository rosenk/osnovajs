"""From the repository root, run python3 tests/measurements.py.

Compile the modules of examples/measurements once, without programs on PATH.
Then compare the executable with Node on fixed and generated inputs. Output
and exit status must be identical. OSNOVAJS and OSNOVA select the binaries.
Add --wine to compare the Windows executable of the same package too.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path("examples/measurements/monitor.mjs")

# These results can be checked by hand, and they do not come from Node.
KNOWN = {
    (): "usage: monitor LOW HIGH VALUE...\n",
    ("0", "10"): "no values\n",
    ("0", "10", "4"): "values 1\nrange 4 to 4\nmean 4\ndeviation 0\nsmoothed 4\nslope 0\n"
                      "alarms 0\nlongest 0\nstate normal\n",
    # The smoothed values are 0, 12, 9, 6.75 and 7.0625. The alarm starts at 12.
    # It needs more than 2.5 from both limits, so it stops at 6.75.
    ("10", "0", "0", "48", "0", "0", "8"):
        "values 5\nrange 0 to 48\nmean 11.2\ndeviation 20.861447696648476\nsmoothed 7.0625\n"
        "slope -3.2\nalarms 1\nlongest 2\nstate normal\n",
    # Position 1 has no number, so the slope uses positions 0 and 2.
    ("0", "1", "2", "x", "6"): "values 2\nrange 2 to 6\nmean 4\ndeviation 2.8284271247461903\n"
                               "smoothed 3\nslope 2\nalarms 1\nlongest 2\nstate alarm\n",
}

EDGES = [
    ("5",), ("5", "x", "1"), ("x", "5", "1"), ("NaN", "NaN", "1"), ("Infinity", "0", "1"),
    ("-Infinity", "Infinity", "1"), ("-1e308", "1e308", "1"), ("", "", ""), ("0", "0", "0"),
    ("0", "10", "-0"), ("-0", "0", "-0", "-0"), ("3", "3", "3", "3", "4"),
    ("0", "10", "x", "", "NaN"), ("0", "10", "x", "y", "Infinity", "-Infinity"),
    # The limits belong to the band, and so does each edge of the middle half.
    ("0", "8", "0"), ("0", "8", "8"), ("0", "8", "-5e-324"), ("0", "8", "8.000000000000002"),
    ("0", "8", "-1", "11"), ("0", "8", "-1", "11.000000000000002"), ("0", "8", "9", "-3"),
    ("0", "1", "0.1", "0.2", "0.3"), ("0", "1", "1e308", "1e308", "-1e308"),
    ("0", "1", "5e-324", "5e-324"), ("0", "1", "1e-400", "1e400"), ("0", "1", "1.7976931348623157e308"),
    ("0", "1", "9007199254740993", "9007199254740992"), ("0", "1e21", "1e21", "123456789012345680000"),
    ("0x10", "0b1", "0o7", " 12 ", "+3", ".5", "5.", "1_0", "1e", "0x", "12abc"),
    ("0", "1", "undefined", "null", "true", "1,5", "橋", "--help"),
    ("0", "40", *map(str, range(31))), ("0", "40", *map(str, range(32))),
    ("0", "40", *map(str, range(33))), ("0", "40", *map(str, range(40))),
    ("0", "40", *["x"] * 32, "7"), ("0", "40", *["x"] * 31, "7"), ("x", "40", *["1"] * 33),
    ("1", "2", *["1.5"] * 32), ("1", "2", *["1" * 64] * 2),
]


def generated(count):
    rng = random.Random(13)
    words = ["", "x", "NaN", "-0", "0x1f", " 7 ", "Infinity", "1e-7", "1e21"]
    cases = []
    for _ in range(count):
        center = rng.choice([0, 20, -3.5, 1e-6, 1e15])
        spread = rng.choice([0.5, 4, 30, 1e3])
        digits = rng.choice([0, 1, 3, None])

        def number():
            value = rng.gauss(center, spread)
            return repr(value if digits is None else round(value, digits))

        values = [rng.choice(words) if rng.random() < 0.08 else number() for _ in range(rng.randint(1, 34))]
        cases.append((number(), number(), *values))
    return cases


def run(command, **options):
    return subprocess.run(command, capture_output=True, timeout=60, **options)


def build(folder, wine):
    compiler = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
    osnova = os.environ.get("OSNOVA", "osnova")
    package = folder / "monitor.osnc"
    done = run([compiler, SOURCE, package], env={"PATH": ""})
    assert done.returncode == 0, done.stderr.decode()
    programs = {"linux": [folder / "monitor"]}
    if wine:
        programs["windows"] = ["wine", folder / "monitor.exe"]
    for target, command in programs.items():
        done = run([osnova, "build", "--forbid-busy", "--target", target, "-o", command[-1], package])
        assert done.returncode == 0, done.stderr.decode()
    return programs


def main():
    cases = [*KNOWN, *EDGES, *generated(160)]
    assert len(set(cases)) == len(cases)
    with (tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "target")) as tmp,
          ThreadPoolExecutor(4) as pool):
        programs = build(Path(tmp).absolute(), "--wine" in sys.argv[1:])
        want = {}
        for args, done in zip(cases, pool.map(lambda args: run(["node", SOURCE, *args]), cases)):
            want[args] = done.returncode, done.stdout
            assert done.returncode == 0 and not done.stderr, (args, done)
            assert args not in KNOWN or done.stdout.decode() == KNOWN[args], (args, done.stdout.decode())
        failed = 0
        for target, command in programs.items():
            env = {"PATH": ""} if target == "linux" else {**os.environ, "WINEDEBUG": "-all"}
            program = [shutil.which(command[0]), *command[1:]]
            bad = 0
            for args, done in zip(cases, pool.map(lambda args: run([*program, *args], env=env), cases)):
                if (done.returncode, done.stdout) != want[args]:
                    bad += 1
                    print(target, args, "Node", want[args], "native", done.returncode, done.stdout, done.stderr)
            print(f"{target}: {len(cases) - bad}/{len(cases)} inputs matched Node", flush=True)
            failed += bad
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
