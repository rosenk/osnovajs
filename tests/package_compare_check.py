"""Show that tests/package_compare.py sees wrong packages and refuses doubt.

usage: python3 tests/package_compare_check.py OLD NEW

OLD and NEW are two compilers from the same source with another runtime.
Each case puts a wrapper in place of NEW. It runs NEW and then changes the
result of one source. All compilers here have the same name and the same
name of the tree. This needs rustc and OSNOVA_RELEASE.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import package_compare as pc

TESTS = Path(__file__).resolve().parent
BIG = "slice-concat-reverse.mjs"
CALLS = "two-functions.mjs"
REFUSED = "refused.mjs"
CLOSED = "closed.mjs"
TWO_FUNCTIONS = """const n = Math.min(Number(process.argv[2]), 20);
function up(k) { return k <= 0 ? 0 : 1 + up(k - 1); }
function double(k) { return k <= 0 ? 0 : 2 + double(k - 1); }
console.log(up(n));
console.log(double(n));
"""
WRAPPER = """#!{python}
import pathlib, subprocess, sys
source, output = sys.argv[1], pathlib.Path(sys.argv[2])
result = subprocess.run([{real!r}, source, output], capture_output=True)
code, error = result.returncode, result.stderr
if source == {victim!r} or {victim!r} == "*":
{action}
sys.stderr.buffer.write(error)
sys.exit(code)
"""
# name: source, verdict, kind of the package, a word of the explanation
CHANGES = {
    "constant": (BIG, "different", "f64"),
    "call": (BIG, "different", "call function"),
    "program-call": (CALLS, "different", "program function 1"),
    "integer": (BIG, "different", "call"),
    "type": (BIG, "different", "i64"),
    "operands": (BIG, "different", "v"),
    "operator": (BIG, "different", "sub"),
    "reference": (BIG, "different", "v"),
    "text": ("fixed-keys-chosen-by-text.mjs", "different", "text"),
    "place": (BIG, "different", "@ source 0"),
    "label": (BIG, "different", "sources"),
    "signature": (CALLS, "different", "bool"),
    "function": (CALLS, "different", "functions 3"),
    "busy": (BIG, "different", "busy true"),
    "renumber": (BIG, "renumbered", ""),
    "helper": (BIG, "unclear", "not the runtime image"),
    "runtime-byte": (BIG, "unclear", ""),
}
ACTIONS = {
    "missing package with status 0": (BIG, "    output.unlink()", "different", "package: True became False"),
    "another status": (REFUSED, "    code = 3", "different", "status: 1 became 3"),
    "another diagnostic": (REFUSED, "    error = error.replace(b'unsupported', b'infer')", "different", "diagnostic"),
    "a warning next to an equal package": (BIG, "    error = b'note'", "different", "diagnostic"),
    "a package instead of a refusal": (REFUSED, "    output.write_bytes(b'OSNC'); code = 0; error = b''", "different", "package: False became True"),
    "a package without the runtime": (BIG, f"    subprocess.run([{{real!r}}, {CLOSED!r}, output], check=True)", "different", "without it"),
    "a truncated package": (BIG, "    output.write_bytes(output.read_bytes()[:-1])", "unclear", "incomplete Core package"),
    "another closed program": (CLOSED, "    output.write_bytes(output.read_bytes().replace(b'12', b'13'))", "different", ""),
}


def tree(folder, name, source):
    """A tree `name/js` with the runtime of the compiler `source`."""
    target = folder / name / "js"
    (target / "target").mkdir(parents=True)
    (target / "src/lower").mkdir(parents=True)
    shutil.copytree(source.parent.parent / "runtime", target / "runtime")
    shutil.copy(source.parent.parent / "src/lower/runtime_image.osn", target / "src/lower")
    return target / "target/osnovajs"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    old, new = (Path(a).resolve() for a in sys.argv[1:])
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", TESTS.parent / "target"), prefix="pk") as name:
        work = Path(name).resolve()
        tool = pc.build_tool(work)
        image = work / "new.image"
        image.write_bytes(pc.read_runtime(new))
        sources = work / "sources"
        sources.mkdir()
        for path in (TESTS / "conformance").rglob("*.mjs"):
            if path.name in (BIG, "fixed-keys-chosen-by-text.mjs"):
                shutil.copy(path, sources)
        (sources / CALLS).write_text(TWO_FUNCTIONS)
        (sources / REFUSED).write_text("with (Math) { }\n")
        (sources / CLOSED).write_text("console.log(12);\n")
        # A copy in a tree with the same name as the one of each wrapper.
        first = tree(work, "old", old)
        shutil.copy(old, first)

        def wrapper(label, victim, action, source=new):
            path = tree(work, label, source)
            path.write_text(WRAPPER.replace("{action}", action).format(python=sys.executable, real=str(new), victim=victim))
            path.chmod(0o755)
            return path

        def run(path, label, victim, verdict, text, code):
            rows, _ = pc.compare(first, path, [sources], folder=work, tool=tool)
            assert pc.status(rows) == code, (label, pc.status(rows), rows)
            for row in rows:
                hit = victim in (row["source"].name, "*") and row["kind"] not in ("closed", "refusal") or row["source"].name == victim
                assert row["verdict"] == (verdict if hit else row["verdict"]), (label, row)
                assert hit or row["verdict"] in ("identical", "same"), (label, row)
                if hit:
                    assert text in "\n".join(row["notes"]), (label, row["notes"])
                    shown = row
            print(f"{label}: {verdict}, exit {code}, package of {shown['size']} bytes")
            for note in shown["notes"]:
                print(f"    {note[:230]}")
            return shown

        codes = {"different": 1, "unclear": 2, "renumbered": 0}
        rows, _ = pc.compare(first, new, [sources], folder=work, tool=tool)
        assert pc.status(rows) == 0 and {row["kind"] for row in rows} == {"runtime", "closed", "refusal"}, rows
        print(f"the unchanged compilers agree on {len(rows)} sources")
        for number, (kind, (victim, verdict, text)) in enumerate(CHANGES.items()):
            action = f"    subprocess.run([{str(tool)!r}, 'mutate', {kind!r}, {str(image)!r}, output, output], check=True, capture_output=True)"
            row = run(wrapper(f"m{number}", victim, action), kind, victim, verdict, text, codes[verdict])
            # The former rule asked only for two packages above this size.
            assert row["size"] > 700000
        for number, (label, (victim, action, verdict, text)) in enumerate(ACTIONS.items()):
            run(wrapper(f"a{number}", victim, action.replace("{real!r}", repr(str(new)))), label, victim, verdict, text, codes[verdict])

        # Both compilers fail in the same way. That is no agreement.
        crash = [wrapper(f"c{i}", REFUSED, "    code = 139; error = b''") for i in range(2)]
        rows, _ = pc.compare(*crash, [sources], folder=work, tool=tool)
        assert pc.status(rows) == 2, rows
        print("the same invalid outcome from both compilers: unclear, exit 2")

        # The sections in the tree are not those inside the compiler.
        run(wrapper("stale", "-", "    pass", old), "sections of another build", "*", "unclear", "not the runtime image", 2)

        # The runtime of both sides is proven, but a helper that the program
        # calls takes another type now.
        other = wrapper("contract", "*", f"    if output.exists(): subprocess.run([{str(tool)!r}, 'mutate', 'contract', {str(image)!r}, output, output], capture_output=True)")
        subprocess.run([tool, "contract", image, work / "contract.image"], check=True)
        data, at = (work / "contract.image").read_bytes(), 0
        for section in sorted((other.parent.parent / "runtime").glob("io.[0-9]*"), key=lambda p: int(p.suffix[1:])):
            size = section.stat().st_size
            section.write_bytes(data[at:at + size])
            at += size
        assert at == len(data)
        run(other, "another contract of a helper", "*", "unclear", 'uses function "js_print_number", and its contract', 2)

        # The command itself, with its exit status.
        report = work / "report.tsv"
        for path, code in ((new, 0), (work / "m0/js/target/osnovajs", 1), (work / "stale/js/target/osnovajs", 2), (first, 2)):
            result = subprocess.run([sys.executable, TESTS / "package_compare.py", first, path, sources, "--report", report],
                                    capture_output=True, text=True)
            assert result.returncode == code, (path, result)
        print("the command ends with 0, 1 and 2")

        # Change every byte that came from a program.
        for source in (CALLS, BIG):
            package = work / f"{source}.osnc"
            subprocess.run([new, source, package], cwd=sources, check=True)
            result = subprocess.run([tool, "sweep", image, package], capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            print(f"{source}: {result.stdout.strip()}")


if __name__ == "__main__":
    main()
