"""Show that tests/runtime_behavior.py sees wrong results and refuses doubt.

usage: python3 tests/runtime_behavior_check.py OLD NEW COMPARISON

The arguments are those of tests/runtime_behavior.py. Each case puts a
wrapper in place of NEW or of Osnova. The wrapper runs the real tool and
then changes one thing. The comparison is cut down to one program that
calls Math.exp and one expected refusal, and both come from its rows.
"""
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

import runtime_behavior as rb
from package_compare import write_comparison

if not __debug__:
    raise RuntimeError("run without -O to validate results")
TESTS = Path(__file__).resolve().parent
COMPILER = """#!{python} -I
import pathlib, subprocess, sys
source, output = sys.argv[1], pathlib.Path(sys.argv[2])
code, error = 0, b""
def real(name):
    global code, error
    done = subprocess.run([{real!r}, name, output], capture_output=True)
    code, error = done.returncode, done.stderr
def other(text):
    # Another program under the same name, so only its meaning is different.
    folder = pathlib.Path({work!r}) / (output.parent.name + output.stem)
    folder.mkdir(exist_ok=True)
    (folder / source).write_text(text)
    import os
    os.chdir(folder)
    real(source)
if source == {victim!r} or {victim!r} == "*":
    ACTION
else:
    real(source)
sys.stderr.buffer.write(error)
sys.exit(code)
"""
OSNOVA = """#!{python} -I
import os, pathlib, subprocess, sys
done = subprocess.run([{real!r}, *sys.argv[1:]])
if done.returncode == 0 and sys.argv[1] == "build" and pathlib.Path.cwd().name in {sides!r} and "reader" not in sys.argv:
    program = pathlib.Path(sys.argv[sys.argv.index("-o") + 1]).absolute()
    program.rename(program.with_suffix(".real"))
    program.write_text('#!/bin/sh\\n' + {script!r}.replace("REAL", str(program.with_suffix(".real"))))
    program.chmod(0o755)
sys.exit(done.returncode)
"""


def double(x):
    return struct.pack("<d", x)


def patched(old, new):
    """Replace one number of the runtime in the finished package."""
    return f"real(source); data = output.read_bytes(); assert {double(old)!r} in data; output.write_bytes(data.replace({double(old)!r}, {double(new)!r}))"


LIMIT = 709.782712893384


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    old, new, comparison = (Path(a).resolve() for a in sys.argv[1:])
    rows, _, manifest = rb.verified_selection(old, new, comparison)
    facts = [(row, rb.describe(row["source"], {})) for row in rows]
    good = next(row for row, fact in facts if fact["expect"] == "run" and "Math.exp(" in row["source"].read_text())
    bad = next(row for row, fact in facts if fact["expect"].startswith("reject"))
    release = os.environ.get("OSNOVA_RELEASE")
    osnova = str(Path(shutil.which(os.environ.get("OSNOVA") or (f"{release}/osnova" if release else "osnova"))).absolute())
    runs, refused = good["source"].name, bad["source"].name
    print(f"programs: {good['name']} and {bad['name']}")
    lines = comparison.read_text().splitlines()
    helpers = rb.HEADER.index("changed helpers")

    def cut(line):
        cells = line.split("\t")
        if not cells[0].endswith(("/" + good["name"], "/" + bad["name"])):
            cells[helpers] = ""
        return "\t".join(cells)

    small = [lines[0], *map(cut, lines[1:])]
    checks = [{"verdict": "passed", "helpers": good["helpers"]}]
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or TESTS.parent / "target", prefix="rk") as name:
        work = Path(name).resolve()
        cases = 0

        def script(text, action="", **values):
            path = work / f"tool{len(list(work.glob('tool*')))}"
            path.write_text(text.format(python=sys.executable, work=str(work), **values).replace("ACTION", action))
            path.chmod(0o755)
            return path

        def compiler(victim, action, real=new):
            return script(COMPILER, real=str(real), victim=victim, action=action)

        def report(content):
            path = work / f"rows{len(list(work.glob('rows*')))}.tsv"
            path.write_text("\n".join(content) + "\n")
            return path

        def expect(label, victim, verdict, code, words, sides=(old, new), osnova=None, content=small, timeout=20):
            nonlocal cases
            kept = os.environ.get("OSNOVA")
            if osnova:
                os.environ["OSNOVA"] = str(osnova)
            try:
                with tempfile.TemporaryDirectory(dir=work) as folder:
                    bench = rb.Bench(*sides, folder, timeout=timeout)
                    found = rb.run_cases(bench, rb.select(report(content))[0])
            finally:
                if osnova:
                    os.environ.pop("OSNOVA")
                    if kept is not None:
                        os.environ["OSNOVA"] = kept
            assert rb.status(found, checks) == code, (label, found)
            for case in found:
                usual = "passed" if case["name"] == good["name"] else "refused"
                hit = victim in (case["source"].name, "*")
                assert case["verdict"] == (verdict if hit else usual), (label, case["name"], case["verdict"], case["notes"])
                if hit:
                    notes = "\n".join(case["notes"])
                    assert all(word in notes for word in words), (label, notes)
            cases += 1
            print(f"{label}: {verdict}, exit {code}", flush=True)
            if words:
                print(f"    {notes.splitlines()[0][:230]}")

        expect("the unchanged compilers", "-", "", 0, [])

        # Another result, status, diagnostic or right from the new compiler.
        text = good["source"].read_text()
        expect("one more line of output", runs, "different", 1, ["old status 0", "the reference is"],
               (old, compiler(runs, f"other({text + 'console.log(0);' + chr(10)!r})")))
        expect("another coefficient in the runtime", runs, "different", 1, ["the reference is", "Node status 0"],
               (old, compiler(runs, patched(0.16666666666666602, 0.1666666667))))
        expect("a refusal instead of a program", runs, "different", 1, ["new: osnovajs: error["],
               (old, compiler(runs, "other('with (Math) { }')")))
        expect("a program instead of the expected refusal", refused, "different", 1, ["old: osnova: error["],
               (old, compiler(refused, "other('console.log(process.argv[2]);')")))
        expect("another diagnostic", refused, "different", 1, ["new: osnovajs: error["],
               (old, compiler(refused, "other('with (Math) { }')")))
        expect("a program that reads the clock", runs, "different", 1, ["new: unsafe", "not started", "wall_clock"],
               (old, compiler(runs, "other('console.log(Date.now() > 5 ? 1 : 2);')")))
        crash = "code = 139"
        expect("a crash of the new compiler", runs, "different", 1, ["status 139"], (old, compiler(runs, crash)))
        expect("the same crash of both compilers", runs, "unclear", 2, ["status 139"], (compiler(runs, crash, old), compiler(runs, crash)))
        clock = "other('console.log(Date.now() > 5 ? 1 : 2);')"
        expect("both programs read the clock", runs, "unclear", 2, ["not started"], (compiler(runs, clock, old), compiler(runs, clock)))
        expect("both sides refuse a program that must run", runs, "unclear", 2, ["both sides refuse"],
               [compiler(runs, "other('with (Math) { }')", real) for real in (old, new)])

        # The same output with another end of the program.
        for label, body, verdict, code, words, both in [
            ("another exit status", '"REAL" "$@"; exit 3', "different", 1, ["new status 3"], False),
            ("text in the errors", '"REAL" "$@"; echo note >&2', "different", 1, ["errors b'note"], False),
            ("the same wrong exit status on both sides", '"REAL" "$@"; exit 3', "different", 1, ["Node status 0"], True),
            ("a signal", '"REAL" "$@"; kill -9 $$', "different", 1, ["new status -9"], False),
            ("a program without an end", "exec /bin/sleep 60", "different", 1, ["new status timeout"], False),
            ("no end on both sides", "exec /bin/sleep 60", "different", 1, ["both sides end with status timeout"], True),
            ("output without an end", "while :; do echo 0123456789012345678901234567890123456789; done", "different", 1, ["new status -25"], False),
        ]:
            expect(label, runs, verdict, code, words, osnova=script(OSNOVA, real=osnova, script=body + "\n",
                   sides=["old", "new"] if both else ["new"]), timeout=5 if "end" in label else 20)

        # A wrong reference, a Node without a result and a program without inputs.
        ok = (0, b"1\n", b"")
        for label, run, known, verdict in [
            ("the reference differs from all three", (ok, ok, ok), b"2\n", "different"),
            ("Node differs from both sides", (ok, ok, (0, b"2\n", b"")), None, "different"),
            ("Node does not finish", (ok, ok, ("timeout", b"", b"")), None, "unclear"),
            ("both sides end with a signal", ((-11, b"", b""), (-11, b"", b""), ("timeout", b"", b"")), None, "unclear"),
        ]:
            case = {"known": {} if known is None else {(): known}, "notes": []}
            assert rb.judge_runs(case, [((), *run)]) == verdict and case["notes"], (label, case)
            cases += 1
            print(f"{label}: {verdict}")
        plain = next(row for row, fact in facts if not any(s.startswith("// expect: ") for s in fact["lines"]))
        kept, rb.measured = rb.measured, dict
        try:
            with tempfile.TemporaryDirectory(dir=work) as folder:
                found = rb.run_cases(rb.Bench(old, new, folder), [plain])
        finally:
            rb.measured = kept
        assert found[0]["verdict"] == "unclear" and "no test has inputs" in found[0]["notes"][0] and rb.status(found, checks) == 2, found
        cases += 1
        print("a program without inputs: unclear, exit 2")

        # The comparison only names programs. Another file under its path never runs.
        marker, tree = work / "marker", work / "tree"
        evil = tree / good["name"]
        evil.parent.mkdir(parents=True)
        evil.write_text(f"import fs from 'node:fs';\nfs.writeFileSync({str(marker)!r}, '');\nconsole.log(1);\n")
        base = lines[1].split("\t")[0].removesuffix(next(n for n in rb.catalogue(rb.ROOT) if lines[1].split("\t")[0].endswith("/" + n)))
        expect("the path of another tree", "-", "", 0, [], content=[line.replace(base, f"{tree}/", 1) for line in small])
        assert not marker.exists()
        done = subprocess.run(["node", "--permission", f"--allow-fs-read={evil}", evil], capture_output=True, text=True)
        assert done.returncode and "ERR_ACCESS_DENIED" in done.stderr and not marker.exists(), done
        cases += 1
        print("Node with these options cannot write a file")

        at = next(i for i, line in enumerate(small) if line.split("\t")[0].endswith("/" + good["name"]))

        def cell(column, value):
            cells = small[at].split("\t")
            cells[rb.HEADER.index(column)] = value
            return [*small[:at], "\t".join(cells), *small[at + 1:]]

        for label, content, words in [
            ("a path outside the tree", cell("source", "/etc/passwd"), "is not one source"),
            ("a path with ..", cell("source", f"{base}tests/../../../evil.mjs"), "is not one source"),
            ("a command as a path", cell("source", "$(touch marker).mjs"), "is not one source"),
            ("a source of a second tree", cell("source", f"/other/{good['name']}"), "belong to 2 trees"),
            ("a missing row", [*small[:at], *small[at + 1:]], "does not cover"),
            ("a repeated row", [*small, small[at]], "appears twice"),
            ("a different program code", cell("verdict", "different"), "not proven equal"),
            ("an unclear program code", cell("verdict", "unclear"), "not proven equal"),
            ("a helper without the runtime", cell("kind", "closed"), "inconsistent row"),
            ("a short row", [*small, "x\ty"], "2 columns"),
            ("another table", ["a\tb", *small[1:]], "is not a report"),
            ("an empty file", [""], "is not a report"),
            ("no changed helper", [small[0], *("\t".join([*line.split("\t")[:helpers], "", line.split("\t")[-1]]) for line in small[1:])], "names no program"),
        ]:
            try:
                rb.select(report(content))
            except rb.Refused as reason:
                assert words in str(reason), (label, reason)
            else:
                raise AssertionError(label)
            cases += 1
            print(f"{label}: refused")
        expect("a comparison of other compilers", runs, "unclear", 2, ["but the comparison says 1"], content=cell("smaller package", "1"))

        # The command itself. The last finite argument of Math.exp gives Infinity
        # in the second run. No example has this argument, only the boundary values.
        edge = compiler("*", "real(source)\n    if output.exists(): data = output.read_bytes(); "
                        f"output.write_bytes(data.replace({double(LIMIT)!r}, {double(math.nextafter(LIMIT, 0))!r}))")
        table = work / "result.tsv"
        for label, second, content, code, words in [
            ("no change", new, small, 0, "0 programs with a difference"),
            ("a wrong limit of Math.exp", edge, small, 1, "['709.782712893384']: old status 0"),
            ("a wrong comparison", new, small[:-1], 2, "REFUSED"),
        ]:
            # These synthetic comparisons intentionally use a reduced selection
            # and, for the rounding test, a different compiler.
            fixture = report(content)
            write_comparison(fixture, fixture.read_bytes(), [rb.digest(old), rb.digest(second)],
                             manifest["sources"][:len(content) - 1])
            done = subprocess.run([sys.executable, TESTS / "runtime_behavior.py", old, second, fixture, "--report", table],
                                  capture_output=True, text=True)
            assert done.returncode == code and words in done.stdout + done.stderr, (label, done.returncode, done.stdout[-3000:], done.stderr)
            if code == 1:
                written = [line.split("\t")[:3] for line in table.read_text().splitlines()[1:]]
                assert all(row[2] in ("passed", "refused") for row in written if row[0] == "program"), written
                assert any(row[2] == "different" for row in written if row[0] == "boundary"), written
            cases += 1
            print(f"the command, {label}: exit {code}", flush=True)
    print(f"{cases} cases passed")


if __name__ == "__main__":
    main()
